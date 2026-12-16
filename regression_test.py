"""Portable regression checks for uploaded ERP extracts and mixed PDF pages."""
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from openpyxl import load_workbook
from pptx import Presentation

from reconcile import extract
from vendor_readout import focus_vendor, load, metrics, presentation, workbook


SCHEMA = """
CREATE TABLE vendor_master (vendor_id TEXT, vendor_name TEXT);
CREATE TABLE po_header (po_number TEXT, vendor_id TEXT, status TEXT, po_date TEXT);
CREATE TABLE po_line (po_number TEXT, line_no INTEGER, part_id TEXT, qty_ordered INTEGER,
                      unit_price REAL, required_date TEXT);
CREATE TABLE receipt_txn (po_number TEXT, line_no INTEGER, qty INTEGER, txn_date TEXT);
CREATE TABLE confirmation (po_number TEXT, line_no INTEGER, promised_date TEXT, superseded_by INTEGER);
INSERT INTO vendor_master VALUES ('V007', 'North Tooling'), ('V008', 'West Metals');
INSERT INTO po_header VALUES ('PO1', 'V007', 'OPEN', '2026-04-01'),
                             ('PO2', 'V008', 'OPEN', '2026-04-01');
INSERT INTO po_line VALUES ('PO1', 1, 'PART-A', 100, 2.0, '2026-05-01'),
                           ('PO2', 1, 'PART-B', 100, 3.0, '2026-05-01');
INSERT INTO receipt_txn VALUES ('PO1', 1, 30, '05/04/2026'),
                               ('PO2', 1, 100, '04/30/2026');
INSERT INTO confirmation VALUES ('PO1', 1, '2026-05-04', NULL);
"""


class UploadedDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.db = self.base / "erp.db"
        with sqlite3.connect(self.db) as con:
            con.executescript(SCHEMA)

    def generate(self):
        vendors, lines, txns, by_line, conf, asof = load(self.db)
        months, monthly, score, details = metrics(vendors, lines, txns, by_line, conf, asof)
        book = self.base / "report.xlsx"
        deck = self.base / "report.pptx"
        workbook(book, vendors, months, monthly, score, details, asof)
        presentation(deck, vendors, months, monthly, score, asof)
        return asof, score, book, deck

    def test_new_vendor_ids_drive_all_outputs(self):
        asof, score, book, deck = self.generate()
        self.assertEqual(asof.isoformat(), "2026-05-04")
        self.assertEqual(focus_vendor(score), "V007")
        summary = load_workbook(book, read_only=True)["Executive"]
        self.assertIn("North Tooling", summary["B2"].value)
        slide_text = " ".join(shape.text for slide in Presentation(deck).slides
                              for shape in slide.shapes if shape.has_text_frame)
        self.assertIn("North Tooling", slide_text)
        self.assertNotIn("Continental", slide_text)
        self.assertNotIn("35 PDFs", slide_text)

    def test_no_receipts_produces_explained_empty_report(self):
        with sqlite3.connect(self.db) as con:
            con.execute("DELETE FROM receipt_txn")
        asof, score, book, deck = self.generate()
        self.assertIsNone(asof)
        self.assertIsNone(focus_vendor(score))
        summary = load_workbook(book, read_only=True)["Executive"]
        self.assertIn("No receipt transactions", summary["B1"].value)
        slide_text = " ".join(shape.text for slide in Presentation(deck).slides
                              for shape in slide.shapes if shape.has_text_frame)
        self.assertIn("No receipt transactions", slide_text)

    def test_scanned_page_is_read_after_text_page(self):
        pdf = self.base / "mixed.pdf"
        pdf.write_bytes(b"mock-pdf")
        pages = [SimpleNamespace(extract_text=lambda: "Text page"),
                 SimpleNamespace(extract_text=lambda: "")]
        with patch("reconcile.PdfReader", return_value=SimpleNamespace(pages=pages)), \
             patch("reconcile.ocr_page", return_value=("Scanned page", "Tesseract OCR")) as ocr:
            text, method = extract(pdf, {})
        self.assertEqual(text, "Text page\nScanned page")
        self.assertIn("Tesseract OCR", method)
        ocr.assert_called_once_with(pages[1])


if __name__ == "__main__":
    unittest.main()
