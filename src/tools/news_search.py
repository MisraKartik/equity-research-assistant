import os
from urllib.parse import urlparse
from dotenv import load_dotenv

from src.schemas import NewsItem

load_dotenv()


def _extract_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return ""


def _tavily_client():
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key:
        return None
    from tavily import TavilyClient
    return TavilyClient(api_key=api_key)


def fetch_latest_news(company_name: str, symbol: str = "", max_results: int = 8) -> list[NewsItem]:
    """Fetch recent news articles (last ~30 days) for an NSE/BSE company."""
    query = f"{company_name} {symbol} NSE stock news results".strip()
    client = _tavily_client()

    if client:
        try:
            resp = client.search(
                query=query,
                topic="news",
                time_range="month",
                max_results=max_results,
            )
            return [
                NewsItem(
                    title=item.get("title", "").strip(),
                    url=item.get("url", ""),
                    source=_extract_domain(item.get("url", "")),
                    published_date=item.get("published_date"),
                    snippet=item.get("content", "").strip(),
                )
                for item in resp.get("results", [])
                if item.get("url")
            ]
        except Exception as exc:
            print(f"[news_search] Tavily failed ({exc}), falling back to ddgs...")

    # Free fallback via ddgs
    from ddgs import DDGS
    results: list[NewsItem] = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.news(query=query, region="in-en", timelimit="m", max_results=max_results):
                url = r.get("url", "")
                results.append(
                    NewsItem(
                        title=r.get("title", "").strip(),
                        url=url,
                        source=r.get("source") or _extract_domain(url),
                        published_date=r.get("date"),
                        snippet=r.get("body", "").strip(),
                    )
                )
    except Exception as exc:
        print(f"[news_search] ddgs news fetch failed: {exc}")
    return results


def fetch_products_and_business(company_name: str, max_results: int = 5) -> list[str]:
    """Gather web snippets describing the company's core products, services, and segments."""
    query = f"{company_name} products services business segments revenue mix"
    client = _tavily_client()

    if client:
        try:
            resp = client.search(query=query, search_depth="basic", max_results=max_results)
            return [
                f"{r.get('title', '')}: {r.get('content', '').strip()}"
                for r in resp.get("results", [])
                if r.get("content")
            ]
        except Exception as exc:
            print(f"[news_search] Tavily product search failed ({exc}), falling back to ddgs...")

    from ddgs import DDGS
    snippets: list[str] = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query=query, region="in-en", max_results=max_results, backend="auto"):
                body = r.get("body", "").strip()
                if body:
                    snippets.append(f"{r.get('title', '')}: {body}")
    except Exception as exc:
        print(f"[news_search] ddgs product search failed: {exc}")
    return snippets


if __name__ == "__main__":
    news = fetch_latest_news("Tata Consultancy Services", "TCS", max_results=5)
    print(f"=== NEWS ({len(news)}) ===")
    for n in news:
        print(f"- [{n.source}] {n.title} ({n.published_date})")

    products = fetch_products_and_business("Tata Consultancy Services", max_results=3)
    print(f"\n=== PRODUCT SNIPPETS ({len(products)}) ===")
    for p in products:
        print("-", p[:160], "...")
