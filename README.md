# Beacon Fasteners case handoff

## Open the app

On a Mac, double-click `start_app.command`. On first launch it creates a local Python environment and installs the listed dependencies; the browser opens the local purchasing desk. The app starts with the included case data and lets users upload a new PO CSV plus confirmation PDFs, filter the action queue, inspect source PDFs, and download the Excel output. The second tab shows vendor performance and accepts an ERP SQLite extract with the same schema.

From a terminal on any supported Python platform:

```sh
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

The app binds to the local machine when launched with `start_app.command`. Stop it by closing the terminal window or pressing Ctrl+C.

To check the interface after installing dependencies, run `python3 ui_smoke_test.py`.

For a shareable hosted URL, see `DEPLOY.md`. `Beacon_deploy_code.zip` contains a code-only deployment bundle. The repository's `.gitignore` keeps the supplied purchasing data out of a GitHub push by default; a code-only deployment opens in upload mode.

## Open first

- `app.py` — local browser interface for both tasks.
- `deliverables/Lisa_confirmation_queue.xlsx` — buyer action queue, one row per open PO line. Filter `Priority` to HIGH, then MEDIUM. The `Documents` tab lists excluded and unusual PDFs; `Vendor PN candidates` contains mappings requiring approval.
- `deliverables/Vendor_performance.xlsx` — monthly net received value, supplier scorecard, due-line audit, and metric definitions.
- `deliverables/Beacon_case_presentation.pptx` — 30-minute presentation. `TALK_TRACK.md` has timing and supporting detail.

## Rebuild

Requires Python 3.12 or newer. From this folder:

```sh
python3 -m pip install -r requirements.txt
python3 reconcile.py
python3 vendor_readout.py
```

Both scripts accept custom input and output paths (`--help`). The source data is in `data/`. The four scanned Continental PDFs have reviewed OCR text in `ocr_cache.json`, keyed by exact SHA-256. If a scanned PDF changes, the tool tries Apple Vision through `ocr_pdf.swift` on macOS; on another system, it marks that PDF unreadable for manual review. Text PDFs do not need OCR.

## Decisions

- Matching uses PO, line number, Beacon part number, and a small vendor part cross-reference. Cross-references are candidates inferred from the supplied PO context, and the queue flags them for validation. There is no automatic ERP write.
- Liberty's split confirmations are aggregated by PO line. QuickShip's explicit revision replaces its earlier acknowledgment. Its invoice is excluded. A header-only acknowledgment remains `NO_LINE_DETAIL` rather than a missing-line claim.
- The historical readout uses signed `receipt_txn` quantities, including `RV` reversals. Monthly value is receipt quantity × PO-line unit price, grouped by receipt transaction month. This is an operational PO-price equivalent, not invoice paid spend.
- Due-date service includes non-cancelled lines whose required date is on or before the latest receipt transaction (2026-05-17). On-time receipt quantity is capped at ordered quantity for each line. A late receipt means net positive receipt quantity posted after the PO required date.
- ERP does not document PO currency. Ostmark confirmations are in EUR and PO-line prices appear converted. The readout does not apply a second FX conversion; finance should verify PO currency and booked rates before using the value as a financial actual.

## Limits

The parsers cover the six supplied templates and need review when layouts change. OCR is checked against the exact files in this pack. `receipt_txn.txn_date` is a posting-date proxy for physical arrival. PO required dates may not represent true production need. These limits are discussed in the deck.
