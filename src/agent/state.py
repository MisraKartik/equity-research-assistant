from typing import Optional
from typing_extensions import TypedDict

from src.schemas import (
    AnnualReportData,
    CompanyResearchReport,
    MarketDataBundle,
    NewsItem,
    ShareholdingPattern,
)


class ResearchState(TypedDict, total=False):
    user_query: str
    resolved: Optional[dict]
    error: Optional[str]

    # Populated in parallel
    market_data: Optional[MarketDataBundle]
    news: list[NewsItem]
    product_snippets: list[str]
    shareholding: Optional[ShareholdingPattern]
    annual_report: Optional[AnnualReportData]

    # Final output
    report: Optional[CompanyResearchReport]
