import re
from typing import Optional
import requests
from bs4 import BeautifulSoup

from src.schemas import ShareholdingPattern
from src.tools.news_search import _tavily_client

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def _to_float(val: str) -> Optional[float]:
    cleaned = val.replace("%", "").replace(",", "").strip()
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def _fetch_from_screener(symbol: str) -> Optional[ShareholdingPattern]:
    """Fetch exact quarterly shareholding table directly from Screener.in."""
    sym = symbol.upper().replace(".NS", "").replace(".BO", "").strip()
    if not sym:
        return None

    for url in (
        f"https://www.screener.in/company/{sym}/consolidated/",
        f"https://www.screener.in/company/{sym}/",
    ):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            if resp.status_code != 200:
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            section = soup.find("section", id="shareholding")
            if not section:
                continue

            table = section.find("table", class_="data-table")
            if not table:
                continue

            # Headers: e.g. ["", "Dec 2023", ..., "Sep 2026"]
            headers = [th.get_text(strip=True) for th in table.find("thead").find_all("th")]
            if len(headers) < 2:
                continue
            latest_quarter = headers[-1]

            data: dict[str, Optional[float]] = {
                "promoter_pct": None,
                "fii_pct": None,
                "dii_pct": None,
                "public_pct": None,
                "other_pct": None,
            }

            for tr in table.find("tbody").find_all("tr"):
                cols = [td.get_text(strip=True) for td in tr.find_all("td")]
                if len(cols) < 2:
                    continue
                label = cols[0].lower().replace("+", "").strip()
                val = _to_float(cols[-1])  # Latest quarter column

                if "promoter" in label:
                    data["promoter_pct"] = val
                elif "fii" in label:
                    data["fii_pct"] = val
                elif "dii" in label:
                    data["dii_pct"] = val
                elif "public" in label:
                    data["public_pct"] = val
                elif "government" in label or "other" in label:
                    data["other_pct"] = (data["other_pct"] or 0.0) + (val or 0.0)

            # Only return if we actually got real numbers
            if any(v is not None for v in data.values()):
                return ShareholdingPattern(
                    as_of_quarter=latest_quarter,
                    promoter_pct=data["promoter_pct"],
                    fii_pct=data["fii_pct"],
                    dii_pct=data["dii_pct"],
                    public_pct=data["public_pct"],
                    other_pct=round(data["other_pct"], 2) if data["other_pct"] else None,
                    source_url=url,
                    raw_snippets=[f"Parsed directly from {url} for {latest_quarter}"],
                )
        except Exception as exc:
            print(f"[shareholding] Screener fetch failed for {url}: {exc}")

    return None


def _extract_pct(text: str, labels: list[str]) -> Optional[float]:
    for label in labels:
        pattern = rf"(?:{label})[^0-9%]{{0,25}}(\d{{1,3}}(?:\.\d{{1,2}})?)\s*%"
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            val = float(match.group(1))
            if 0 <= val <= 100:
                return round(val, 2)
    return None


def fetch_shareholding(company_name: str, nse_symbol: str = "") -> ShareholdingPattern:
    """Fetch shareholding from Screener.in first, falling back to web search."""
    # 1. Primary: Screener.in HTML table (accurate & structured)
    if nse_symbol:
        screener_data = _fetch_from_screener(nse_symbol)
        if screener_data:
            return screener_data

    # 2. Fallback: Web search (Tavily or ddgs)
    query = f"{company_name} {nse_symbol} \"promoter\" \"%\" \"FII\" \"DII\" shareholding".strip()
    raw_items: list[dict] = []

    client = _tavily_client()
    if client:
        try:
            resp = client.search(
                query=query,
                search_depth="advanced",  # Pulls actual page text, not just meta descriptions
                max_results=5,
            )
            raw_items = resp.get("results", [])
        except Exception as exc:
            print(f"[shareholding] Tavily failed ({exc}), falling back to ddgs...")

    if not raw_items:
        from ddgs import DDGS
        try:
            with DDGS() as ddgs:
                for r in ddgs.text(query=query, region="in-en", max_results=5, backend="auto"):
                    raw_items.append({
                        "title": r.get("title", ""),
                        "url": r.get("href", ""),
                        "content": r.get("body", ""),
                    })
        except Exception as exc:
            print(f"[shareholding] ddgs failed: {exc}")

    snippets = [
        f"{item.get('title', '')} | {item.get('content', '').strip()}"
        for item in raw_items
        if item.get("content")
    ]
    combined = "\n".join(snippets)

    quarter_match = re.search(
        r"\b(?:Mar|Jun|Sep|Dec)\s+20\d{2}\b|\bQ[1-4]\s+FY\s?\d{2,4}\b",
        combined,
        flags=re.IGNORECASE,
    )

    return ShareholdingPattern(
        as_of_quarter=quarter_match.group(0) if quarter_match else None,
        promoter_pct=_extract_pct(combined, ["Promoters?", "Promoter holding"]),
        fii_pct=_extract_pct(combined, ["FIIs?", "FPIs?", "Foreign Institutional"]),
        dii_pct=_extract_pct(combined, ["DIIs?", "Domestic Institutional"]),
        public_pct=_extract_pct(combined, ["Public", "Retail"]),
        source_url=raw_items[0].get("url") if raw_items else None,
        raw_snippets=snippets,
    )


if __name__ == "__main__":
    sh = fetch_shareholding("Tata Consultancy Services", "TCS")
    print(sh.model_dump_json(indent=2))
