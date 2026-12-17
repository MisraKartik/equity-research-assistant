from pathlib import Path
from typing import Optional

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for PDF rendering
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from src.schemas import CompanyResearchReport

CRORE = 1e7

# Clean editorial color palette
NAVY = "#0F172A"
BLUE = "#2563EB"
TEAL = "#0D9488"
AMBER = "#D97706"
SLATE = "#64748B"
LIGHT_GRID = "#E2E8F0"


def _apply_base_style(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(LIGHT_GRID)
    ax.spines["bottom"].set_color(LIGHT_GRID)
    ax.grid(axis="y", color=LIGHT_GRID, linewidth=0.8, linestyle="--")
    ax.set_axisbelow(True)
    ax.tick_params(colors=SLATE, labelsize=8.5)


def make_price_chart(report: CompanyResearchReport, out_path: Path) -> Optional[Path]:
    pts = report.market_data.price_history_1y
    if not pts:
        return None

    dates = pd.to_datetime([p.date for p in pts])
    closes = [p.close for p in pts]
    snap = report.market_data.snapshot

    fig, ax = plt.subplots(figsize=(7.2, 2.8), dpi=200)
    ax.plot(dates, closes, color=BLUE, linewidth=1.6, label="Close Price")
    ax.fill_between(dates, closes, min(closes) * 0.98, color=BLUE, alpha=0.07)

    if snap.fifty_two_week_high:
        ax.axhline(
            snap.fifty_two_week_high, color=TEAL, linestyle="--", linewidth=0.9,
            label=f"52W High: ₹{snap.fifty_two_week_high:,.0f}"
        )
    if snap.fifty_two_week_low:
        ax.axhline(
            snap.fifty_two_week_low, color=AMBER, linestyle="--", linewidth=0.9,
            label=f"52W Low: ₹{snap.fifty_two_week_low:,.0f}"
        )

    _apply_base_style(ax)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.set_ylabel("INR (₹)", fontsize=8.5, color=SLATE)
    ax.set_title("1-Year Price Performance", fontsize=10.5, fontweight="bold", color=NAVY, loc="left", pad=8)
    ax.legend(frameon=False, fontsize=7.5, loc="upper left", ncol=3)

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def make_financials_chart(report: CompanyResearchReport, out_path: Path) -> Optional[Path]:
    rows = [r for r in reversed(report.market_data.annual_financials) if r.total_revenue or r.net_income]
    if not rows:
        return None

    labels = [r.period.replace("FY ", "")[:4] for r in rows]
    rev_cr = [(r.total_revenue or 0) / CRORE for r in rows]
    ni_cr = [(r.net_income or 0) / CRORE for r in rows]

    x = range(len(labels))
    width = 0.36

    fig, ax = plt.subplots(figsize=(4.4, 2.7), dpi=200)
    b1 = ax.bar([i - width / 2 for i in x], rev_cr, width, label="Revenue", color=NAVY)
    b2 = ax.bar([i + width / 2 for i in x], ni_cr, width, label="Net Profit", color=BLUE)

    _apply_base_style(ax)
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"FY{lbl}" for lbl in labels], fontsize=8.5, color=NAVY)
    ax.set_ylabel("₹ Crores", fontsize=8.5, color=SLATE)
    ax.set_title("Revenue vs. Net Profit", fontsize=10, fontweight="bold", color=NAVY, loc="left", pad=8)
    ax.legend(frameon=False, fontsize=8, loc="upper left")

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            if h > 0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2, h,
                    f"{h:,.0f}", ha="center", va="bottom", fontsize=6.5, color=SLATE
                )

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def make_shareholding_chart(report: CompanyResearchReport, out_path: Path) -> Optional[Path]:
    sh = report.qualitative.shareholding
    if not sh:
        return None

    items = [
        ("Promoters", sh.promoter_pct or 0, NAVY),
        ("DII", sh.dii_pct or 0, BLUE),
        ("FII", sh.fii_pct or 0, TEAL),
        ("Public & Other", (sh.public_pct or 0) + (sh.other_pct or 0), "#94A3B8"),
    ]
    items = [i for i in items if i[1] > 0]
    if not items:
        return None

    labels, values, colors = zip(*items)

    fig, ax = plt.subplots(figsize=(3.2, 2.7), dpi=200)
    wedges, _, autotexts = ax.pie(
        values,
        colors=colors,
        autopct="%1.1f%%",
        pctdistance=0.76,
        startangle=90,
        wedgeprops={"width": 0.42, "edgecolor": "white", "linewidth": 1.5},
        textprops={"fontsize": 7, "color": "white", "fontweight": "bold"},
    )
    ax.legend(wedges, [f"{l} ({v:.1f}%)" for l, v in zip(labels, values)],
              frameon=False, fontsize=7.5, loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2)
    title_suffix = f" ({sh.as_of_quarter})" if sh.as_of_quarter else ""
    ax.set_title(f"Shareholding{title_suffix}", fontsize=10, fontweight="bold", color=NAVY, pad=4)

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def generate_all_charts(report: CompanyResearchReport, chart_dir: Path) -> dict[str, Optional[str]]:
    """Generate PNG charts and return file:// URIs ready for WeasyPrint."""
    chart_dir.mkdir(parents=True, exist_ok=True)
    price = make_price_chart(report, chart_dir / "price_1y.png")
    fin = make_financials_chart(report, chart_dir / "financials.png")
    sh = make_shareholding_chart(report, chart_dir / "shareholding.png")

    return {
        "price_chart": price.resolve().as_uri() if price else None,
        "financials_chart": fin.resolve().as_uri() if fin else None,
        "shareholding_chart": sh.resolve().as_uri() if sh else None,
    }
