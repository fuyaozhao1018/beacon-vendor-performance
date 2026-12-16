# Beacon Fasteners case handoff

## Open the app

On a Mac, double-click `start_app.command`. On first launch it creates a local Python environment and installs the listed dependencies; the browser opens the local purchasing desk. The GitHub and local versions both include the supplied case data, so the dashboard opens with a populated confirmation queue and vendor readout. Users can also upload a new PO CSV plus confirmation PDFs, filter the action queue, inspect source PDFs, and download the Excel output. The second tab accepts an ERP SQLite extract with the same schema and generates a vendor-only workbook and presentation from its actual suppliers and receipts.

From a terminal on any supported Python platform:

```sh
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

The app binds to the local machine when launched with `start_app.command`. Stop it by closing the terminal window or pressing Ctrl+C.

To check the interface after installing dependencies, run `python3 ui_smoke_test.py`. Run `python3 -m unittest regression_test` for upload and mixed-page regression checks.

For a shareable hosted URL, see `DEPLOY.md`. The public repository includes the supplied case data and generated deliverables. Do not upload confidential new batches to a public app.

## Full local handoff extras

- `app.py` — local browser interface for both tasks.
- `deliverables/Lisa_confirmation_queue.xlsx` — buyer action queue, one row per open PO line. Filter `Priority` to HIGH, then MEDIUM. The `Documents` tab lists excluded and unusual PDFs; `Vendor PN candidates` contains mappings requiring approval.
- `deliverables/Vendor_performance.xlsx` — monthly net received value, supplier scorecard, due-line audit, and metric definitions.
- `deliverables/Beacon_case_presentation.pptx` — the original 30-minute case presentation. `TALK_TRACK.md` has timing and supporting detail. The app generates a separate vendor-only readout from the currently selected ERP extract.

## Rebuild

Requires Python 3.12 or newer. From this folder:

```sh
python3 -m pip install -r requirements.txt
python3 reconcile.py
python3 vendor_readout.py
```

Both scripts accept custom input and output paths (`--help`). `vendor_readout.py` writes `Vendor_performance_readout.pptx` and keeps the original case presentation intact. The source data is in `data/`. The four scanned Continental PDFs have reviewed OCR text in `ocr_cache.json`, keyed by exact SHA-256. For new scans, the tool tries Tesseract; on macOS it can fall back to Apple Vision through `ocr_pdf.swift`. Pages that still cannot be read are marked for manual review. Text PDFs do not need OCR.

## Decisions

- Matching uses PO, line number, Beacon part number, and a small vendor part cross-reference. Cross-references are candidates inferred from the supplied PO context, and the queue flags them for validation. There is no automatic ERP write.
- Liberty's split confirmations are aggregated by PO line. QuickShip's explicit revision replaces its earlier acknowledgment. Its invoice is excluded. A header-only acknowledgment remains `NO_LINE_DETAIL` rather than a missing-line claim.
- The historical readout uses signed `receipt_txn` quantities, including `RV` reversals. Monthly value is receipt quantity × PO-line unit price, grouped by receipt transaction month. This is an operational PO-price equivalent, not invoice paid spend.
- Due-date service includes non-cancelled lines whose required date is on or before the latest receipt transaction (2026-05-17). On-time receipt quantity is capped at ordered quantity for each line. A late receipt means net positive receipt quantity posted after the PO required date.
- ERP does not document PO currency. Ostmark confirmations are in EUR and PO-line prices appear converted. The readout does not apply a second FX conversion; finance should verify PO currency and booked rates before using the value as a financial actual.

## Limits

The parsers cover the six supplied templates and need review when layouts change. OCR is checked against the exact files in this pack; mixed text and scanned PDFs are processed page by page. New scans need Tesseract or Apple Vision and buyer review. `receipt_txn.txn_date` is a posting-date proxy for physical arrival. PO required dates may not represent true production need. With no receipt transactions, the report leaves due-date service unranked.
