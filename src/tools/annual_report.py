import re
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin

import pymupdf  # Replaces deprecated `import fitz`
import requests
from bs4 import BeautifulSoup

from src.schemas import AnnualReportData
from src.tools.news_search import _tavily_client

REPORTS_DIR = Path("data/raw_reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/pdf,*/*",
}

# Section keywords commonly found in Indian NSE/BSE annual reports
TARGET_SECTIONS: dict[str, list[str]] = {
    "chairman_ceo_message": [
        "chairman's message", "chairman message", "letter to shareholders",
        "ceo's message", "ceo message", "md's message", "message from the chairman",
    ],
    "vision_and_about": [
        "about the company", "company overview", "who we are",
        "our vision", "vision and mission", "mission and values", "at a glance",
    ],
    "mda": [
        "management discussion and analysis",
        "management discussion & analysis",
        "md&a",
    ],
    "orders_and_expansion": [
        "order book", "capacity expansion", "strategic initiatives",
        "growth drivers", "capex", "outlook and future", "expansion plan",
    ],
    "risks_and_opportunities": [
        "risks and concerns", "risk management", "key risks",
        "threats, risks", "opportunities and threats",
    ],
    "sustainability_and_pledges": [
        "sustainability", "esg targets", "net zero", "decarbonisation",
        "business responsibility and sustainability", "brsr",
    ],
    "penalties_and_litigation": [
        "penalties", "fines", "stricturers", "strictures",
        "show cause", "regulatory action", "contingent liabilities",
        "details of fines", "non-compliance", "litigation",
    ],
    "locations_and_profile": [
        "registered office", "corporate office", "manufacturing facilities",
        "plant locations", "general disclosures", "corporate information",
    ],
    "management_and_board": [
        "board of directors", "key managerial personnel", "leadership team",
        "management team", "executive committee", "composition of the board",
    ],
    "borrowings_and_debt": [
        "non-current borrowings", "current borrowings", "long-term borrowings",
        "secured loans", "unsecured loans", "debentures", "lease liabilities",
    ],
}



