import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI

from src.agent.prompts import SYNTHESIS_SYSTEM_PROMPT
from src.agent.state import ResearchState
from src.schemas import (
    CompanyResearchReport,
    QualitativeBundle,
    ResearchSynthesis,
)
from src.tools.annual_report import fetch_annual_report
from src.tools.market_data import fetch_market_data
from src.tools.news_search import fetch_latest_news, fetch_products_and_business
from src.tools.shareholding import fetch_shareholding
from src.utils.ticker_resolver import TickerResolver

load_dotenv()

_resolver = TickerResolver()


def resolve_ticker_node(state: ResearchState) -> dict:
    resolved = _resolver.resolve(state["user_query"])
    if not resolved:
        return {"resolved": None, "error": f"Could not resolve ticker for '{state['user_query']}'."}
    return {"resolved": resolved, "error": None}


def fetch_market_node(state: ResearchState) -> dict:
    r = state["resolved"]
    bundle = fetch_market_data(r["yf_ticker"], r["company_name"])
    return {"market_data": bundle}


def fetch_news_and_products_node(state: ResearchState) -> dict:
    r = state["resolved"]
    symbol = r.get("nse_symbol") or r.get("bse_id") or ""
    news = fetch_latest_news(r["company_name"], symbol, max_results=8)
    products = fetch_products_and_business(r["company_name"], max_results=5)
    return {"news": news, "product_snippets": products}


def fetch_shareholding_node(state: ResearchState) -> dict:
    r = state["resolved"]
    symbol = r.get("nse_symbol") or r.get("bse_code") or ""
    sh = fetch_shareholding(r["company_name"], symbol)
    return {"shareholding": sh}


def fetch_annual_report_node(state: ResearchState) -> dict:
    r = state["resolved"]
    symbol = r.get("nse_symbol") or r.get("bse_code") or ""
    ar = fetch_annual_report(r["company_name"], symbol)
    return {"annual_report": ar}


def synthesize_report_node(state: ResearchState) -> dict:
    r = state["resolved"]
    market = state["market_data"]
    news = state.get("news", [])
    products = state.get("product_snippets", [])
    sh = state.get("shareholding")
    ar = state.get("annual_report")

    qualitative = QualitativeBundle(
        company_name=r["company_name"],
        news=news,
        product_overview_snippets=products,
        shareholding=sh,
    )

    # Compact prompt context (exclude 250 daily price points to save tokens)
    financials_text = "\n".join(str(row.model_dump()) for row in market.annual_financials)
    news_text = "\n".join(
        f"- [{n.published_date or 'N/A'}] {n.title} ({n.source}): {n.snippet[:250]}"
        for n in news
    )
    products_text = "\n".join(f"- {p[:400]}" for p in products)
    ar_sections_text = (
        "\n\n".join(f"### {k.upper()}\n{v[:4000]}" for k, v in ar.extracted_sections.items())
        if ar and ar.extracted_sections
        else f"Annual report status: {ar.status if ar else 'not_available'}"
    )

    user_prompt = f"""Company: {r['company_name']} ({r['yf_ticker']} | Exchanges: {r['exchanges']})

## Stock Snapshot
{market.snapshot.model_dump_json(indent=2)}

## Annual Financial Statements (raw INR)
{financials_text or 'Unavailable'}

## Shareholding Pattern
{sh.model_dump_json(indent=2) if sh else 'Unavailable'}

## Products & Business Snippets
{products_text or 'None'}

## Latest News (Last 30 Days)
{news_text or 'None'}

## Annual Report Excerpts ({ar.fiscal_year if ar else 'N/A'})
{ar_sections_text}
"""



    def _run_structured(llm, prompt_text: str) -> ResearchSynthesis:
        return llm.with_structured_output(ResearchSynthesis).invoke([
            SystemMessage(content=SYNTHESIS_SYSTEM_PROMPT),
            HumanMessage(content=prompt_text),
        ])

    synthesis = None
    last_err = None

    # Build ordered list: (provider_label, factory_fn, prompt_to_use)
    providers = []

    # 1. Google Gemini (full prompt)
    if os.getenv("GOOGLE_API_KEY"):
        gemini_models = list(dict.fromkeys([
            os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
            "gemini-3.8-flash",
            "gemini-3.6-flash",
            "gemini-3.5-flash-lite",
        ]))
        for m in gemini_models:
            providers.append((
                f"Gemini/{m}",
                lambda model=m: ChatGoogleGenerativeAI(model=model, timeout=45, max_retries=0),
                user_prompt,
            ))

    # 2. Groq (compact prompt to fit 8K TPM cap)
    if os.getenv("GROQ_API_KEY"):
        compact_prompt = user_prompt[:14000]
        for m in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
            providers.append((
                f"Groq/{m}",
                lambda model=m: ChatGroq(model=model, temperature=0.2, timeout=45, max_retries=0),
                compact_prompt,
            ))

    # 3. OpenRouter free tier (full prompt, 262K-1M context)
    if os.getenv("OPENROUTER_API_KEY"):
        for m in ("nvidia/nemotron-3-ultra-550b-a55b:free", "qwen/qwen3.8-27b:free", "openrouter/free"):
            providers.append((
                f"OpenRouter/{m}",
                lambda model=m: ChatOpenAI(
                    model=model,
                    base_url="https://openrouter.ai/api/v1",
                    api_key=os.getenv("OPENROUTER_API_KEY"),
                    temperature=0.2,
                    timeout=60,
                    max_retries=0,
                ),
                user_prompt,
            ))

    # 4. Mistral Experiment tier
    if os.getenv("MISTRAL_API_KEY"):
        for m in ("mistral-large-latest", "mistral-small-latest"):
            providers.append((
                f"Mistral/{m}",
                lambda model=m: ChatOpenAI(
                    model=model,
                    base_url="https://api.mistral.ai/v1",
                    api_key=os.getenv("MISTRAL_API_KEY"),
                    temperature=0.2,
                    timeout=60,
                    max_retries=0,
                ),
                user_prompt,
            ))

    # 5. Cerebras Free Trial
    if os.getenv("CEREBRAS_API_KEY"):
        providers.append((
            "Cerebras/gpt-oss-120b",
            lambda: ChatOpenAI(
                model="gpt-oss-120b",
                base_url="https://api.cerebras.ai/v1",
                api_key=os.getenv("CEREBRAS_API_KEY"),
                temperature=0.2,
                timeout=45,
                max_retries=0,
            ),
            user_prompt,
        ))

    for label, make_llm, prompt_text in providers:
        try:
            print(f"[synthesize] Trying {label}...")
            synthesis = _run_structured(make_llm(), prompt_text)
            print(f"[synthesize] Succeeded with {label}")
            break
        except Exception as exc:
            print(f"[synthesize] {label} failed: {exc}")
            last_err = exc

    if synthesis is None:
        raise RuntimeError(f"All LLM providers failed. Last error: {last_err}")


    report = CompanyResearchReport(
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        resolved_ticker=r,
        market_data=market,
        qualitative=qualitative,
        annual_report=ar,
        synthesis=synthesis,
    )
    return {"report": report}
