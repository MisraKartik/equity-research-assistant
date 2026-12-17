import sys
from html import escape as esc
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import altair as alt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.agent.graph import research_graph
from src.report.pdf_generator import generate_pdf
from src.utils.ticker_resolver import TickerResolver

CRORE = 1e7
GREEN = "#00B386"
RED = "#EB5B3C"
BLUE = "#5367FF"
AMBER = "#F59E0B"
GREY = "#94A3B8"

st.set_page_config(
    page_title="Equity Research Assistant",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --------------------------------------------------------------------------
# Groww-style design system
# --------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}
.stApp { background-color: #FFFFFF; color: #44475B; }
.block-container { padding-top: 0.5rem; padding-bottom: 4rem; max-width: 1160px; }

/* Hide Streamlit chrome */
#MainMenu, footer, div[data-testid="stToolbar"], div[data-testid="stDecoration"] { visibility: hidden; height: 0; }
header[data-testid="stHeader"] { background: transparent; height: 0; }

section[data-testid="stSidebar"] { background-color: #F8F9FA; border-right: 1px solid #ECEDEF; }

/* ---------- Top nav ---------- */
.nav {
    display: flex; align-items: center; justify-content: space-between;
    padding: 14px 0; border-bottom: 1px solid #ECEDEF; margin-bottom: 18px;
}
.nav-logo {
    display: flex; align-items: center; gap: 10px;
    font-size: 1.2rem; font-weight: 700; color: #12151C; letter-spacing: -0.02em;
}
.nav-dot {
    width: 30px; height: 30px; border-radius: 8px;
    background: linear-gradient(135deg, #00D09C 0%, #5367FF 100%);
    display: inline-flex; align-items: center; justify-content: center;
    color: #fff; font-size: 0.85rem; font-weight: 700;
}
.nav-tag {
    font-size: 0.78rem; color: #7C7E8C; font-weight: 500;
    background: #F4F5F7; padding: 5px 12px; border-radius: 999px;
}

/* ---------- Search ---------- */
div[data-testid="stTextInput"] input {
    background-color: #F4F5F7 !important; border: 1px solid transparent !important;
    border-radius: 10px !important; color: #12151C !important;
    padding: 12px 16px !important; font-size: 0.95rem !important;
}
div[data-testid="stTextInput"] input:focus {
    border-color: #00B386 !important; box-shadow: 0 0 0 1px #00B386 !important;
    background-color: #FFFFFF !important;
}
div[data-testid="stForm"] { border: none !important; padding: 0 !important; }
div[data-testid="stFormSubmitButton"] button,
div[data-testid="stDownloadButton"] button {
    background-color: #00B386 !important; color: #FFFFFF !important; border: none !important;
    border-radius: 10px !important; font-weight: 600 !important; padding: 0.65rem 1rem !important;
    transition: background-color 0.15s ease;
}
div[data-testid="stFormSubmitButton"] button:hover,
div[data-testid="stDownloadButton"] button:hover { background-color: #009A73 !important; }

/* ---------- Suggested company pills ---------- */
div[data-testid="stPills"] {
    margin-top: 2px;
}
div[data-testid="stButtonGroup"] {
    gap: 6px !important;
    flex-wrap: wrap !important;
}
div[data-testid="stButtonGroup"] button {
    background: #FFFFFF !important;
    color: #44475B !important;
    border: 1px solid #E5E7EB !important;
    border-radius: 999px !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    padding: 4px 14px !important;
    min-height: 30px !important;
    transition: all 0.15s ease;
}
div[data-testid="stButtonGroup"] button:hover {
    border-color: #00B386 !important;
    color: #00B386 !important;
    background: #ECFDF5 !important;
}
div[data-testid="stButtonGroup"] button[kind="segmented_controlActive"],
div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-segmented_controlActive"],
div[data-testid="stButtonGroup"] button[kind="pillsActive"],
div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] {
    background: #E6F8F3 !important;
    color: #00B386 !important;
    border-color: #00B386 !important;
    font-weight: 600 !important;
}

/* ---------- Underline tabs ---------- */
div[data-baseweb="tab-list"] { gap: 28px; border-bottom: 1px solid #ECEDEF; margin-bottom: 22px; }
button[data-baseweb="tab"] {
    padding: 10px 0 !important; color: #7C7E8C !important; font-weight: 600 !important;
    font-size: 0.95rem !important; background: transparent !important;
}
button[data-baseweb="tab"][aria-selected="true"] { color: #00B386 !important; }
div[data-baseweb="tab-highlight"] { background-color: #00B386 !important; height: 2px !important; }

/* ---------- Stock header ---------- */
.stock-head { display: flex; align-items: center; gap: 16px; }
.stock-avatar {
    width: 56px; height: 56px; border-radius: 12px; flex-shrink: 0;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.25rem; font-weight: 700; color: #00B386;
    background: #E6F8F3; border: 1px solid #CFF1E7;
}
.stock-title { font-size: 1.5rem; font-weight: 700; color: #12151C; letter-spacing: -0.02em; line-height: 1.2; margin: 0; }
.stock-sub { font-size: 0.85rem; color: #7C7E8C; margin-top: 3px; }
.stock-pills { display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap; }
.stock-pill { font-size: 0.72rem; font-weight: 600; color: #44475B; background: #F4F5F7; padding: 3px 9px; border-radius: 6px; white-space: nowrap; }
.price-row { display: flex; align-items: baseline; gap: 12px; margin: 22px 0 2px 0; flex-wrap: wrap; }
.price { font-size: 2.3rem; font-weight: 700; color: #12151C; letter-spacing: -0.03em; }
.chg-pos { font-size: 1rem; font-weight: 600; color: #00B386; }
.chg-neg { font-size: 1rem; font-weight: 600; color: #EB5B3C; }
.chg-lbl { font-size: 0.85rem; color: #7C7E8C; font-weight: 500; }

/* ---------- Cards ---------- */
.g-card {
    background: #FFFFFF; border: 1px solid #ECEDEF; border-radius: 14px;
    padding: 20px 22px; margin-bottom: 16px;
    box-shadow: 0 1px 2px rgba(18, 21, 28, 0.03);
    transition: border-color 0.15s ease;
}
.g-card:hover { border-color: #D8DCE3; }
.g-title, .g-card-title { font-size: 1.05rem; font-weight: 600; color: #12151C; margin-bottom: 12px; }
.g-sub { font-size: 0.78rem; color: #7C7E8C; font-weight: 500; margin-left: 6px; }
.g-text { font-size: 0.9rem; color: #44475B; line-height: 1.7; margin: 0; }
.g-text + .g-title { margin-top: 20px; }
.g-muted { font-size: 0.88rem; color: #44475B; line-height: 1.65; margin: 0; }

/* ---------- KPI Chips (Financials Tab) ---------- */
.chip-row {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
    margin-bottom: 16px;
}
.chip {
    border: 1px solid #ECEDEF;
    border-radius: 12px;
    padding: 16px 18px;
    background: #FFFFFF;
    box-shadow: 0 1px 2px rgba(18, 21, 28, 0.03);
}
.chip-lbl { font-size: 0.8rem; color: #7C7E8C; font-weight: 600; }
.chip-val { font-size: 1.45rem; font-weight: 700; color: #12151C; margin-top: 4px; letter-spacing: -0.02em; }
.chip-badge {
    display: inline-block;
    margin-top: 7px;
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
}

/* ---------- 52W range ---------- */
.rng-top { display: flex; justify-content: space-between; font-size: 0.78rem; color: #7C7E8C; font-weight: 500; margin-bottom: 8px; }
.rng-track { position: relative; height: 4px; border-radius: 999px; background: #E5E7EB; margin: 14px 0 10px 0; }
.rng-fill { position: absolute; top: 0; left: 0; height: 4px; border-radius: 999px; background: linear-gradient(90deg, #EB5B3C 0%, #F59E0B 50%, #00B386 100%); opacity: .35; width: 100%; }
.rng-mark { position: absolute; top: -26px; transform: translateX(-50%); text-align: center; font-size: 0.74rem; font-weight: 600; color: #12151C; white-space: nowrap; }
.rng-mark:after { content: ""; display: block; margin: 2px auto 0 auto; width: 0; height: 0; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 7px solid #12151C; }
.rng-vals { display: flex; justify-content: space-between; font-size: 0.95rem; font-weight: 600; color: #12151C; }

/* ---------- Fundamentals ---------- */
.fund-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 11px 0; border-bottom: 1px solid #F2F3F5; font-size: 0.88rem; }
.fund-row:last-child { border-bottom: none; }
.fund-label { color: #7C7E8C; font-weight: 500; }
.fund-val { color: #12151C; font-weight: 600; }

/* ---------- Shareholding ---------- */
.sh-stack { display: flex; height: 10px; border-radius: 999px; overflow: hidden; background: #F4F5F7; margin-bottom: 16px; gap: 2px; }
.sh-seg { height: 10px; }
.sh-row { display: flex; justify-content: space-between; align-items: center; padding: 7px 0; font-size: 0.86rem; }
.sh-name { color: #44475B; font-weight: 500; display: flex; align-items: center; gap: 9px; }
.sh-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
.sh-pct { color: #12151C; font-weight: 600; }

/* ---------- Strengths / risks / lists ---------- */
.sr-item { display: flex; gap: 11px; padding: 10px 0; border-bottom: 1px solid #F4F5F7; font-size: 0.88rem; color: #44475B; line-height: 1.55; }
.sr-item:last-child { border-bottom: none; }
.sr-ico { flex-shrink: 0; width: 20px; height: 20px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 0.7rem; font-weight: 700; margin-top: 1px; }
.sr-good { background: #E6F8F3; color: #00B386; }
.sr-bad { background: #FDECE8; color: #EB5B3C; }
.sr-plain { background: #F4F5F7; color: #7C7E8C; }

/* ---------- News ---------- */
.news-card { border: 1px solid #ECEDEF; border-radius: 12px; padding: 16px 18px; margin-bottom: 10px; background: #FFFFFF; transition: border-color 0.15s ease; }
.news-card:hover { border-color: #D8DCE3; }
.news-card a { color: #12151C; text-decoration: none; font-weight: 600; font-size: 0.95rem; line-height: 1.4; }
.news-card a:hover { color: #00B386; }
.news-meta { font-size: 0.78rem; color: #7C7E8C; margin: 5px 0 6px 0; }
.news-snippet { font-size: 0.86rem; color: #44475B; line-height: 1.55; margin: 0; }

/* ---------- Empty state ---------- */
.empty { text-align: center; padding: 72px 20px; }
.empty-ico { font-size: 2.5rem; }
.empty-h { font-size: 1.35rem; font-weight: 700; color: #12151C; margin: 12px 0 6px 0; letter-spacing: -0.02em; }
.empty-p { font-size: 0.94rem; color: #7C7E8C; max-width: 480px; margin: 0 auto; line-height: 1.6; }

@media (max-width: 820px) {
    .chip-row { grid-template-columns: repeat(2, 1fr); }
    .price { font-size: 1.9rem; }
    .nav-tag { display: none; }
}
@media (max-width: 520px) {
    .chip-row { grid-template-columns: 1fr; }
}
</style>
""",
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def fmt_cr(val: float | None) -> str:
    return f"₹{val / CRORE:,.0f} Cr" if val is not None else "N/A"


def fmt_num(val: float | None, prefix: str = "", suffix: str = "", decimals: int = 2) -> str:
    return f"{prefix}{val:,.{decimals}f}{suffix}" if val is not None else "N/A"


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def initials(name: str) -> str:
    parts = [p for p in name.replace("&", " ").split() if p]
    return ("".join(p[0] for p in parts[:2]) or "?").upper()


def growth(curr: float | None, prev: float | None) -> float | None:
    if curr is None or not prev:
        return None
    return ((curr - prev) / abs(prev)) * 100


def chip_html(label: str, value: float | None, pct: float | None) -> str:
    val = fmt_cr(value)
    if pct is None:
        badge = '<div class="chip-badge" style="background:#F4F5F7;color:#7C7E8C;">—</div>'
    elif pct >= 0:
        badge = f'<div class="chip-badge" style="background:#ECFDF5;color:{GREEN};">↑ +{pct:.1f}% YoY</div>'
    else:
        badge = f'<div class="chip-badge" style="background:#FEF2F2;color:{RED};">↓ {pct:.1f}% YoY</div>'
    return f'<div class="chip"><div class="chip-lbl">{esc(label)}</div><div class="chip-val">{val}</div>{badge}</div>'


def sr_list(items, icon: str, cls: str) -> str:
    return "".join(
        f'<div class="sr-item"><span class="sr-ico {cls}">{icon}</span><span>{esc(str(s))}</span></div>'
        for s in items
    )


@st.cache_resource
def load_resolver() -> TickerResolver:
    return TickerResolver()


def price_chart(df: pd.DataFrame, color: str) -> alt.Chart:
    gradient = alt.Gradient(
        gradient="linear",
        stops=[
            alt.GradientStop(color=rgba(color, 0.0), offset=0),
            alt.GradientStop(color=rgba(color, 0.22), offset=1),
        ],
        x1=1, x2=1, y1=1, y2=0,
    )
    base = alt.Chart(df).encode(
        x=alt.X(
            "date:T",
            axis=alt.Axis(
                title=None, grid=False, domain=False, ticks=False,
                labelColor="#7C7E8C", labelFontSize=11, tickCount=6, format="%b %Y",
            ),
        ),
        y=alt.Y("close:Q", scale=alt.Scale(zero=False, nice=True), axis=None),
    )
    area = base.mark_area(color=gradient, line={"color": color, "strokeWidth": 2}, interpolate="monotone")

    nearest = alt.selection_point(nearest=True, on="mouseover", fields=["date"], empty=False, clear="mouseout")
    selectors = base.mark_point(opacity=0).add_params(nearest)
    dots = base.mark_circle(size=70, color=color, opacity=1).transform_filter(nearest)
    rule = (
        base.mark_rule(color="#C7CAD1", strokeDash=[3, 3])
        .encode(
            tooltip=[
                alt.Tooltip("date:T", title="Date", format="%d %b %Y"),
                alt.Tooltip("close:Q", title="Close (₹)", format=",.2f"),
            ]
        )
        .transform_filter(nearest)
    )
    return (
        alt.layer(area, selectors, rule, dots)
        .properties(height=300, width="container")
        .configure_view(strokeWidth=0)
    )


def render_fundamentals_html(snap) -> str:
    items = [
        ("Market Cap", fmt_cr(snap.market_cap)),
        ("ROE", fmt_num(snap.roe, suffix="%")),
        ("P/E Ratio (TTM)", fmt_num(snap.pe_ratio)),
        ("EPS (TTM)", fmt_num(snap.eps, prefix="₹")),
        ("P/B Ratio", fmt_num(snap.pb_ratio)),
        ("Div Yield", fmt_num(snap.dividend_yield, suffix="%")),
        ("Industry P/E", fmt_num(snap.industry_pe)),
        ("Book Value", fmt_num(snap.book_value, prefix="₹")),
        ("Debt to Equity", fmt_num(snap.debt_to_equity)),
        ("Face Value", fmt_num(snap.face_value, prefix="₹", decimals=0)),
    ]
    rows = "".join(
        f'<div class="fund-row"><span class="fund-label">{k}</span><span class="fund-val">{v}</span></div>'
        for k, v in items
    )
    return f'<div class="g-card"><div class="g-title">Fundamentals</div>{rows}</div>'


def render_shareholding_html(sh) -> str:
    q_label = f'<span class="g-sub">{esc(sh.as_of_quarter)}</span>' if sh and sh.as_of_quarter else ""
    if not sh:
        return '<div class="g-card"><div class="g-title">Shareholding Pattern</div><p class="g-muted">Data unavailable.</p></div>'

    pub_other = round((sh.public_pct or 0.0) + (sh.other_pct or 0.0), 2)
    segments = [
        ("Promoters", sh.promoter_pct, GREEN),
        ("Domestic Institutions", sh.dii_pct, BLUE),
        ("Foreign Institutions", sh.fii_pct, AMBER),
        ("Retail & Other", pub_other if pub_other > 0 else None, GREY),
    ]
    segments = [(n, p, c) for n, p, c in segments if p is not None]
    if not segments:
        return f'<div class="g-card"><div class="g-title">Shareholding Pattern{q_label}</div><p class="g-muted">Breakdown unavailable.</p></div>'

    stack = "".join(
        f'<div class="sh-seg" style="width:{max(0.0, min(100.0, p))}%;background:{c};"></div>' for _, p, c in segments
    )
    rows = "".join(
        f'<div class="sh-row"><span class="sh-name"><span class="sh-dot" style="background:{c};"></span>{n}</span>'
        f'<span class="sh-pct">{p:.2f}%</span></div>'
        for n, p, c in segments
    )
    return f'<div class="g-card"><div class="g-title">Shareholding Pattern{q_label}</div><div class="sh-stack">{stack}</div>{rows}</div>'


def render_range_html(snap) -> str:
    low, high, cur = snap.fifty_two_week_low, snap.fifty_two_week_high, snap.current_price
    span = max(high - low, 0.01)
    pos = max(0.0, min(100.0, ((cur - low) / span) * 100))
    return (
        f'<div class="g-card"><div class="g-title">Performance</div>'
        f'<div class="rng-top"><span>52W Low</span><span>52W High</span></div>'
        f'<div class="rng-track"><div class="rng-fill"></div>'
        f'<div class="rng-mark" style="left:{pos:.1f}%;">₹{cur:,.2f}</div></div>'
        f'<div class="rng-vals"><span>₹{low:,.2f}</span><span>₹{high:,.2f}</span></div></div>'
    )


# --------------------------------------------------------------------------
# Research runner
# --------------------------------------------------------------------------
NODE_LABELS = {
    "resolve_ticker": "Resolved NSE/BSE ticker",
    "fetch_market": "Fetched price, fundamentals, P&L & balance sheet",
    "fetch_news_and_products": "Fetched latest news & company overview",
    "fetch_shareholding": "Fetched shareholding pattern",
    "fetch_annual_report": "Extracted annual report sections",
    "synthesize_report": "Synthesized research brief with AI",
}


def run_research(q: str) -> None:
    st.session_state.report = None
    st.session_state.pdf_bytes = None
    st.session_state.pdf_name = None
    st.session_state.error = None

    final_state: dict = {}
    try:
        with st.status(f"Researching **{q}**...", expanded=True) as status:
            for event in research_graph.stream({"user_query": q}):
                for node_name, node_output in event.items():
                    label = NODE_LABELS.get(node_name, node_name)
                    if node_output and node_output.get("error"):
                        st.error(node_output["error"])
                        final_state["error"] = node_output["error"]
                    else:
                        st.write(f"✓ {label}")
                    if isinstance(node_output, dict):
                        final_state.update(node_output)

            if final_state.get("error") or not final_state.get("report"):
                status.update(label="Research failed", state="error", expanded=True)
                st.session_state.error = final_state.get("error") or "No report was generated."
            else:
                report = final_state["report"]
                st.write("Generating PDF report...")
                pdf_path = generate_pdf(report)
                st.session_state.report = report
                st.session_state.pdf_bytes = pdf_path.read_bytes()
                st.session_state.pdf_name = pdf_path.name
                status.update(
                    label=f"Ready: {report.market_data.snapshot.company_name}",
                    state="complete",
                    expanded=False,
                )
    except Exception as exc:
        st.session_state.error = str(exc)


# --------------------------------------------------------------------------
# Session state, nav, sidebar
# --------------------------------------------------------------------------
st.session_state.setdefault("report", None)
st.session_state.setdefault("pdf_bytes", None)
st.session_state.setdefault("pdf_name", None)
st.session_state.setdefault("error", None)
st.session_state.setdefault("last_chip", None)

st.markdown(
    '<div class="nav">'
    '<div class="nav-logo"><span class="nav-dot">ER</span>Equity Research Assistant</div>'
    '<div class="nav-tag">NSE &amp; BSE &nbsp;•&nbsp; AI Equity Briefs</div>'
    "</div>",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### Ticker Lookup")
    lookup_q = st.text_input("Preview matches", placeholder="e.g., HDFC, Tata, Infosys")
    if lookup_q:
        for m in load_resolver().search(lookup_q, limit=5):
            st.markdown(f"**{m['company_name']}**  \n`{m['yf_ticker']}` ({m['exchanges']})")
    st.divider()
    st.caption(
        "**Disclaimer:** AI-generated research brief for informational and educational "
        "purposes only. Not SEBI-registered investment advice."
    )

# --------------------------------------------------------------------------
# Search + compact quick picks
# --------------------------------------------------------------------------
with st.form("research_form", clear_on_submit=False):
    col_in, col_btn = st.columns([5, 1])
    with col_in:
        query = st.text_input(
            "Search",
            placeholder="Search NSE/BSE stocks (e.g., TCS, RELIANCE, 500325, Infosys)...",
            label_visibility="collapsed",
        )
    with col_btn:
        submitted = st.form_submit_button("Research", type="primary", width="stretch")

QUICK_PICK_MAP = {
    "TCS": "TCS",
    "Reliance": "Reliance Industries",
    "HDFC Bank": "HDFC Bank",
    "Infosys": "Infosys",
    "ITC": "ITC",
}

selected_chip = st.pills(
    "Popular searches",
    options=list(QUICK_PICK_MAP.keys()),
    selection_mode="single",
    label_visibility="collapsed",
)

trigger = None
if submitted:
    if query.strip():
        st.session_state.last_chip = None
        trigger = query.strip()
    else:
        st.warning("Please enter a company name, ticker, BSE code, or ISIN.")
elif selected_chip and selected_chip != st.session_state.last_chip:
    st.session_state.last_chip = selected_chip
    trigger = QUICK_PICK_MAP[selected_chip]

if trigger:
    run_research(trigger)

if st.session_state.error:
    st.error(f"Error: {st.session_state.error}")

# --------------------------------------------------------------------------
# Stock dashboard
# --------------------------------------------------------------------------
report = st.session_state.report

if not report:
    if not st.session_state.error:
        st.markdown(
            '<div class="empty"><div class="empty-ico">📈</div>'
            '<div class="empty-h">Research any NSE or BSE stock</div>'
            '<div class="empty-p">Search by company name, ticker, BSE code or ISIN to get live prices, '
            "fundamentals, shareholding, balance sheet visuals, and an AI-written brief.</div></div>",
            unsafe_allow_html=True,
        )
else:
    snap = report.market_data.snapshot
    syn = report.synthesis
    ticker = report.resolved_ticker
    sh = report.qualitative.shareholding

    # 1D change
    chg_html = ""
    if snap.current_price is not None and snap.previous_close:
        diff = snap.current_price - snap.previous_close
        pct = (diff / snap.previous_close) * 100
        sign = "+" if diff >= 0 else ""
        cls = "chg-pos" if diff >= 0 else "chg-neg"
        arrow = "▲" if diff >= 0 else "▼"
        chg_html = (
            f'<span class="{cls}">{arrow} {sign}₹{abs(diff):,.2f} ({sign}{pct:.2f}%)</span>'
            f'<span class="chg-lbl">1D</span>'
        )

    hdr_l, hdr_r = st.columns([4, 1])
    with hdr_l:
        pills = f'<span class="stock-pill">{esc(ticker["yf_ticker"])}</span>'
        for ex in ticker["exchanges"].split(","):
            pills += f'<span class="stock-pill">{esc(ex.strip())}</span>'
        price_str = f"₹{snap.current_price:,.2f}" if snap.current_price else "N/A"
        st.markdown(
            f'<div class="stock-head">'
            f'<div class="stock-avatar">{esc(initials(snap.company_name))}</div>'
            f'<div><div class="stock-title">{esc(snap.company_name)}</div>'
            f'<div class="stock-sub">{esc(snap.sector or "N/A")} • {esc(snap.industry or "N/A")}</div>'
            f'<div class="stock-pills">{pills}</div></div></div>'
            f'<div class="price-row"><span class="price">{price_str}</span>{chg_html}</div>',
            unsafe_allow_html=True,
        )
    with hdr_r:
        st.write("")
        if st.session_state.pdf_bytes:
            st.download_button(
                label="Download PDF",
                data=st.session_state.pdf_bytes,
                file_name=st.session_state.pdf_name,
                mime="application/pdf",
                on_click="ignore",
                width="stretch",
            )

    st.write("")
    tab_overview, tab_financials, tab_ar, tab_news = st.tabs(
        ["Overview", "Financials", "Annual Report", "News"]
    )

    # ---------------- Overview ----------------
    with tab_overview:
        left, right = st.columns([1.9, 1], gap="large")

        with left:
            history = report.market_data.price_history_1y
            if history:
                price_df = pd.DataFrame([p.model_dump() for p in history])
                price_df["date"] = pd.to_datetime(price_df["date"])
                price_df = price_df.dropna(subset=["close"]).sort_values("date")

                period = st.segmented_control(
                    "Period",
                    ["1M", "3M", "6M", "1Y"],
                    default="1Y",
                    key="period",
                    label_visibility="collapsed",
                ) or "1Y"
                days = {"1M": 30, "3M": 91, "6M": 182, "1Y": 366}[period]
                view_df = price_df[price_df["date"] >= price_df["date"].max() - pd.Timedelta(days=days)]
                if len(view_df) < 2:
                    view_df = price_df

                first, last = view_df["close"].iloc[0], view_df["close"].iloc[-1]
                p_ret = (last / first - 1) * 100 if first else 0.0
                p_color = GREEN if p_ret >= 0 else RED
                p_sign = "+" if p_ret >= 0 else ""
                st.markdown(
                    f'<div class="g-muted" style="margin:6px 0 0 2px;">{period} return '
                    f'<span style="color:{p_color};font-weight:600;">{p_sign}{p_ret:.2f}%</span></div>',
                    unsafe_allow_html=True,
                )
                st.altair_chart(price_chart(view_df[["date", "close"]], p_color))

            if snap.fifty_two_week_low and snap.fifty_two_week_high and snap.current_price:
                st.markdown(render_range_html(snap), unsafe_allow_html=True)

            st.markdown(
                f'<div class="g-card">'
                f'<div class="g-title">Executive Summary</div>'
                f'<p class="g-text">{esc(syn.executive_summary)}</p>'
                f'<div class="g-title">About &amp; Products</div>'
                f'<p class="g-text">{esc(syn.company_and_products)}</p>'
                f"</div>",
                unsafe_allow_html=True,
            )

            c1, c2 = st.columns(2, gap="medium")
            with c1:
                st.markdown(
                    f'<div class="g-card"><div class="g-title">Key Strengths</div>'
                    f'{sr_list(syn.key_strengths, "✓", "sr-good")}</div>',
                    unsafe_allow_html=True,
                )
            with c2:
                st.markdown(
                    f'<div class="g-card"><div class="g-title">Key Risks</div>'
                    f'{sr_list(syn.key_risks, "!", "sr-bad")}</div>',
                    unsafe_allow_html=True,
                )

        with right:
            st.markdown(render_fundamentals_html(snap), unsafe_allow_html=True)
            st.markdown(render_shareholding_html(sh), unsafe_allow_html=True)

    # ---------------- Financials ----------------
    with tab_financials:
        fin_list = report.market_data.annual_financials
        latest = fin_list[0] if fin_list else None
        prev = fin_list[1] if len(fin_list) > 1 else None

        # 1. Crisp Groww-style KPI Row
        if latest:
            chips = (
                chip_html("Revenue", latest.total_revenue, growth(latest.total_revenue, prev.total_revenue if prev else None))
                + chip_html("EBITDA", latest.ebitda, growth(latest.ebitda, prev.ebitda if prev else None))
                + chip_html("Net Profit", latest.net_income, growth(latest.net_income, prev.net_income if prev else None))
                + chip_html("Total Assets", latest.total_assets, growth(latest.total_assets, prev.total_assets if prev else None))
            )
            st.markdown(f'<div class="chip-row">{chips}</div>', unsafe_allow_html=True)

        st.markdown(
            f'<div class="g-card"><div class="g-title">Financial Commentary</div>'
            f'<p class="g-text">{esc(syn.financial_health_commentary)}</p></div>',
            unsafe_allow_html=True,
        )

        # 2. P&L Explained + Chart
        st.markdown(
            f'<div class="g-card"><div class="g-title">Profit &amp; Loss (P&amp;L) Explained</div>'
            f'<p class="g-text">{esc(syn.pnl_explained or "Run a fresh search to generate the detailed P&L walkthrough.")}</p></div>',
            unsafe_allow_html=True,
        )

        if fin_list:
            rev_df = [r for r in reversed(fin_list) if r.total_revenue or r.net_income]
            if rev_df:
                fig_pnl = go.Figure()
                years = [f"FY{r.period.replace('FY ', '')[:4]}" for r in rev_df]
                fig_pnl.add_trace(go.Bar(name="Revenue", x=years, y=[(r.total_revenue or 0) / CRORE for r in rev_df], marker_color=GREEN))
                fig_pnl.add_trace(go.Bar(name="EBITDA", x=years, y=[(r.ebitda or 0) / CRORE for r in rev_df], marker_color=BLUE))
                fig_pnl.add_trace(go.Bar(name="Net Profit", x=years, y=[(r.net_income or 0) / CRORE for r in rev_df], marker_color=AMBER))
                fig_pnl.update_layout(
                    barmode="group",
                    title="Revenue vs. EBITDA vs. Net Profit (₹ Cr)",
                    template="plotly_white",
                    height=320,
                    margin=dict(l=20, r=20, t=45, b=20),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                )
                st.plotly_chart(fig_pnl, width="stretch", theme=None)

        # 3. Balance Sheet Explained & Visualized
        if latest and (latest.total_assets or latest.total_liabilities or latest.total_equity):
            st.markdown(
                f'<div class="g-card"><div class="g-title">Balance Sheet Explained ({esc(latest.period)})</div>'
                f'<p class="g-text">{esc(syn.balance_sheet_explained or "Assets represent what the company owns; Liabilities represent what it owes; Equity is what belongs to shareholders.")}</p></div>',
                unsafe_allow_html=True,
            )

            col_bs1, col_bs2 = st.columns(2, gap="medium")

            with col_bs1:
                asset_parts = {
                    "Cash & Short-Term Inv.": (latest.cash_and_equivalents or 0) / CRORE,
                    "Receivables (Customers owe)": (latest.accounts_receivable or 0) / CRORE,
                    "Inventory (Stock/WIP)": (latest.inventory or 0) / CRORE,
                    "Property, Plant & Equip.": (latest.net_ppe or 0) / CRORE,
                    "Goodwill & Intangibles": (latest.goodwill_and_intangibles or 0) / CRORE,
                }
                known_assets = sum(asset_parts.values())
                total_assets_cr = (latest.total_assets or 0) / CRORE
                if total_assets_cr > known_assets:
                    asset_parts["Other Assets"] = round(total_assets_cr - known_assets, 1)
                asset_parts = {k: v for k, v in asset_parts.items() if v > 0}

                fig_assets = go.Figure(
                    go.Bar(
                        y=list(asset_parts.keys()),
                        x=list(asset_parts.values()),
                        orientation="h",
                        marker_color=GREEN,
                        text=[f"₹{v:,.0f} Cr" for v in asset_parts.values()],
                        textposition="auto",
                    )
                )
                fig_assets.update_layout(
                    title=f"What It Owns — Assets (₹{total_assets_cr:,.0f} Cr)",
                    template="plotly_white",
                    height=310,
                    margin=dict(l=10, r=20, t=42, b=20),
                    yaxis=dict(autorange="reversed"),
                )
                st.plotly_chart(fig_assets, width="stretch", theme=None)

            with col_bs2:
                liab_eq_parts = {
                    "Shareholders' Equity (Owners)": (latest.total_equity or 0) / CRORE,
                    "Long-Term Debt (Banks/Bonds)": (latest.long_term_debt or 0) / CRORE,
                    "Short-Term Debt": (latest.current_debt or 0) / CRORE,
                    "Supplier Payables": (latest.accounts_payable or 0) / CRORE,
                    "Lease Obligations": (latest.lease_obligations or 0) / CRORE,
                }
                total_le_cr = ((latest.total_liabilities or 0) + (latest.total_equity or 0)) / CRORE
                known_le = sum(liab_eq_parts.values())
                if total_le_cr > known_le:
                    liab_eq_parts["Other Liabilities"] = round(total_le_cr - known_le, 1)
                liab_eq_parts = {k: v for k, v in liab_eq_parts.items() if v > 0}

                fig_le = go.Figure(
                    go.Bar(
                        y=list(liab_eq_parts.keys()),
                        x=list(liab_eq_parts.values()),
                        orientation="h",
                        marker_color=BLUE,
                        text=[f"₹{v:,.0f} Cr" for v in liab_eq_parts.values()],
                        textposition="auto",
                    )
                )
                fig_le.update_layout(
                    title=f"Claims & Funding — Liabilities + Equity (₹{total_le_cr:,.0f} Cr)",
                    template="plotly_white",
                    height=310,
                    margin=dict(l=10, r=20, t=42, b=20),
                    yaxis=dict(autorange="reversed"),
                )
                st.plotly_chart(fig_le, width="stretch", theme=None)

        # 4. Loans, Liabilities & "Who It Owes"
        st.markdown(
            f'<div class="g-card"><div class="g-title">Loans, Liabilities &amp; Who the Company Owes</div>'
            f'<p class="g-text">{esc(syn.debt_and_creditors_explained or "No creditor breakdown available yet. Check the Annual Report tab for borrowings notes.")}</p></div>',
            unsafe_allow_html=True,
        )

        # 5. Multi-Year Table
        if fin_list:
            with st.expander("View Full Multi-Year Financial Table (₹ Cr)", expanded=True):
                fin_rows = [
                    {
                        "Period": row.period,
                        "Revenue": fmt_cr(row.total_revenue),
                        "EBITDA": fmt_cr(row.ebitda),
                        "Net Profit": fmt_cr(row.net_income),
                        "Cash & Inv.": fmt_cr(row.cash_and_equivalents),
                        "Total Assets": fmt_cr(row.total_assets),
                        "Total Debt": fmt_cr(row.total_debt),
                        "Total Liabilities": fmt_cr(row.total_liabilities),
                        "Total Equity": fmt_cr(row.total_equity),
                    }
                    for row in fin_list
                ]
                st.dataframe(pd.DataFrame(fin_rows), hide_index=True, width="stretch")

    # ---------------- Annual report ----------------
    with tab_ar:
        ar = report.annual_report
        ars = syn.annual_report_summary
        fy_label = f" ({esc(ar.fiscal_year)})" if ar and ar.fiscal_year else ""
        src_html = (
            f'<p style="font-size:0.82rem;color:#7C7E8C;margin:-6px 0 0 0;">'
            f'Source: <a href="{esc(ar.pdf_url)}" target="_blank" style="color:#00B386;font-weight:500;">{esc(ar.pdf_url)}</a>'
            f' &nbsp;•&nbsp; {ar.total_pages} pages</p>'
            if ar and ar.pdf_url
            else '<p style="font-size:0.82rem;color:#7C7E8C;margin:-6px 0 0 0;">No annual report PDF link available.</p>'
        )

        st.markdown(
            f'<div class="g-card">'
            f'<div class="g-title" style="margin-bottom:8px;">Annual Report Deep Dive{fy_label}</div>'
            f'{src_html}</div>',
            unsafe_allow_html=True,
        )

        def _bullet_card(
            title: str,
            items: list[str],
            icon: str = "•",
            empty_msg: str = "Not disclosed in extracted sections.",
        ) -> str:
            body = (
                "".join(f'<div class="sr-item"><span>{icon}</span><span>{esc(str(item))}</span></div>' for item in items)
                if items
                else f'<p class="g-muted" style="color:#7C7E8C;">{esc(empty_msg)}</p>'
            )
            return f'<div class="g-card"><div class="g-title">{title}</div>{body}</div>'

        if ars:
            c1, c2 = st.columns(2, gap="medium")
            with c1:
                st.markdown(
                    f'<div class="g-card"><div class="g-title">What the Company Does</div>'
                    f'<p class="g-text">{esc(ars.what_company_does or "Not available in extracted sections.")}</p></div>',
                    unsafe_allow_html=True,
                )
            with c2:
                st.markdown(
                    f'<div class="g-card"><div class="g-title">Aim, Mission &amp; Vision</div>'
                    f'<p class="g-text">{esc(ars.aim_and_vision or "Not explicitly stated in extracted sections.")}</p></div>',
                    unsafe_allow_html=True,
                )

            c_loc, c_mgmt = st.columns([1, 1.35], gap="medium")
            with c_loc:
                st.markdown(
                    _bullet_card("Locations &amp; Offices", ars.headquarters_and_locations, icon="📍"),
                    unsafe_allow_html=True,
                )
            with c_mgmt:
                if ars.key_management:
                    mgmt_html = "".join(
                        f'<div class="fund-row">'
                        f'<span><strong style="color:#12151C;">{esc(p.name)}</strong>'
                        f'{f"<br><span style=\'font-size:0.78rem;color:#7C7E8C;\'>{esc(p.note)}</span>" if p.note else ""}</span>'
                        f'<span class="stock-pill">{esc(p.role)}</span></div>'
                        for p in ars.key_management
                    )
                else:
                    mgmt_html = '<p class="g-muted" style="color:#7C7E8C;">Management list not found in extracted sections.</p>'
                st.markdown(
                    f'<div class="g-card"><div class="g-title">Key Management &amp; Board</div>{mgmt_html}</div>',
                    unsafe_allow_html=True,
                )

            c_cur, c_fut = st.columns(2, gap="medium")
            with c_cur:
                st.markdown(
                    _bullet_card("Current Deals, Orders &amp; Partnerships", ars.current_deals_and_orders, icon="🤝"),
                    unsafe_allow_html=True,
                )
            with c_fut:
                st.markdown(
                    _bullet_card("Future Dealings, Capex &amp; Expansions", ars.future_deals_and_expansions, icon="🏗️"),
                    unsafe_allow_html=True,
                )

            c_amb, c_plg = st.columns(2, gap="medium")
            with c_amb:
                st.markdown(
                    _bullet_card("Future Ambitions &amp; Guidance", ars.future_ambitions_and_guidance, icon="🚀"),
                    unsafe_allow_html=True,
                )
            with c_plg:
                st.markdown(
                    _bullet_card("What They Pledge to Improve (ESG &amp; Ops)", ars.pledges_to_improve, icon="🌱"),
                    unsafe_allow_html=True,
                )

            c_risk, c_pen = st.columns(2, gap="medium")
            with c_risk:
                st.markdown(
                    _bullet_card("Risks &amp; Shortcomings", ars.risks_and_shortcomings, icon="⚠️"),
                    unsafe_allow_html=True,
                )
            with c_pen:
                st.markdown(
                    _bullet_card(
                        "Penalties, Fines &amp; Regulatory Actions",
                        ars.penalties_and_regulatory,
                        icon="⚖️",
                        empty_msg="No penalties or regulatory actions found in extracted sections.",
                    ),
                    unsafe_allow_html=True,
                )

            if ars.other_notable_points:
                st.markdown(
                    _bullet_card("Other Notable Highlights", ars.other_notable_points, icon="📌"),
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                _bullet_card("Annual Report Highlights", syn.annual_report_highlights, icon="•"),
                unsafe_allow_html=True,
            )

        if syn.annual_report_highlights and ars:
            with st.expander("View Executive Bullet Summary"):
                for bullet in syn.annual_report_highlights:
                    st.markdown(f"- {bullet}")

    # ---------------- News ----------------
    with tab_news:
        st.markdown(
            f'<div class="g-card"><div class="g-title">News Summary &amp; Sentiment</div>'
            f'<p class="g-text">{esc(syn.news_summary_and_sentiment)}</p></div>',
            unsafe_allow_html=True,
        )
        for n in report.qualitative.news:
            meta = " • ".join(filter(None, [n.source, n.published_date]))
            snippet = f'<p class="news-snippet">{esc(n.snippet)}</p>' if n.snippet else ""
            st.markdown(
                f'<div class="news-card">'
                f'<a href="{esc(n.url)}" target="_blank">{esc(n.title)}</a>'
                f'<div class="news-meta">{esc(meta)}</div>'
                f"{snippet}</div>",
                unsafe_allow_html=True,
            )
