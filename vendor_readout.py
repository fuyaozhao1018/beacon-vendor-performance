#!/usr/bin/env python3
"""Auditable vendor performance readout from Beacon's ERP extract."""
import argparse
import sqlite3
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent
NAVY = RGBColor(19, 54, 93)
TEAL = RGBColor(0, 133, 147)
ORANGE = RGBColor(221, 112, 48)


def d(s):
    return datetime.strptime(s, "%m/%d/%Y").date()


def load(db):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    vendors = {r["vendor_id"]: r["vendor_name"] for r in con.execute("select * from vendor_master")}
    lines = {}
    for r in con.execute("select h.vendor_id,h.status,h.po_date,l.* from po_header h join po_line l using(po_number)"):
        lines[(r["po_number"], r["line_no"])] = dict(r)
    txns = []
    by_line = defaultdict(list)
    for r in con.execute("select * from receipt_txn"):
        key = (r["po_number"], r["line_no"])
        if key not in lines:
            continue
        row = dict(r)
        row["date"] = d(row["txn_date"])
        row["vendor_id"] = lines[key]["vendor_id"]
        row["value"] = row["qty"] * lines[key]["unit_price"]
        txns.append(row)
        by_line[key].append(row)
    asof = max(x["date"] for x in txns)
    conf = defaultdict(list)
    for r in con.execute("select * from confirmation where superseded_by is null"):
        key = (r["po_number"], r["line_no"])
        if key in lines:
            conf[lines[key]["vendor_id"]].append((dict(r), lines[key]))
    con.close()
    return vendors, lines, txns, by_line, conf, asof


def metrics(vendors, lines, txns, by_line, conf, asof):
    months = sorted({t["date"].strftime("%Y-%m") for t in txns})
    monthly = defaultdict(float)
    totals = defaultdict(float)
    reversal = defaultdict(float)
    for t in txns:
        monthly[(t["date"].strftime("%Y-%m"), t["vendor_id"])] += t["value"]
        totals[t["vendor_id"]] += t["value"]
        if t["qty"] < 0: reversal[t["vendor_id"]] += -t["value"]
    score = {}
    details = []
    for vendor in vendors:
        due = [l for l in lines.values() if l["vendor_id"] == vendor and l["status"] != "CANCELLED" and date.fromisoformat(l["required_date"]) <= asof]
        due_qty = ontime_qty = late_value = net_qty = filled = 0
        late_lines = 0
        for l in due:
            key = (l["po_number"], l["line_no"])
            required = date.fromisoformat(l["required_date"])
            tx = by_line[key]
            before = sum(t["qty"] for t in tx if t["date"] <= required)
            net = sum(t["qty"] for t in tx)
            after = sum(t["qty"] for t in tx if t["date"] > required)
            cap_before = min(l["qty_ordered"], max(0, before))
            due_qty += l["qty_ordered"]
            ontime_qty += cap_before
            net_qty += net
            filled += int(net >= l["qty_ordered"])
            late_lines += int(after > 0)
            late_value += max(0, after) * l["unit_price"]
            details.append([vendor, l["po_number"], l["line_no"], l["part_id"], l["status"], l["required_date"], l["qty_ordered"], before, net, cap_before, max(0, after), l["unit_price"]])
        promised = [(c, l) for c, l in conf[vendor] if c["promised_date"]]
        late_promises = sum(c["promised_date"] > l["required_date"] for c, l in promised)
        score[vendor] = {"vendor": vendors[vendor], "value": totals[vendor], "due_lines": len(due),
                         "due_qty": due_qty, "ontime_qty": ontime_qty, "on_time": ontime_qty / due_qty if due_qty else 0,
                         "net_qty": net_qty, "filled": filled, "late_lines": late_lines, "late_value": late_value,
                         "confirmed": len(promised), "late_promises": late_promises,
                         "late_promise_pct": late_promises / len(promised) if promised else 0,
                         "reversal_value": reversal[vendor]}
    return months, monthly, score, details


