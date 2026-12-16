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
    # No receipt date means there is no defensible as-of date for due-line service.
    asof = max((x["date"] for x in txns), default=None)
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
        due = [l for l in lines.values() if asof is not None and l["vendor_id"] == vendor and l["status"] != "CANCELLED" and date.fromisoformat(l["required_date"]) <= asof]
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
                         "due_qty": due_qty, "ontime_qty": ontime_qty, "on_time": ontime_qty / due_qty if due_qty else None,
                         "net_qty": net_qty, "filled": filled, "late_lines": late_lines, "late_value": late_value,
                         "confirmed": len(promised), "late_promises": late_promises,
                         "late_promise_pct": late_promises / len(promised) if promised else 0,
                         "reversal_value": reversal[vendor]}
    return months, monthly, score, details


def focus_vendor(score):
    """Choose a review candidate only when due quantity supports comparison."""
    eligible = [(vendor, s) for vendor, s in score.items() if s["due_qty"] > 0]
    if not eligible:
        return None
    return min(eligible, key=lambda item: (item[1]["on_time"], -item[1]["late_promise_pct"], -item[1]["due_qty"], item[0]))[0]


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
    summary.append(["Vendor performance", "ERP receipt extract through " + asof.isoformat() if asof else "No receipt transactions in extract"])
    focus = focus_vendor(score)
    if focus is not None:
        s = score[focus]
        summary.append(["Supplier to review", f"{s['vendor']} ({focus})"])
        summary.append(["Why", f"{s['on_time']:.1%} of due quantity received by PO required date; {s['late_promises']} of {s['confirmed']} dated active confirmations promised later than requested"])
        summary.append(["Action", "Validate PO need dates and receipt timing; discuss capacity, lead times, and a recovery plan with the supplier."])
    else:
        summary.append(["Supplier to review", "None: no due-line service can be calculated from this extract"])
    summary.append(["Measure", "Net receipt value = signed receipt quantity × PO-line unit price, in PO price units."])
    summary.append(["Currency caveat", "No currency conversion is applied. Confirm ERP PO currency and FX before using these values as financial actuals."])
    summary.append(["Timing caveat", "As-of is the latest receipt date; due metrics exclude later required dates and cancelled POs. No receipts means no due-date comparison."])
    summary.append(["Data caveat", "Receipt transactions, including reversals, drive this readout; reconcile PO-line received totals separately."])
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
        score_ws.append([v, s["vendor"], round(s["value"], 2), s["value"] / grand if grand > 0 else None, s["due_lines"], s["due_qty"], s["ontime_qty"], s["on_time"], s["filled"], s["late_lines"], round(s["late_value"], 2), s["confirmed"], s["late_promises"], s["late_promise_pct"], round(s["reversal_value"], 2)])
    for row in score_ws.iter_rows(min_row=2):
        for idx in (4, 8, 14): row[idx-1].number_format = "0.0%"
        for idx in (3, 11, 15): row[idx-1].number_format = '#,##0.00'
    line_ws = wb.create_sheet("Due-line audit")
    line_ws.append(["Vendor ID", "PO", "Line", "Part", "PO status", "Required date", "Ordered qty", "Net qty by required date", "Net qty through extract", "On-time qty (capped)", "Net late qty", "PO unit price"])
    for row in details: line_ws.append(row)
    method = wb.create_sheet("Definitions")
    for line in [
        "Received value by month: receipt_txn signed qty (R and RV) × po_line.unit_price, grouped by transaction month; returns reduce the month recorded.",
        "No currency conversion applied to PO unit_price. Confirm ERP PO currency and FX before financial use. Value is operational, not AP paid spend.",
        "On-time quantity %: for each non-cancelled PO line due by the latest ledger transaction, cap positive net receipts dated on/before required_date at ordered qty; divide summed capped qty by summed ordered qty. Blank when no due quantity exists.",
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
    total = sum(s["value"] for s in score.values())
    period = f"ERP receipt extract through {asof.isoformat()}" if asof else "No receipt transactions in this extract"
    slide(prs, "Vendor performance | ERP extract", period, [
        f"{len(vendors)} suppliers in the vendor master; {len(months)} months with receipt transactions.",
        f"Net received value: {total:,.0f} PO-price units, calculated from signed receipt quantities.",
        "Use the companion workbook for vendor and PO-line audit details."])
    if months:
        s = slide(prs, "Received value by month", f"Signed receipt quantity × PO unit price; {months[0]} to {months[-1]} • total {total:,.0f} PO-price units")
        chart = CategoryChartData(); chart.categories = months
        for v in vendors:
            chart.add_series(vendors[v], [round(monthly[(m,v)]/1e6,3) for m in months])
        s.shapes.add_chart(XL_CHART_TYPE.COLUMN_STACKED, Inches(.8), Inches(1.7), Inches(11.6), Inches(4.9), chart)
    else:
        slide(prs, "Received value by month", period, ["No receipt transactions are available to chart."])
    due_vendors = [v for v in vendors if score[v]["due_qty"] > 0]
    if due_vendors:
        s = slide(prs, "Vendor comparison", "On-time = capped quantity received by PO required date ÷ ordered quantity, for lines due by extract")
        chart = CategoryChartData(); chart.categories = [vendors[v] for v in due_vendors]
        chart.add_series("On-time %", [round(score[v]["on_time"]*100,1) for v in due_vendors])
        s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(.8), Inches(1.65), Inches(11.6), Inches(4.9), chart)
    else:
        slide(prs, "Vendor comparison", period, ["No due-line service can be calculated without a receipt-based as-of date."])
    focus = focus_vendor(score)
    if focus is not None:
        hot = score[focus]
        bullets = [
            f"{hot['on_time']:.1%} of due quantity arrived by required date; {hot['late_lines']} of {hot['due_lines']} due lines had a late receipt.",
            f"{hot['late_promises']} of {hot['confirmed']} dated active confirmations promised after the PO required date.",
            f"Late receipt exposure proxy: {hot['late_value']:,.0f} PO-price units, not a measured loss.",
            "Validate due dates and posting lag, then discuss capacity, lead times, and a recovery plan."]
        slide(prs, "Supplier to review", f"{hot['vendor']} • {period}", bullets)
    else:
        slide(prs, "Supplier review", period, ["No supplier can be ranked by on-time quantity from this extract."])
    slide(prs, "What the data says—and cannot say", "Separate operational evidence from accounting and causality", [
        "Receipt reversals are signed transactions; they reduce value in the month posted.",
        "The receipt ledger drives this readout; reconcile PO-line received totals separately.",
        "Confirm PO currency and FX policy before treating values as financial actuals.",
        "On-time service uses receipt posting date as a proxy for arrival and PO required date as the target.",
        "Supplier mix and lead-time expectations differ; the scorecard is a call list, not a final sourcing verdict."])
    slide(prs, "Questions before a supplier decision", "Validate the KPI and business impact", [
        "What service measure matters most: line fill, quantity on time, lead-time adherence, or customer impact?",
        "Need physical receipt timestamp, original and revised required dates, PO currency/FX, invoice paid amounts, supplier capacity and expedite costs.",
        "Need defect/rework, cert compliance, production shortages, and part criticality to rank business impact.",
        "Review the selected supplier's overdue/open lines with scheduling before changing supplier policy."])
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
    presentation(a.out / "Vendor_performance_readout.pptx", vendors, months, monthly, score, asof)
    print("As of", asof or "no receipts", "total", round(sum(x["value"] for x in score.values()),2))
    for v, s in score.items(): print(v,round(s["value"],2),f"{s['on_time']:.1%}" if s["on_time"] is not None else "N/A",f"{s['late_promise_pct']:.1%}")
