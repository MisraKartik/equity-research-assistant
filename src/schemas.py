from typing import Optional
from pydantic import BaseModel, Field

class StockSnapshot(BaseModel):
    yf_ticker: str
    company_name: str
    currency: str = "INR"
    current_price: Optional[float] = None
    previous_close: Optional[float] = None
    market_cap: Optional[float] = None
    fifty_two_week_high: Optional[float] = None
    fifty_two_week_low: Optional[float] = None
    pe_ratio: Optional[float] = None
    forward_pe: Optional[float] = None
    industry_pe: Optional[float] = None
    pb_ratio: Optional[float] = None
    debt_to_equity: Optional[float] = None
    roe: Optional[float] = None
    eps: Optional[float] = None
    dividend_yield: Optional[float] = None
    book_value: Optional[float] = None
    face_value: Optional[float] = None
    beta: Optional[float] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    website: Optional[str] = None
    business_summary: Optional[str] = None



class AnnualFinancialRow(BaseModel):
    period: str  # e.g., "FY 2026-03-31"
    # Profit & Loss (P&L)
    total_revenue: Optional[float] = None
    cost_of_revenue: Optional[float] = None
    operating_expense: Optional[float] = None
    ebitda: Optional[float] = None
    operating_income: Optional[float] = None
    interest_expense: Optional[float] = None
    tax_provision: Optional[float] = None
    net_income: Optional[float] = None
    basic_eps: Optional[float] = None

    # Assets Breakdown
    total_assets: Optional[float] = None
    current_assets: Optional[float] = None
    cash_and_equivalents: Optional[float] = None
    accounts_receivable: Optional[float] = None
    inventory: Optional[float] = None
    non_current_assets: Optional[float] = None
    net_ppe: Optional[float] = None
    goodwill_and_intangibles: Optional[float] = None

    # Liabilities & Equity Breakdown
    total_liabilities: Optional[float] = None
    current_liabilities: Optional[float] = None
    accounts_payable: Optional[float] = None
    current_debt: Optional[float] = None
    non_current_liabilities: Optional[float] = None
    long_term_debt: Optional[float] = None
    lease_obligations: Optional[float] = None
    total_debt: Optional[float] = None
    total_equity: Optional[float] = None
    retained_earnings: Optional[float] = None



class PricePoint(BaseModel):
    date: str
    close: float
    volume: Optional[int] = None


class MarketDataBundle(BaseModel):
    snapshot: StockSnapshot
    annual_financials: list[AnnualFinancialRow] = Field(default_factory=list)
    price_history_1y: list[PricePoint] = Field(default_factory=list)

class NewsItem(BaseModel):
    title: str
    url: str
    source: Optional[str] = None
    published_date: Optional[str] = None
    snippet: str = ""


class ShareholdingPattern(BaseModel):
    as_of_quarter: Optional[str] = None       # e.g., "Sep 2026"
    promoter_pct: Optional[float] = None
    fii_pct: Optional[float] = None
    dii_pct: Optional[float] = None
    public_pct: Optional[float] = None
    other_pct: Optional[float] = None
    source_url: Optional[str] = None
    raw_snippets: list[str] = Field(default_factory=list)  # For LLM verification in Step 5


class QualitativeBundle(BaseModel):
    company_name: str
    news: list[NewsItem] = Field(default_factory=list)
    product_overview_snippets: list[str] = Field(default_factory=list)
    shareholding: ShareholdingPattern = Field(default_factory=ShareholdingPattern)

class AnnualReportData(BaseModel):
    fiscal_year: Optional[str] = None        # e.g., "FY2026"
    pdf_url: Optional[str] = None
    local_path: Optional[str] = None
    total_pages: int = 0
    extracted_sections: dict[str, str] = Field(default_factory=dict)
    source: Optional[str] = None             # "screener" | "web_search"
    status: str = "not_found"                # "ok" | "downloaded_only" | "not_found" | "error"
    error: Optional[str] = None

class ManagementPerson(BaseModel):
    name: str
    role: str  # e.g., "CEO & Managing Director", "Chairman", "CFO"
    note: Optional[str] = None  # Brief background if mentioned


