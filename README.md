# Beacon Purchasing Desk

React + TypeScript frontend with a FastAPI backend for supplier confirmation review and vendor performance. The Python reconciliation and reporting modules remain the single source of calculation logic. The public repository includes the case data, so the dashboard opens with populated results.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/fuyaozhao1018/beacon-vendor-performance)

## Open the app

On a Mac, double-click `start_app.command`. It installs the Python and Node dependencies if needed, builds the React frontend, and opens `http://127.0.0.1:8000`. The dashboard includes the supplied confirmation queue and vendor readout. Users can upload a new PO CSV plus confirmation PDFs or a compatible ERP SQLite extract, review recalculated results, open source PDFs, and download the generated Excel and presentation files.

From a terminal on any supported platform with Python 3.12+ and Node 20.19+:

```sh
python3 -m pip install -r requirements-web.txt
cd frontend && npm ci && npm run build && cd ..
python3 -m uvicorn api:app --host 127.0.0.1 --port 8000
```

The app binds to the local machine when launched with `start_app.command`. Stop it by closing the terminal window or pressing Ctrl+C. For frontend development, run `npm run dev` in `frontend/` alongside the API on port 8000; Vite serves the UI on port 5173 and proxies `/api`.

To check the new app, install `requirements-test.txt` and run `python3 react_api_test.py`; run `npm run build` in `frontend/` to type-check and build. The previous Streamlit interface remains available through `start_streamlit.command`, and `ui_smoke_test.py` checks it. Run `python3 -m unittest regression_test` for report calculation checks.

For a shareable hosted URL, see `DEPLOY.md`. The public repository includes the supplied case data and generated deliverables.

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
