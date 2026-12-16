#!/usr/bin/env python3
"""Reconcile Beacon's open POs with the six supplied acknowledgment templates."""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from pypdf import PdfReader, PdfWriter
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
VENDORS = {"apex": "V001", "heritage": "V002", "liberty": "V003",
           "continental": "V004", "ostmark": "V005", "quickship": "V006"}
PART_MAP = {("V002", "APH-441"): "CHB-9472-3",
            ("V002", "APH-441-OS"): "CHB-9472-4",
            ("V002", "CHB-7715"): "CHB-7715",
            ("V002", "CHB-3301"): "CHB-3301",
            ("V005", "OST-CAR-A-100"): "TOOL-INS-CAR",
            ("V005", "TOOL-DIE-9472"): "TOOL-DIE-9472"}


def iso(s, european=False):
    if not s:
        return ""
    try:
        return datetime.strptime(s, "%d.%m.%Y" if european else "%m/%d/%Y").date().isoformat()
    except ValueError:
        return ""


def ocr_page(page):
    """Read one scanned page so text on another page cannot hide it."""
    try:
        from io import BytesIO
        from PIL import Image
        import pytesseract
        scanned = []
        for image in page.images:
            scanned.append(pytesseract.image_to_string(Image.open(BytesIO(image.data)), lang="eng"))
        if any(x.strip() for x in scanned):
            return "\n".join(scanned).strip(), "Tesseract OCR"
    except Exception:
        pass
    if sys.platform == "darwin" and (ROOT / "ocr_pdf.swift").exists():
        try:
            with TemporaryDirectory() as tmp:
                page_pdf = Path(tmp) / "page.pdf"
                writer = PdfWriter()
                writer.add_page(page)
                with page_pdf.open("wb") as target:
                    writer.write(target)
                env = os.environ.copy()
                sdk = Path("/Library/Developer/CommandLineTools/SDKs/MacOSX14.4.sdk")
                if sdk.exists():
                    env["SDKROOT"] = str(sdk)
                env["CLANG_MODULE_CACHE_PATH"] = str(Path(tmp) / "clang-cache")
                env["SWIFT_MODULECACHE_PATH"] = str(Path(tmp) / "swift-cache")
                run = subprocess.run(["swift", str(ROOT / "ocr_pdf.swift"), str(page_pdf)],
                                     capture_output=True, text=True, env=env, timeout=90)
                if run.returncode == 0:
                    text = run.stdout.split("\n", 1)[-1].strip()
                    if text:
                        return text, "Apple Vision OCR"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "", "extraction failed"