class AnnualReportSummary(BaseModel):
    what_company_does: str = Field(
        default="",
        description="Clear summary of core operations, manufacturing/service capacity, segments, and key products.",
    )
    aim_and_vision: str = Field(
        default="",
        description="The company's stated mission, vision, purpose, or long-term strategic aim.",
    )
    pledges_to_improve: list[str] = Field(
        default_factory=list,
        description="Specific ESG, net-zero, sustainability, operational, quality, or governance pledges/targets.",
    )
    risks_and_shortcomings: list[str] = Field(
        default_factory=list,
        description="Key business risks, execution bottlenecks, concentration risks, or operational shortcomings.",
    )
    current_deals_and_orders: list[str] = Field(
        default_factory=list,
        description="Current order book, active contracts, recent partnerships, acquisitions, or commissioned projects.",
    )
    future_deals_and_expansions: list[str] = Field(
        default_factory=list,
        description="Upcoming projects, capex plans, backward/forward integration, pipeline deals, or MoUs.",
    )
    penalties_and_regulatory: list[str] = Field(
        default_factory=list,
        description="Any fines, penalties, SEBI/tax/environmental notices, litigations, or regulatory actions disclosed. If none are found in the excerpts, return a single item stating so.",
    )
    future_ambitions_and_guidance: list[str] = Field(
        default_factory=list,
        description="Management revenue/margin/capacity guidance, multi-year targets, and strategic ambitions.",
    )
    headquarters_and_locations: list[str] = Field(
        default_factory=list,
        description="Registered office, corporate HQ, and key plants/offices/operating regions mentioned.",
    )
    key_management: list[ManagementPerson] = Field(
        default_factory=list,
        description="Key leadership: Chairman, CEO/MD, CFO, COO, Executive Directors, Company Secretary.",
    )
    other_notable_points: list[str] = Field(
        default_factory=list,
        description="Other important items: IPO/listing milestones, dividends, credit ratings, awards, CSR, or governance notes.",
    )


class ResearchSynthesis(BaseModel):
    executive_summary: str = Field(
        description="3-4 sentence high-level overview of the company's current position and thesis."
    )
    company_and_products: str = Field(
        description="Concise summary of business model, key products/services, and revenue drivers."
    )
    financial_health_commentary: str = Field(
        description="Analysis of revenue, profit margins, debt, and balance sheet trends across reported years."
    )
    annual_report_highlights: list[str] = Field(
        default_factory=list,
        description="4-6 bullet points summarizing Chairman/CEO message, MD&A, growth plans, and risks.",
    )
    news_summary_and_sentiment: str = Field(
        description="Summary of the latest 30-day news developments and overall sentiment (Positive/Neutral/Negative)."
    )
    key_strengths: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    shareholding_insight: str = Field(
        description="Brief note on promoter, FII, DII, and public ownership structure."
    )

    pnl_explained: str = Field(
        default="",
        description="Plain-English walkthrough of the P&L: how Revenue turns into EBITDA, Operating Profit, and Net Profit, and what drove any big YoY jump/drop.",
    )
    balance_sheet_explained: str = Field(
        default="",
        description="Plain-English breakdown of what major Assets the company owns (cash, factories/PP&E, receivables, inventory, intangibles) vs. its Liabilities and Equity.",
    )
    debt_and_creditors_explained: str = Field(
        default="",
        description="Explains the company's loans/debt, lease obligations, and supplier payables, and WHO it owes money to (banks, bondholders, NCDs, lease lessors, suppliers, etc.) using Annual Report excerpts if available; explicitly state if lender names are not disclosed in the provided excerpts.",
    )
    annual_report_summary: Optional[AnnualReportSummary] = Field(
        default=None,
        description="Detailed structured summary extracted from the company's latest annual report.",
    )




class CompanyResearchReport(BaseModel):
    generated_at: str
    resolved_ticker: dict
    market_data: MarketDataBundle
    qualitative: QualitativeBundle
    annual_report: AnnualReportData
    synthesis: ResearchSynthesis


