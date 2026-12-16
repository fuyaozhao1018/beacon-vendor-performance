"""Local buyer and plant-manager UI for the Beacon case."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
from html import escape

import altair as alt
import pandas as pd
import streamlit as st
from openpyxl import load_workbook

from reconcile import ROOT, make_workbook
from vendor_readout import load, metrics, presentation, workbook


st.set_page_config(page_title="Beacon | Purchasing desk", page_icon="◼", layout="wide")
st.markdown("""
<style>
  .stApp, [data-testid="stAppViewContainer"] {background: #F5F1E9; color: #24211D;}
  [data-testid="stHeader"] {background: rgba(245, 241, 233, .95);}
  .block-container {padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1450px;}
  h1, h2, h3 {color: #24211D !important; font-family: Georgia, 'Times New Roman', serif; letter-spacing: -.025em;}
  h2 {margin-top: .6rem;}
  p, label, [data-testid="stMarkdownContainer"] {color: #36312B;}
  .hero {border-top: 2px solid #24211D; border-bottom: 1px solid #CFC6B8; padding: 1.35rem .1rem 1.5rem; margin: 0 0 1.5rem;}
  .eyebrow {font-size: .72rem; font-weight: 700; letter-spacing: .18em; color: #8A7455; text-transform: uppercase;}
  .hero-title {font: 2.75rem Georgia, 'Times New Roman', serif; color: #24211D; letter-spacing: -.04em; margin: .35rem 0 .4rem;}
  .hero-sub {color: #625A50; font-size: 1rem; max-width: 750px; line-height: 1.5;}
  div[data-testid="stMetric"] {background: #FFFCF6; border: 1px solid #DAD1C3; border-radius: 8px; padding: 15px 18px; box-shadow: 0 3px 12px rgba(48, 39, 27, .035);}
  div[data-testid="stMetricLabel"] {color: #73695C; font-size: .8rem; letter-spacing: .025em;}
  div[data-testid="stMetricValue"] {color: #24211D; font-family: Georgia, 'Times New Roman', serif;}
  .supplier-metric {background: #FFFCF6; border: 1px solid #DAD1C3; border-radius: 8px; padding: 15px 18px; min-height: 112px; box-shadow: 0 3px 12px rgba(48, 39, 27, .035);}
  .supplier-metric-label {color: #73695C; font-size: .8rem; letter-spacing: .025em; margin-bottom: .38rem;}
  .supplier-metric-value {color: #24211D; font: clamp(1.2rem, 1.8vw, 1.65rem)/1.2 Georgia, 'Times New Roman', serif; white-space: normal; overflow-wrap: anywhere;}
  div[data-testid="stTabs"] [data-baseweb="tab-list"] {gap: 1.3rem; border-bottom: 1px solid #CFC6B8;}
  div[data-testid="stTabs"] button[data-baseweb="tab"] {font-weight: 650; color: #6B6257; padding: .75rem .2rem;}
  div[data-testid="stTabs"] button[aria-selected="true"] {color: #24211D;}
  div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {background: #8B6B4A;}
  div[data-testid="stVerticalBlockBorderWrapper"] > div {border-color: #DAD1C3;}
  [data-testid="stDataFrame"] {border: 1px solid #DAD1C3; border-radius: 8px; overflow: hidden;}
  button[kind="primary"] {background: #8B6B4A; border-color: #8B6B4A; color: #FFFFFF; border-radius: 6px;}
  button[kind="primary"]:hover {background: #755535; border-color: #755535; color: #FFFFFF;}
  button[kind="primary"] p, button[kind="primary"] span {color: #FFFFFF !important;}
  button[kind="primary"]:disabled {background: #D7C7B3; border-color: #D7C7B3; color: #5E5143;}
  button[kind="primary"]:disabled p, button[kind="primary"]:disabled span {color: #5E5143 !important;}
  .insight {background: #EAE2D3; border-left: 4px solid #A88B5A; padding: 1rem 1.2rem; margin: 1.1rem 0 1.3rem; color: #302B25; line-height: 1.55;}
  .insight strong {color: #24211D;}
  .small-note {color: #6D6459; font-size: .91rem;}
</style>
""", unsafe_allow_html=True)


def sheet_frame(blob, name):
    ws = load_workbook(BytesIO(blob), read_only=True, data_only=True)[name]
    values = ws.values
    header = next(values)
    return pd.DataFrame(values, columns=header)


def local_signature(paths):
    digest = hashlib.sha256()
    for path in paths:
        digest.update(str(path.relative_to(ROOT)).encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


@st.cache_data(show_spinner=False)
def build_sample_queue(signature):
    with TemporaryDirectory() as tmp:
        target = Path(tmp) / "queue.xlsx"
        make_workbook(ROOT / "data", target)
        return target.read_bytes()


def sample_queue():
    sources = [ROOT / "data" / "open_pos.csv", *sorted((ROOT / "data" / "confirmations").glob("*.pdf"))]
    if (ROOT / "ocr_cache.json").exists():
        sources.append(ROOT / "ocr_cache.json")
    sources.append(ROOT / "reconcile.py")
    return build_sample_queue(local_signature(sources))


def uploaded_queue(csv_file, pdf_files):
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        data = base / "data"
        pdf_dir = data / "confirmations"
        pdf_dir.mkdir(parents=True)
        (data / "open_pos.csv").write_bytes(csv_file.getvalue())
        seen = set()
        for item in pdf_files:
            name = Path(item.name).name
            if not name.lower().endswith(".pdf") or name in seen:
                raise ValueError(f"Invalid or duplicate PDF name: {name}")
            seen.add(name)
            (pdf_dir / name).write_bytes(item.getvalue())
        target = base / "queue.xlsx"
        make_workbook(data, target)
        return target.read_bytes()


def uploaded_readout(db_file):
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        db = base / "beacon_erp.db"
        db.write_bytes(db_file.getvalue())
        vendors, lines, txns, by_line, conf, asof = load(db)
        months, monthly, score, details = metrics(vendors, lines, txns, by_line, conf, asof)
        out = base / "out"
        workbook(out / "Vendor_performance.xlsx", vendors, months, monthly, score, details, asof)
        presentation(out / "Vendor_performance_readout.pptx", vendors, months, monthly, score, asof)
        return (out / "Vendor_performance.xlsx").read_bytes(), (out / "Vendor_performance_readout.pptx").read_bytes()


@st.cache_data(show_spinner=False)
def build_sample_readout(signature):
    class LocalUpload:
        def getvalue(self):
            return (ROOT / "data" / "beacon_erp.db").read_bytes()
    return uploaded_readout(LocalUpload())


def sample_readout():
    source = ROOT / "data" / "beacon_erp.db"
    return build_sample_readout(local_signature([source, ROOT / "vendor_readout.py"]))


def render_queue(blob, source_dir=None, upload_lookup=None):
    queue = sheet_frame(blob, "Action queue")
    docs = sheet_frame(blob, "Documents")
    candidates = sheet_frame(blob, "Vendor PN candidates")
    counts = queue["Priority"].value_counts()
    a, b, c, d = st.columns(4)
    a.metric("PO lines reviewed", len(queue))
    b.metric("High priority", int(counts.get("HIGH", 0)))
    c.metric("Needs review", int(counts.get("MEDIUM", 0)))
    d.metric("Matched", int(counts.get("OK", 0)))
    st.caption("Each row is one open PO line. Start with HIGH. Open the source PDF before contacting a vendor or changing a PO.")
    priorities = st.multiselect("Priority", ["HIGH", "MEDIUM", "OK"], default=["HIGH", "MEDIUM"])
    vendors = sorted(queue["Vendor"].dropna().unique().tolist())
    vendor_filter = st.multiselect("Vendor", vendors)
    view = queue[queue["Priority"].isin(priorities)]
    if vendor_filter:
        view = view[view["Vendor"].isin(vendor_filter)]
    selected = st.dataframe(view, width="stretch", height=500, hide_index=True, key="queue_table",
                            on_select="rerun", selection_mode="single-row",
                            column_config={"PO unit price": st.column_config.NumberColumn(format="%.4f"),
                                           "Source PDF": st.column_config.TextColumn(width="medium"),
                                           "Flags": st.column_config.TextColumn(width="large")})
    if selected.selection.rows:
        item = view.iloc[selected.selection.rows[0]]
        st.markdown(f"**Selected:** {item['PO']} · line {item['Line']} · {item['Beacon PN']}")
        st.write(f"**Finding:** {item['Flags']}")
        st.write(f"**Buyer action:** {item['Buyer action']}")
        sources = [name.strip() for name in str(item["Source PDF"] or "").split(";") if name.strip()]
        for name in sources:
            if source_dir is not None and (source_dir / name).exists():
                content = (source_dir / name).read_bytes()
            elif upload_lookup is not None and name in upload_lookup:
                content = upload_lookup[name]
            else:
                continue
            st.download_button(f"Open source: {name}", content, name, "application/pdf", key=f"row_source_{name}")
    else:
        st.caption("Select a row to see the buyer action and open its source PDF.")
    st.download_button("Download Lisa's Excel action queue", blob, "Lisa_confirmation_queue.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
    with st.expander("Source documents and exceptions"):
        st.dataframe(docs, width="stretch", hide_index=True)
        names = docs["PDF"].dropna().tolist()
        if names:
            chosen = st.selectbox("Open source PDF", names)
            content = None
            if source_dir is not None and (source_dir / chosen).exists():
                content = (source_dir / chosen).read_bytes()
            elif upload_lookup is not None and chosen in upload_lookup:
                content = upload_lookup[chosen]
            if content:
                st.download_button("Open / download selected PDF", content, chosen, "application/pdf")
    with st.expander("Candidate vendor part mappings"):
        st.caption("These mappings are inferred from the supplied PO context. A buyer or engineer should approve them before updating master data.")
        st.dataframe(candidates, width="stretch", hide_index=True)


def render_readout(book, deck):
    score = sheet_frame(book, "Vendor scorecard")
    monthly = sheet_frame(book, "Received value by month")
    monthly = monthly[monthly["Receipt month"] != "Total"]
    total = float(score["Net received value"].sum())
    due = score[score["Due qty"] > 0].copy()
    due = due.sort_values(["On-time qty %", "Late promise %", "Due qty", "Vendor ID"],
                          ascending=[True, False, False, True])
    hot = due.iloc[0] if not due.empty else None
    a, b, c = st.columns(3)
    a.metric("Net received value", f"{total:,.0f}", help="PO-price equivalent; confirm ERP currency for financial reporting")
    supplier_name = escape(str(hot["Vendor"])) if hot is not None else "N/A"
    b.markdown(f"<div class='supplier-metric'><div class='supplier-metric-label'>Supplier to review</div>"
               f"<div class='supplier-metric-value'>{supplier_name}</div></div>", unsafe_allow_html=True)
    c.metric("On-time qty", f"{hot['On-time qty %']:.1%}" if hot is not None else "N/A")
    if hot is not None:
        st.markdown(
            f"<div class='insight'><strong>Why review {escape(str(hot['Vendor']))}</strong><br>"
            f"Lowest on-time quantity among suppliers with due lines ({hot['On-time qty %']:.1%}). "
            f"{hot['Promised after required']} of {hot['Dated confirmations']} dated active confirmations "
            f"promised after the PO required date.</div>",
            unsafe_allow_html=True,
        )
    else:
        st.info("No due-line service can be calculated from this extract. Add receipt transactions to establish an as-of date.")
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("Received value by month")
        st.caption("Net receipt value at PO-line price")
        month_data = monthly[["Receipt month", "All vendors"]].rename(columns={"All vendors": "Value"}).copy()
        if month_data.empty:
            st.info("No receipt transactions to chart.")
        else:
            month_data["Month"] = month_data["Receipt month"].str.replace("-", "/", regex=False)
            chart = (alt.Chart(month_data)
                 .mark_bar(color="#8B6B4A", cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
                 .encode(
                     x=alt.X("Month:N", sort=month_data["Month"].tolist(),
                             axis=alt.Axis(title=None, labelAngle=0, labelLimit=80,
                                           labelOverlap=False, labelFontSize=10, labelPadding=9)),
                     y=alt.Y("Value:Q", axis=alt.Axis(title=None, format="~s", tickCount=5)),
                     tooltip=[alt.Tooltip("Month:N"), alt.Tooltip("Value:Q", title="Net value", format=",.0f")],
                 ).properties(height=300)
                 .configure_axis(labelColor="#554D43", domainColor="#AFA596", tickColor="#AFA596",
                                 gridColor="#DDD5C9", titleColor="#554D43")
                 .configure_view(stroke=None))
            st.altair_chart(chart, width="stretch")
    with right:
        st.subheader("On-time quantity by vendor")
        st.caption("Quantity received by required date ÷ ordered quantity")
        rate_data = due[["Vendor ID", "Vendor", "On-time qty %"]].rename(columns={"On-time qty %": "Rate"}).copy()
        if rate_data.empty:
            st.info("No due PO lines to compare.")
        else:
            chart = (alt.Chart(rate_data)
                 .mark_bar(size=23, cornerRadiusEnd=3, color="#8B6B4A")
                 .encode(
                     y=alt.Y("Vendor:N", sort=alt.SortField(field="Rate", order="descending"),
                             axis=alt.Axis(title=None, labelLimit=300, labelFontSize=11, labelPadding=9)),
                     x=alt.X("Rate:Q", scale=alt.Scale(domain=[0, 1]),
                             axis=alt.Axis(title=None, format=".0%", tickCount=5)),
                     tooltip=[alt.Tooltip("Vendor:N"), alt.Tooltip("Rate:Q", format=".1%", title="On time")],
                 ).properties(height=300)
                 .configure_axis(labelColor="#554D43", domainColor="#AFA596", tickColor="#AFA596",
                                 gridColor="#DDD5C9", titleColor="#554D43")
                 .configure_view(stroke=None))
            st.altair_chart(chart, width="stretch")
    with st.expander("Vendor scorecard and definitions"):
        st.dataframe(score, width="stretch", hide_index=True)
        st.caption("Net receipt value uses signed receipt transactions. Due-date service excludes cancelled lines and lines not yet due by the extract's latest receipt date. Posting date stands in for physical arrival.")
    x, y = st.columns(2)
    x.download_button("Download vendor performance workbook", book, "Vendor_performance.xlsx",
                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
    y.download_button("Download presentation", deck, "Vendor_performance_readout.pptx",
                      "application/vnd.openxmlformats-officedocument.presentationml.presentation")


st.markdown("""
<div class="hero">
  <div class="eyebrow">Beacon Fasteners &nbsp; / &nbsp; Purchasing Intelligence</div>
  <div class="hero-title">A clearer view of every order.</div>
  <div class="hero-sub">Review supplier confirmations, find the exceptions that need a call, and see how vendors perform over time.</div>
</div>
""", unsafe_allow_html=True)
tab_queue, tab_readout = st.tabs(["Lisa · confirmation queue", "Plant manager · vendor performance"])

with tab_queue:
    st.subheader("Supplier confirmation review")
    has_case_data = (ROOT / "data" / "open_pos.csv").exists() and (ROOT / "data" / "confirmations").exists()
    modes = (["Use included case data"] if has_case_data else []) + ["Upload a new batch"]
    mode = st.radio("Data source", modes, horizontal=True, key="queue_mode")
    if mode == "Use included case data":
        render_queue(sample_queue(), ROOT / "data" / "confirmations")
    else:
        st.caption("Upload open_pos.csv and PDF acknowledgments. The parser supports the six supplier templates in this case.")
        csv_file = st.file_uploader("Open PO CSV", type="csv", key="po_csv")
        pdf_files = st.file_uploader("Confirmation PDFs", type="pdf", accept_multiple_files=True, key="pdfs")
        signature = None
        if csv_file and pdf_files:
            fingerprint = hashlib.sha256(csv_file.getvalue())
            for item in sorted(pdf_files, key=lambda x: x.name):
                fingerprint.update(item.name.encode())
                fingerprint.update(item.getvalue())
            signature = fingerprint.hexdigest()
        if st.button("Review this batch", type="primary", disabled=not(csv_file and pdf_files)):
            try:
                with st.spinner("Reading PDFs and matching PO lines..."):
                    st.session_state["queue_blob"] = uploaded_queue(csv_file, pdf_files)
                    st.session_state["queue_sources"] = {Path(p.name).name: p.getvalue() for p in pdf_files}
                    st.session_state["queue_signature"] = signature
            except Exception as exc:
                st.error(f"Could not process this batch: {exc}")
        if signature and signature == st.session_state.get("queue_signature"):
            render_queue(st.session_state["queue_blob"], upload_lookup=st.session_state.get("queue_sources"))

with tab_readout:
    st.subheader("Historical vendor performance")
    has_erp = (ROOT / "data" / "beacon_erp.db").exists()
    modes = (["Use included ERP extract"] if has_erp else []) + ["Upload an ERP extract"]
    mode = st.radio("Data source", modes, horizontal=True, key="erp_mode")
    if mode == "Use included ERP extract":
        render_readout(*sample_readout())
    else:
        st.caption("Upload a SQLite extract with the same ERP schema. Reports are generated from signed receipt transactions.")
        db_file = st.file_uploader("ERP SQLite database", type="db", key="erp_db")
        signature = hashlib.sha256(db_file.getvalue()).hexdigest() if db_file else None
        if st.button("Build vendor readout", type="primary", disabled=db_file is None):
            try:
                with st.spinner("Calculating receipt history..."):
                    st.session_state["readout_blobs"] = uploaded_readout(db_file)
                    st.session_state["readout_signature"] = signature
            except Exception as exc:
                st.error(f"Could not read this ERP extract: {exc}")
        if signature and signature == st.session_state.get("readout_signature"):
            render_readout(*st.session_state["readout_blobs"])