def style_sheet(ws):
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor="17365D")
        cell.font = Font(color="FFFFFF", bold=True)
    for col in ws.columns:
        width = min(50, max(12, max(len(str(c.value or "")) for c in col) + 2))
        ws.column_dimensions[get_column_letter(col[0].column)].width = width
    for row in ws.iter_rows(min_row=2):
        for cell in row: cell.alignment = Alignment(vertical="top", wrap_text=True)


def workbook(out, vendors, months, monthly, score, details, asof):
    wb = Workbook()
    summary = wb.active; summary.title = "Executive"
    summary.append(["Beacon vendor performance", "ERP receipt extract through " + asof.isoformat()])
    summary.append(["First phone call", "Continental Quality Heat Treat (V004)"])
    s = score["V004"]
    summary.append(["Why", f"{s['on_time']:.1%} of due quantity received by PO required date; {s['late_promise_pct']:.1%} of active dated confirmations promised later than requested"])
    summary.append(["Action", "Review capacity and quote lead times; agree recovery plan for open heat-treat POs; validate required dates with production scheduling."])
    summary.append(["Measure", "Net receipt value = signed receipt quantity × PO-line unit price, in PO price units (USD equivalent assumed)."])
    summary.append(["FX caveat", "Ostmark confirmations are EUR while PO prices appear USD converted. Confirm ERP PO currency and booked FX before treating values as financial actuals."])
    summary.append(["Timing caveat", "As-of is latest receipt date; due metrics exclude POs required after it and cancelled POs."])
    summary.append(["Data caveat", "Use receipt transaction ledger, including reversals. PO-line qty_received disagrees with ledger for some rows."])
    for row in summary: row[0].font = Font(bold=True, color="17365D")
    summary.column_dimensions["A"].width = 23; summary.column_dimensions["B"].width = 110
    for row in summary: row[1].alignment = Alignment(wrap_text=True, vertical="top")
    mon = wb.create_sheet("Received value by month")
    mon.append(["Receipt month"] + [vendors[v] for v in vendors] + ["All vendors"])
    for m in months:
        mon.append([m] + [round(monthly[(m, v)], 2) for v in vendors] + [round(sum(monthly[(m, v)] for v in vendors), 2)])
    mon.append(["Total"] + [round(score[v]["value"], 2) for v in vendors] + [round(sum(score[v]["value"] for v in vendors), 2)])
    score_ws = wb.create_sheet("Vendor scorecard")
    score_ws.append(["Vendor ID", "Vendor", "Net received value", "Share of value", "Due PO lines", "Due qty", "On-time qty", "On-time qty %", "Fully filled lines", "Late receipt lines", "Late receipt value", "Dated confirmations", "Promised after required", "Late promise %", "Reversal value"])
    grand = sum(x["value"] for x in score.values())
    for v in vendors:
        s = score[v]
        score_ws.append([v, s["vendor"], round(s["value"], 2), s["value"] / grand, s["due_lines"], s["due_qty"], s["ontime_qty"], s["on_time"], s["filled"], s["late_lines"], round(s["late_value"], 2), s["confirmed"], s["late_promises"], s["late_promise_pct"], round(s["reversal_value"], 2)])
    for row in score_ws.iter_rows(min_row=2):
        for idx in (4, 8, 14): row[idx-1].number_format = "0.0%"
        for idx in (3, 11, 15): row[idx-1].number_format = '#,##0.00'
    line_ws = wb.create_sheet("Due-line audit")
    line_ws.append(["Vendor ID", "PO", "Line", "Part", "PO status", "Required date", "Ordered qty", "Net qty by required date", "Net qty through extract", "On-time qty (capped)", "Net late qty", "PO unit price"])
    for row in details: line_ws.append(row)
    method = wb.create_sheet("Definitions")
    for line in [
        "Received value by month: receipt_txn signed qty (R and RV) × po_line.unit_price, grouped by transaction month; returns reduce the month recorded.",
        "No currency conversion applied to PO unit_price. ERP lacks documented PO currency; Ostmark EUR acknowledgment price differs from PO price. Value is operational, not AP paid spend.",
        "On-time quantity %: for each non-cancelled PO line due by the latest ledger transaction, cap positive net receipts dated on/before required_date at ordered qty; divide summed capped qty by summed ordered qty.",
        "The due-line audit lists the denominator and numerator by line. Returns/reversals count on their transaction date.",
        "Late receipt lines: due PO lines with net positive receipt quantity after required_date. Late receipt value is an exposure proxy, not a financial loss.",
        "Late promise %: active (not superseded) confirmations with a dated promise later than PO required date; undated confirmations excluded.",
        "Cross-vendor comparison is descriptive. Part mix, process type, supplier terms, PO-date quality, and receipt-entry lag may differ.",
        "Do not interpret unreceived open lines as supplier failures until due; a receipt document date can differ from physical arrival.",
    ]: method.append([line])
    method.column_dimensions["A"].width = 125
    for ws in [mon, score_ws, line_ws]: style_sheet(ws)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)


