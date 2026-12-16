"""JSON and download API for the React purchasing desk."""
from __future__ import annotations

import base64
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from openpyxl import load_workbook

from reconcile import ROOT, make_workbook
from vendor_readout import focus_vendor, load, metrics, presentation, workbook


app = FastAPI(title="Beacon Purchasing Desk", docs_url=None, redoc_url=None)
DIST = ROOT / "frontend" / "dist"
MAX_FILE = 25 * 1024 * 1024
MAX_DB = 50 * 1024 * 1024
MAX_BATCH = 50 * 1024 * 1024
MAX_PDFS = 50


def read_sheet(book: bytes, name: str) -> list[dict]:
    ws = load_workbook(BytesIO(book), read_only=True, data_only=True)[name]
    rows = ws.values
    columns = next(rows)
    return [dict(zip(columns, row)) for row in rows]


def queue_report(book: bytes) -> dict:
    return {
        "rows": read_sheet(book, "Action queue"),
        "documents": read_sheet(book, "Documents"),
        "mappings": read_sheet(book, "Vendor PN candidates"),
    }


def build_queue(data_dir: Path) -> bytes:
    with TemporaryDirectory() as tmp:
        target = Path(tmp) / "queue.xlsx"
        make_workbook(data_dir, target)
        return target.read_bytes()


@lru_cache(maxsize=1)
def sample_queue() -> tuple[dict, bytes]:
    if not (ROOT / "data" / "open_pos.csv").exists():
        raise HTTPException(404, "Included case data is unavailable")
    book = build_queue(ROOT / "data")
    return queue_report(book), book


def build_performance(db: Path) -> tuple[dict, bytes, bytes]:
    vendors, lines, txns, by_line, conf, asof = load(db)
    months, monthly, score, details = metrics(vendors, lines, txns, by_line, conf, asof)
    focus = focus_vendor(score)
    report = {
        "asof": asof.isoformat() if asof else None,
        "monthly": [{"month": month, "value": round(sum(monthly[(month, v)] for v in vendors), 2)} for month in months],
        "scorecard": [{"vendor_id": v, **score[v]} for v in vendors],
        "focus_vendor_id": focus,
        "total_value": round(sum(row["value"] for row in score.values()), 2),
    }
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        book = base / "Vendor_performance.xlsx"
        deck = base / "Vendor_performance_readout.pptx"
        workbook(book, vendors, months, monthly, score, details, asof)
        presentation(deck, vendors, months, monthly, score, asof)
        return report, book.read_bytes(), deck.read_bytes()


@lru_cache(maxsize=1)
def sample_performance() -> tuple[dict, bytes, bytes]:
    db = ROOT / "data" / "beacon_erp.db"
    if not db.exists():
        raise HTTPException(404, "Included ERP extract is unavailable")
    return build_performance(db)


async def bounded_read(file: UploadFile, limit: int = MAX_FILE) -> bytes:
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, f"{file.filename or 'File'} exceeds the upload size limit")
    return content


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "sample_data": (ROOT / "data" / "open_pos.csv").exists()}


@app.get("/api/sample/queue")
def get_sample_queue() -> dict:
    return sample_queue()[0]


@app.get("/api/sample/performance")
def get_sample_performance() -> dict:
    return sample_performance()[0]


@app.get("/api/sample/queue.xlsx")
def get_queue_workbook() -> Response:
    return Response(sample_queue()[1], media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="Lisa_confirmation_queue.xlsx"'})


@app.get("/api/sample/performance.xlsx")
def get_performance_workbook() -> Response:
    return Response(sample_performance()[1], media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="Vendor_performance.xlsx"'})


@app.get("/api/sample/performance.pptx")
def get_performance_deck() -> Response:
    return Response(sample_performance()[2], media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    headers={"Content-Disposition": 'attachment; filename="Vendor_performance_readout.pptx"'})


@app.get("/api/sample/pdf/{filename}")
def get_sample_pdf(filename: str) -> FileResponse:
    if filename != Path(filename).name or not filename.lower().endswith(".pdf"):
        raise HTTPException(404, "PDF not found")
    source = ROOT / "data" / "confirmations" / filename
    if not source.is_file():
        raise HTTPException(404, "PDF not found")
    return FileResponse(source, media_type="application/pdf", filename=filename, content_disposition_type="inline")


@app.post("/api/queue")
async def review_queue(csv_file: UploadFile = File(...), pdf_files: list[UploadFile] = File(...)) -> dict:
    if not pdf_files or len(pdf_files) > MAX_PDFS:
        raise HTTPException(400, "Upload between 1 and 50 confirmation PDFs")
    if not (csv_file.filename or "").lower().endswith(".csv"):
        raise HTTPException(400, "Upload a CSV open PO list")
    with TemporaryDirectory() as tmp:
        base = Path(tmp) / "data"
        source = base / "confirmations"
        source.mkdir(parents=True)
        csv_content = await bounded_read(csv_file)
        (base / "open_pos.csv").write_bytes(csv_content)
        total_bytes = len(csv_content)
        names: set[str] = set()
        for item in pdf_files:
            name = Path(item.filename or "").name
            if name in names or not name.lower().endswith(".pdf"):
                raise HTTPException(400, f"Invalid or duplicate PDF: {name}")
            names.add(name)
            pdf_content = await bounded_read(item)
            total_bytes += len(pdf_content)
            if total_bytes > MAX_BATCH:
                raise HTTPException(413, "The batch exceeds the 50 MB upload limit")
            (source / name).write_bytes(pdf_content)
        try:
            book = build_queue(base)
        except (KeyError, ValueError, OSError) as exc:
            raise HTTPException(422, f"Could not process the batch: {exc}") from exc
    return {"report": queue_report(book), "workbook_base64": base64.b64encode(book).decode("ascii")}


@app.post("/api/performance")
async def review_performance(db_file: UploadFile = File(...)) -> dict:
    if not (db_file.filename or "").lower().endswith((".db", ".sqlite", ".sqlite3")):
        raise HTTPException(400, "Upload a SQLite ERP extract")
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "extract.db"
        db.write_bytes(await bounded_read(db_file, MAX_DB))
        try:
            report, book, deck = build_performance(db)
        except (ValueError, OSError, KeyError, TypeError) as exc:
            raise HTTPException(422, f"Could not read the ERP extract: {exc}") from exc
        except Exception as exc:
            # SQLite schema and data errors are common for an unsupported extract.
            import sqlite3
            if isinstance(exc, sqlite3.Error):
                raise HTTPException(422, f"Could not read the ERP extract: {exc}") from exc
            raise
    return {"report": report, "workbook_base64": base64.b64encode(book).decode("ascii"),
            "deck_base64": base64.b64encode(deck).decode("ascii")}


@app.get("/{path:path}", include_in_schema=False)
def serve_frontend(path: str) -> Response:
    if not DIST.exists():
        return HTMLResponse("React frontend is not built. Run npm install && npm run build in frontend/.", status_code=503)
    target = (DIST / path).resolve()
    if target.is_file() and target.is_relative_to(DIST.resolve()):
        return FileResponse(target)
    if path.startswith("api/"):
        raise HTTPException(404, "Not found")
    return FileResponse(DIST / "index.html")
