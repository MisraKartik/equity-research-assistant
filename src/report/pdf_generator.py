import re
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML

from src.report.charts import generate_all_charts
from src.schemas import CompanyResearchReport

TEMPLATE_DIR = Path(__file__).parent / "templates"
OUTPUT_DIR = Path("outputs")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _fmt_cr(value: float | None) -> str:
    """Format raw INR into Indian ₹ Crores."""
    if value is None:
        return "N/A"
    return f"₹{value / 1e7:,.0f} Cr"


def generate_pdf(report: CompanyResearchReport, output_path: Path | None = None) -> Path:
    """Generate charts and export the full CompanyResearchReport to a styled A4 PDF."""
    symbol = report.resolved_ticker.get("nse_symbol") or report.resolved_ticker.get("bse_code") or "report"
    safe_symbol = re.sub(r"[^A-Za-z0-9_-]", "_", symbol)
    stamp = datetime.now().strftime("%Y%m%d")

    chart_dir = OUTPUT_DIR / f".charts_{safe_symbol}"
    charts = generate_all_charts(report, chart_dir)

    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("report.html")

    html_content = template.render(
        report=report,
        ticker=report.resolved_ticker,
        snap=report.market_data.snapshot,
        syn=report.synthesis,
        charts=charts,
        fmt_cr=_fmt_cr,
    )

    out_pdf = output_path or (OUTPUT_DIR / f"{safe_symbol}_research_{stamp}.pdf")
    HTML(string=html_content, base_url=str(TEMPLATE_DIR)).write_pdf(
    str(out_pdf),
    full_fonts=True,)

    return out_pdf


if __name__ == "__main__":
    from src.agent.graph import research_graph

    result = research_graph.invoke({"user_query": "TCS"})
    if result.get("error"):
        raise SystemExit(f"Error: {result['error']}")

    pdf_path = generate_pdf(result["report"])
    print(f"PDF generated successfully: {pdf_path.resolve()}")