def find_annual_report_url(company_name: str, symbol: str = "") -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Return (pdf_url, fiscal_year, source). Checks Screener.in first, then web search."""
    sym = symbol.upper().replace(".NS", "").replace(".BO", "").strip()

    # 1. Primary: Screener.in Documents -> Annual Reports
    if sym:
        for page_url in (
            f"https://www.screener.in/company/{sym}/consolidated/",
            f"https://www.screener.in/company/{sym}/",
        ):
            try:
                resp = requests.get(page_url, headers=HEADERS, timeout=15)
                if resp.status_code != 200:
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
                doc_section = soup.find("section", id="documents")
                if not doc_section:
                    continue

                for div in doc_section.find_all("div", class_="documents"):
                    heading = div.find(["h3", "h4"])
                    if heading and "annual report" in heading.get_text(strip=True).lower():
                        first_link = div.find("a", href=True)
                        if first_link:
                            href = urljoin(page_url, first_link["href"])
                            link_text = first_link.get_text(" ", strip=True)
                            fy_match = re.search(r"(?:FY\s?)?20\d{2}", link_text)
                            fy = f"FY{fy_match.group(0).replace('FY', '').strip()}" if fy_match else None
                            return href, fy, "screener"
            except Exception as exc:
                print(f"[annual_report] Screener lookup failed for {page_url}: {exc}")

    # 2. Fallback: Web search for latest PDF
    query = f"{company_name} annual report FY2026 OR FY2025 filetype:pdf"
    client = _tavily_client()
    if client:
        try:
            resp = client.search(query=query, search_depth="basic", max_results=5)
            for item in resp.get("results", []):
                url = item.get("url", "")
                if url.lower().endswith(".pdf"):
                    fy_match = re.search(r"(?:FY\s?)?20\d{2}", f"{item.get('title', '')} {url}")
                    fy = f"FY{fy_match.group(0).replace('FY', '').strip()}" if fy_match else None
                    return url, fy, "web_search"
        except Exception as exc:
            print(f"[annual_report] Tavily search failed: {exc}")

    from ddgs import DDGS
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query=query, region="in-en", max_results=5, backend="auto"):
                url = r.get("href", "")
                if url.lower().endswith(".pdf"):
                    fy_match = re.search(r"(?:FY\s?)?20\d{2}", f"{r.get('title', '')} {url}")
                    fy = f"FY{fy_match.group(0).replace('FY', '').strip()}" if fy_match else None
                    return url, fy, "web_search"
    except Exception as exc:
        print(f"[annual_report] ddgs search failed: {exc}")

    return None, None, None


def download_pdf(pdf_url: str, filename_stem: str, max_mb: int = 40) -> Optional[Path]:
    """Download PDF to data/raw_reports/ if not already cached locally."""
    safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", filename_stem)
    out_path = REPORTS_DIR / f"{safe_name}.pdf"

    if out_path.exists() and out_path.stat().st_size > 10_000:
        return out_path

    try:
        with requests.get(pdf_url, headers=HEADERS, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            content_type = resp.headers.get("Content-Type", "").lower()
            if "pdf" not in content_type and not pdf_url.lower().endswith(".pdf"):
                print(f"[annual_report] Skipping non-PDF content-type: {content_type}")
                return None

            total_bytes = 0
            max_bytes = max_mb * 1024 * 1024
            with open(out_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        print(f"[annual_report] File exceeded {max_mb} MB cap, aborting.")
                        out_path.unlink(missing_ok=True)
                        return None
                    f.write(chunk)

        return out_path if out_path.stat().st_size > 10_000 else None
    except Exception as exc:
        print(f"[annual_report] Download failed: {exc}")
        out_path.unlink(missing_ok=True)
        return None


def extract_key_sections(
    pdf_path: Path,
    max_pages_per_section: int = 6,
    max_chars_per_section: int = 12_000,
) -> tuple[int, dict[str, str]]:
    """Scan the PDF for high-value sections and extract bounded text for LLM summarization."""
    extracted: dict[str, str] = {}

    with pymupdf.open(pdf_path) as doc:
        total_pages = len(doc)
        # Only scan first 260 pages to avoid dragging through long statutory annexures
        scan_limit = min(total_pages, 260)

        page_texts = [doc[i].get_text("text") for i in range(scan_limit)]

    for section_key, keywords in TARGET_SECTIONS.items():
        start_idx = None
        for idx, text in enumerate(page_texts):
            # Look primarily in the top portion of each page (headings)
            header_slice = text[:600].lower()
            if any(kw in header_slice for kw in keywords):
                start_idx = idx
                break

        if start_idx is not None:
            end_idx = min(start_idx + max_pages_per_section, scan_limit)
            combined = "\n\n".join(page_texts[start_idx:end_idx]).strip()
            if combined:
                extracted[section_key] = combined[:max_chars_per_section]

    # Fallback: if no section headings matched (e.g., heavily designed graphic PDF),
    # grab the first 10 text-rich pages so the LLM still gets an overview.
    if not extracted and total_pages > 0:
        overview_pages = [t for t in page_texts[:20] if len(t.strip()) > 200][:8]
        if overview_pages:
            extracted["opening_overview"] = "\n\n".join(overview_pages)[:max_chars_per_section]

    return total_pages, extracted


def fetch_annual_report(company_name: str, symbol: str = "") -> AnnualReportData:
    """End-to-end helper: locate, download, and extract key sections of the latest annual report."""
    pdf_url, fy, source = find_annual_report_url(company_name, symbol)
    if not pdf_url:
        return AnnualReportData(status="not_found")

    stem = f"{symbol or company_name}_{fy or 'latest'}"
    local_path = download_pdf(pdf_url, stem)
    if not local_path:
        return AnnualReportData(
            fiscal_year=fy,
            pdf_url=pdf_url,
            source=source,
            status="error",
            error="Could not download PDF (blocked, non-PDF link, or exceeded size cap).",
        )

    try:
        total_pages, sections = extract_key_sections(local_path)
        return AnnualReportData(
            fiscal_year=fy,
            pdf_url=pdf_url,
            local_path=str(local_path),
            total_pages=total_pages,
            extracted_sections=sections,
            source=source,
            status="ok" if sections else "downloaded_only",
        )
    except Exception as exc:
        return AnnualReportData(
            fiscal_year=fy,
            pdf_url=pdf_url,
            local_path=str(local_path),
            source=source,
            status="error",
            error=str(exc),
        )


if __name__ == "__main__":
    report = fetch_annual_report("Tata Consultancy Services", "TCS")
    print(f"Status: {report.status} | FY: {report.fiscal_year} | Pages: {report.total_pages}")
    print(f"URL: {report.pdf_url}")
    print(f"Extracted sections: {list(report.extracted_sections.keys())}")
    for key, text in report.extracted_sections.items():
        print(f"  - {key}: {len(text)} chars")