def extract(path, cache):
    reader = PdfReader(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest in cache:
        return cache[digest], "OCR cache (SHA-256 verified)"
    pages = []
    methods = set()
    failed = []
    for index, page in enumerate(reader.pages, start=1):
        embedded = (page.extract_text() or "").strip()
        if embedded:
            pages.append(embedded)
            methods.add("embedded text")
            continue
        scanned, method = ocr_page(page)
        if scanned:
            pages.append(scanned)
            methods.add(method)
        else:
            failed.append(str(index))
    if failed:
        methods.add("unreadable page " + ", ".join(failed))
    return "\n".join(pages).strip(), " + ".join(sorted(methods)) if methods else "extraction failed"


def identify_vendor(filename, text):
    lower = text.lower()
    signatures = [("apex bar & tube", "V001"), ("heritage cold heading", "V002"),
                  ("liberty surface finishing", "V003"), ("continental quality heat treat", "V004"),
                  ("ostmark werkzeug", "V005"), ("quickship-ind.com", "V006")]
    for signature, vendor in signatures:
        if signature in lower:
            return vendor
    return VENDORS.get(filename.split("_")[0].lower(), "")


def parse(path, cache):
    text, method = extract(path, cache)
    vendor = identify_vendor(path.name, text)
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    po = re.search(r"PO-\d{10}", text)
    result = {"file": path.name, "vendor": vendor, "po": po.group() if po else "",
              "method": method, "kind": "ack", "revised": False, "lines": [],
              "document_date": "", "note": ""}
    if not vendor or not text:
        result["kind"] = "unreadable"
        result["note"] = "No extractable text or unsupported template"
        return result
    dates = re.findall(r"\b\d{2}/\d{2}/\d{4}\b", text)
    if vendor == "V005":
        dates = re.findall(r"\b\d{2}\.\d{2}\.\d{4}\b", text)
    if dates:
        result["document_date"] = iso(dates[0], vendor == "V005")
    if vendor == "V006":
        if re.search(r"Subject:\s*Invoice", text, re.I):
            result["kind"] = "invoice"
            result["note"] = "Invoice is not an order acknowledgment"
        result["revised"] = bool(re.search(r"revised|disregard our earlier", text, re.I))
    for line in lines:
        match = None
        if vendor == "V001":
            match = re.match(r"^(\d+)\s+(BAR-\S+)\s+.+?\s+([\d,]+)\s+\$([\d.]+)\s+(\d{2}/\d{2}/\d{4})$", line)
        elif vendor == "V002":
            match = re.match(r"^(\d+)\s+(\S+)\s+\(see PO for description\)\s+([\d,]+)\s+\$([\d.]+)\s+(\d{2}/\d{2}/\d{4})$", line)
        elif vendor == "V005":
            match = re.match(r"^(\d+)\s+(\S+)\s+\(siehe Bestellung\)\s+([\d,]+)\s+€([\d.]+)\s+(.+)$", line)
        elif vendor == "V006":
            match = re.match(r"^(MISC-\S+)\s+qty\s+([\d,]+)\s+@\s+\$([\d.]+)\s+ea\s+ship\s+(\d{2}/\d{2}/\d{4})$", line)
        elif vendor == "V003":
            match = re.match(r"^(Passivation|Cadmium plating).*?\s+([\d,]+)\s+(PASV|CAD)\s+(\d{2}/\d{2}/\d{4})$", line)
        if match:
            g = match.groups()
            if vendor in ("V001", "V002", "V005"):
                no, pn, qty, price, promise = g
                value = {"line": int(no), "vendor_pn": pn, "qty": int(qty.replace(",", "")),
                         "price": float(price), "currency": "EUR" if vendor == "V005" else "USD",
                         "promise": iso(promise, vendor == "V005"), "promise_raw": promise}
                if vendor == "V005" and promise.startswith("KW"):
                    value["promise"] = ""
            elif vendor == "V006":
                pn, qty, price, promise = g
                value = {"line": None, "vendor_pn": pn, "qty": int(qty.replace(",", "")),
                         "price": float(price), "currency": "USD", "promise": iso(promise), "promise_raw": promise}
            else:
                _, qty, process, promise = g
                value = {"line": None, "vendor_pn": "PLAT-" + process, "qty": int(qty.replace(",", "")),
                         "price": None, "currency": "USD", "promise": iso(promise), "promise_raw": promise}
            result["lines"].append(value)
    if vendor == "V004":
        qty = re.search(r"Quantity:\s*([\d,]+)", text, re.I)
        promise = iso(dates[-1]) if len(dates) > 1 else ""
        if qty:
            pn = "HT-PRECIP" if "Precipitation" in text else "HT-SOLN" if "Solution" in text else ""
            result["lines"].append({"line": 1, "vendor_pn": pn, "qty": int(qty.group(1).replace(",", "")),
                                    "price": None, "currency": "USD", "promise": promise, "promise_raw": dates[-1] if dates else ""})
    if not result["lines"] and result["kind"] == "ack":
        result["note"] = "Acknowledgment contains no line quantity/date details" if result["po"] else "PO number not found"
    return result


def make_workbook(data_dir, out):
    po_lines = list(csv.DictReader(open(data_dir / "open_pos.csv", newline="")))
    po_index = defaultdict(list)
    for row in po_lines:
        po_index[row["po_number"]].append(row)
    cache_path = ROOT / "ocr_cache.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    docs = [parse(p, cache) for p in sorted((data_dir / "confirmations").glob("*.pdf"))]
    docs_by_po = defaultdict(list)
    for doc in docs:
        docs_by_po[doc["po"]].append(doc)
    rows = []
    mapping_rows = {}
    for po, lines in po_index.items():
        available = [d for d in docs_by_po[po] if d["kind"] == "ack" and d["vendor"] == lines[0]["vendor_id"]]
        revisions = [d for d in available if d["revised"]]
        if revisions:
            available = revisions
        detailed = [d for d in available if d["lines"]]
        for po_line in lines:
            no = int(po_line["line_number"])
            pn = po_line["our_pn"]
            matched = []
            for doc in detailed:
                for item in doc["lines"]:
                    mapped = PART_MAP.get((doc["vendor"], item["vendor_pn"]), item["vendor_pn"])
                    if (item["line"] == no and mapped == pn) or (item["line"] is None and mapped == pn):
                        matched.append((doc, item))
                        if item["vendor_pn"] != pn:
                            key = (doc["vendor"], item["vendor_pn"], pn)
                            mapping_rows[key] = [*key, "Candidate; verify with vendor/engineering", doc["file"]]
            qty = sum(i["qty"] for _, i in matched) if matched else None
            prices = sorted({i["price"] for _, i in matched if i["price"] is not None})
            promises = sorted({i["promise"] for _, i in matched if i["promise"]})
            promise_raw = "; ".join(sorted({i["promise_raw"] for _, i in matched if i["promise_raw"]}))
            flags = []
            if not available:
                flags.append("NO_CONFIRMATION")
            elif not detailed:
                flags.append("NO_LINE_DETAIL")
            elif not matched:
                flags.append("LINE_OMITTED_OR_UNMATCHED")
            else:
                if qty != int(po_line["qty_ordered"]): flags.append("QTY_MISMATCH")
                if any(i["vendor_pn"] != pn for _, i in matched): flags.append("VENDOR_PN_VERIFY")
                if not prices: flags.append("PRICE_NOT_STATED")
                elif any(i["currency"] == "EUR" for _, i in matched): flags.append("EUR_PRICE_FX_REVIEW")
                elif any(abs(p - float(po_line["unit_price"])) > 0.0001 for p in prices): flags.append("PRICE_MISMATCH")
                if any(d["method"] != "embedded text" for d, _ in matched): flags.append("OCR_VERIFY")
                if not promises: flags.append("PROMISE_NOT_FIRM")
                elif max(promises) > po_line["required_date"]: flags.append("PROMISE_LATE")
                if len(prices) > 1 or len(promises) > 1: flags.append("MULTIPLE_VALUES")
            severity = "HIGH" if any(f in flags for f in ("LINE_OMITTED_OR_UNMATCHED", "QTY_MISMATCH", "PROMISE_LATE", "PRICE_MISMATCH")) else "MEDIUM" if flags else "OK"
            rows.append([severity, "; ".join(flags) if flags else "MATCH", po, po_line["vendor_id"], po_line["vendor_name"], no, pn,
                         int(po_line["qty_ordered"]), qty, float(po_line["unit_price"]), "; ".join(map(str, prices)),
                         matched[0][1]["currency"] if matched else "", po_line["required_date"], "; ".join(promises), promise_raw,
                         "; ".join(sorted({i["vendor_pn"] for _, i in matched})), "; ".join(sorted({d["file"] for d, _ in matched})) or "; ".join(d["file"] for d in available),
                         "Review source PDF; do not auto-change PO" if flags else "No action"])
    wb = Workbook()
    ws = wb.active; ws.title = "Action queue"
    ws.append(["Priority", "Flags", "PO", "Vendor ID", "Vendor", "Line", "Beacon PN", "PO qty", "Confirmed qty", "PO unit price", "Confirmed unit price", "Currency", "Required date", "Confirmed date", "Promise text", "Vendor PN", "Source PDF", "Buyer action"])
    for row in sorted(rows, key=lambda x: ({"HIGH": 0, "MEDIUM": 1, "OK": 2}[x[0]], x[2], x[5])): ws.append(row)
    ds = wb.create_sheet("Documents")
    ds.append(["PDF", "Vendor ID", "PO", "Type", "Date", "Parsed lines", "Extraction", "Note"])
    for d in docs:
        note = d["note"]
        if d["po"] and d["po"] not in po_index: note = (note + "; " if note else "") + "PO absent from open list"
        if d["revised"]: note = (note + "; " if note else "") + "Supersedes earlier acknowledgment for PO"
        ds.append([d["file"], d["vendor"], d["po"], d["kind"], d["document_date"], len(d["lines"]), d["method"], note])
    ms = wb.create_sheet("Vendor PN candidates")
    ms.append(["Vendor ID", "Vendor PN", "Beacon PN", "Status", "Evidence PDF"])
    for row in sorted(mapping_rows.values()): ms.append(row)
    gs = wb.create_sheet("Guide")
    for line in ["Beacon confirmation reconciliation", "One row per open PO line. HIGH and MEDIUM items are Lisa's action queue.",
                 "Missing line means absent from a detailed acknowledgment; a header-only acknowledgment is separately marked NO_LINE_DETAIL.",
                 "QuickShip invoice is excluded. Its revised confirmation replaces the earlier version.",
                 "Liberty's two partial acknowledgments are combined. No printed price is treated as unknown.",
                 "Ostmark EUR prices are not compared directly with USD PO prices; validate agreed FX before changing a PO.",
                 "Vendor part mappings are candidate mappings inferred from the supplied PO context; verify before posting to a master.",
                 "OCR cache is tied to exact PDF SHA-256. New scans use Tesseract or Apple Vision OCR; review OCR output before changing POs."]:
        gs.append([line])
    for sheet in wb:
        sheet.freeze_panes = "A2" if sheet != gs else None
        if sheet != gs:
            sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]: cell.fill = PatternFill("solid", fgColor="17365D"); cell.font = Font(color="FFFFFF", bold=True)
        for col in sheet.columns:
            letter = get_column_letter(col[0].column)
            width = min(65, max(14, max(len(str(c.value or "")) for c in col) + 2))
            sheet.column_dimensions[letter].width = width
        for row in sheet.iter_rows(min_row=2):
            for cell in row: cell.alignment = Alignment(vertical="top", wrap_text=True)
    for row in ws.iter_rows(min_row=2):
        color = {"HIGH": "FCE4D6", "MEDIUM": "FFF2CC", "OK": "E2F0D9"}[row[0].value]
        for cell in row: cell.fill = PatternFill("solid", fgColor=color)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"Saved {out}: {len(rows)} PO lines, {len(docs)} PDFs; " + ", ".join(f"{x}={sum(r[0]==x for r in rows)}" for x in ("HIGH", "MEDIUM", "OK")))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=ROOT / "deliverables" / "Lisa_confirmation_queue.xlsx")
    a = ap.parse_args()
    make_workbook(a.data, a.out)