def add_title(slide, title, subtitle=None):
    box = slide.shapes.add_textbox(Inches(.6), Inches(.35), Inches(12.1), Inches(.7)).text_frame
    box.text = title
    box.paragraphs[0].font.size = Pt(29)
    box.paragraphs[0].font.bold = True
    box.paragraphs[0].font.color.rgb = NAVY
    if subtitle:
        sub = slide.shapes.add_textbox(Inches(.62), Inches(1.08), Inches(12), Inches(.5)).text_frame
        sub.text = subtitle
        sub.paragraphs[0].font.size = Pt(13)
        sub.paragraphs[0].font.color.rgb = RGBColor(85, 94, 105)


def add_bullets(slide, bullets, top=1.65, font_size=21):
    box = slide.shapes.add_textbox(Inches(.8), Inches(top), Inches(11.8), Inches(5.3)).text_frame
    box.clear()
    for i, text in enumerate(bullets):
        p = box.paragraphs[0] if i == 0 else box.add_paragraph()
        p.text = "•  " + text
        p.font.size = Pt(font_size)
        p.font.color.rgb = NAVY
        p.space_after = Pt(18)


def slide(prs, title, subtitle=None, bullets=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(s, title, subtitle)
    if bullets: add_bullets(s, bullets)
    return s


def presentation(out, vendors, months, monthly, score, asof):
    prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
    slide(prs, "Beacon Fasteners | PO confirmations + vendor performance", "Tinicum FDE case • decision-ready handoff", [
        "Lisa gets a local browser desk and a line-level Excel queue for 35 PDFs and 44 open PO lines.",
        "The plant manager gets an interactive receipt view and a clear first supplier call.",
        "All conclusions are traceable to a source PDF or ERP transaction."])
    slide(prs, "The work, in one picture", "Two jobs share the same principle: preserve evidence, expose uncertainty", [
        "Task 1: extract six supplier formats → match PO lines → flag quantity, price, date, and missing lines.",
        "Task 2: calculate net received value from signed receipts and PO-line price; assess due-date service.",
        "Output: local browser interface, Excel queues and scorecard, plus runnable scripts and source data."])
    slide(prs, "Lisa's first calls tomorrow", "6 high-priority PO-line exceptions", [
        "PO-4500050001 line 2: Apex omitted a $7,065 bar-stock line.",
        "PO-4500050007: Apex confirmed 1,425 vs 1,500 ordered (75 short).",
        "PO-4500050002: Apex price $4.0102 vs $3.92 (2.3% higher).",
        "PO-4500050012: Heritage promises 14 days after required date.",
        "PO-4500050016: Liberty split 2,500 into 1,500 + 1,000; second batch is 7 days late.",
        "PO-4500050022: Continental promises 21 days after required date."] ,)
    slide(prs, "The traps handled explicitly", "These are visible in the workbook rather than silently normalized", [
        "Scanned Continental PDFs: OCR evidence is cached by file hash; no printed price means price unknown.",
        "Heritage and Ostmark vendor part numbers: candidate mapping, pending human validation.",
        "QuickShip revision supersedes prior acknowledgment; invoice is excluded.",
        "Liberty's header-only acknowledgment remains unconfirmed at line level.",
        "Ostmark EUR price and week-range promise require buyer review; no direct USD price comparison."])
    total = sum(s["value"] for s in score.values())
    s = slide(prs, "Received value by month", f"Signed receipt quantity × PO unit price; {months[0]} to {months[-1]} • total {total:,.0f} PO-price units")
    chart = CategoryChartData(); chart.categories = months
    for v in vendors:
        chart.add_series(vendors[v].split(" ")[0], [round(monthly[(m,v)]/1e6,3) for m in months])
    s.shapes.add_chart(XL_CHART_TYPE.COLUMN_STACKED, Inches(.8), Inches(1.7), Inches(11.6), Inches(4.9), chart)
    s = slide(prs, "Vendor comparison", "On-time = capped quantity received by PO required date ÷ ordered quantity, only lines due by extract")
    chart = CategoryChartData(); chart.categories = [v.replace(" ", "\n", 1) for v in vendors.values()]
    chart.add_series("On-time %", [round(score[v]["on_time"]*100,1) for v in vendors])
    s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(.8), Inches(1.65), Inches(11.6), Inches(4.9), chart)
    hot = score["V004"]
    slide(prs, "Call Continental first", f"ERP extract through {asof.isoformat()}", [
        f"Only {hot['on_time']:.1%} of due quantity arrived by required date; {hot['late_lines']} of {hot['due_lines']} due lines had a late receipt.",
        f"{hot['late_promises']} of {hot['confirmed']} dated active confirmations ({hot['late_promise_pct']:.1%}) already promised after the PO required date.",
        f"Late receipt exposure proxy: {hot['late_value']:,.0f} PO-price units, not a measured loss.",
        "Ask for capacity/lead-time reality, a recovery schedule for open work, and production's true need dates."])
    slide(prs, "What the data says—and cannot say", "Separate operational evidence from accounting and causality", [
        "Receipt reversals are signed transactions; they reduce value in the month posted.",
        "ERP PO-line received totals disagree with ledger on 169 lines; ledger drives this readout.",
        "Ostmark's confirmations are EUR; PO-line prices appear converted. Confirm PO currency and FX policy.",
        "On-time service uses receipt posting date as a proxy for arrival and PO required date as the target.",
        "Supplier mix and lead-time expectations differ; the scorecard is a call list, not a final sourcing verdict."])
    slide(prs, "Scope choices and failure points", "A working first pass, with buyer control retained", [
        "Built a local Streamlit desk and parsers for six supplied templates; new layouts and bad OCR need review.",
        "No automatic PO changes, supplier master updates, or email send.",
        "Candidate vendor part mappings are captured separately with evidence PDF; they are not approved master data.",
        "A production version would add a review workflow, OCR confidence, template monitoring, and ERP integration."])
    slide(prs, "Questions for Lisa", "These answers decide the next iteration", [
        "What is the agreed meaning of ‘confirmed’ for partial services and header-only acknowledgments?",
        "Which deviations require supplier contact, and what quantity/price/date tolerances apply?",
        "Are vendor part cross-references already approved anywhere? Who owns and signs off changes?",
        "How are revisions, split shipments, and invoices routed into Lisa's inbox?",
        "Which PO dates are true need dates versus placeholder dates?"])
    slide(prs, "Questions for the plant manager + missing data", "Needed before changing supplier policy", [
        "What service measure matters most: line fill, quantity on time, lead-time adherence, or customer impact?",
        "Need physical receipt timestamp, original and revised required dates, PO currency/FX, invoice paid amounts, supplier capacity and expedite costs.",
        "Need defect/rework, cert compliance, production shortages, and part criticality to rank business impact.",
        "Proposed next step: review Continental's overdue/open lines with scheduling, then validate the KPI and vendor part map with Lisa."])
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "beacon_erp.db")
    ap.add_argument("--out", type=Path, default=ROOT / "deliverables")
    a = ap.parse_args()
    vendors, lines, txns, by_line, conf, asof = load(a.db)
    months, monthly, score, details = metrics(vendors, lines, txns, by_line, conf, asof)
    workbook(a.out / "Vendor_performance.xlsx", vendors, months, monthly, score, details, asof)
    presentation(a.out / "Beacon_case_presentation.pptx", vendors, months, monthly, score, asof)
    print("As of", asof, "total", round(sum(x["value"] for x in score.values()),2))
    for v, s in score.items(): print(v,round(s["value"],2),f"{s['on_time']:.1%}",f"{s['late_promise_pct']:.1%}")
