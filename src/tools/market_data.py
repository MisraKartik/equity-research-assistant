import logging
import math
import re
import time
from typing import Optional

import pandas as pd
import requests
import streamlit as st
import yfinance as yf
from bs4 import BeautifulSoup
from curl_cffi import requests as cf_requests

from src.schemas import AnnualFinancialRow, MarketDataBundle, PricePoint, StockSnapshot

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

_SCREENER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def _safe_float(val) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 2)
    except (TypeError, ValueError):
        return None


def _pick_value(df: pd.DataFrame, col, candidates: list[str]) -> Optional[float]:
    """Return the first matching row value from a yfinance financial statement."""
    if df is None or df.empty or col not in df.columns:
        return None
    for name in candidates:
        if name in df.index:
            val = _safe_float(df.loc[name, col])
            if val is not None:
                return val
    return None


def _fetch_with_retry(fn, retries: int = 2, delay: float = 1.0):
    last_err = None
    for attempt in range(retries):
        try:
            return fn()
        except Exception as exc:
            last_err = exc
            if attempt < retries - 1:
                time.sleep(delay * (2 ** attempt))
    raise RuntimeError(f"yfinance request failed after {retries} attempts: {last_err}")


def _fetch_chart_fallback(yf_ticker: str) -> tuple[dict, list[PricePoint]]:
    """Fetch price, 52W range, and 1Y history without needing a Yahoo crumb."""
    meta_out: dict = {}
    history: list[PricePoint] = []
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{yf_ticker}?range=1y&interval=1d"
    try:
        resp = cf_requests.get(url, impersonate="chrome", timeout=12)
        if resp.status_code != 200:
            return meta_out, history
        data = resp.json()
        result = (data.get("chart", {}).get("result") or [None])[0]
        if not result:
            return meta_out, history

        meta = result.get("meta", {})
        timestamps = result.get("timestamp") or []
        quote = (result.get("indicators", {}).get("quote") or [{}])[0]
        closes = quote.get("close") or []
        volumes = quote.get("volume") or []

        for ts, c, v in zip(timestamps, closes, volumes):
            c_val = _safe_float(c)
            if c_val is None:
                continue
            dt_str = pd.to_datetime(ts, unit="s").strftime("%Y-%m-%d")
            history.append(
                PricePoint(date=dt_str, close=c_val, volume=int(v) if v is not None else None)
            )

        prev_close = (
            history[-2].close
            if len(history) >= 2
            else _safe_float(meta.get("previousClose"))
        )
        meta_out = {
            "current_price": _safe_float(meta.get("regularMarketPrice")),
            "previous_close": prev_close,
            "fifty_two_week_high": _safe_float(meta.get("fiftyTwoWeekHigh")),
            "fifty_two_week_low": _safe_float(meta.get("fiftyTwoWeekLow")),
            "currency": meta.get("currency", "INR"),
        }
    except Exception:
        pass
    return meta_out, history


def _fetch_screener_ratios(yf_ticker: str) -> dict[str, Optional[float]]:
    """Grab key fundamentals from Screener.in if available."""
    sym = yf_ticker.upper().replace(".NS", "").replace(".BO", "").strip()
    out: dict[str, Optional[float]] = {
        "market_cap": None,
        "pe_ratio": None,
        "dividend_yield": None,
        "face_value": None,
        "book_value": None,
        "roe": None,
        "industry_pe": None,
    }
    if not sym:
        return out

    for url in (
        f"https://www.screener.in/company/{sym}/consolidated/",
        f"https://www.screener.in/company/{sym}/",
    ):
        try:
            resp = requests.get(url, headers=_SCREENER_HEADERS, timeout=12)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            ratios = soup.find("ul", id="top-ratios")
            if not ratios:
                continue

            for li in ratios.find_all("li"):
                name_el = li.find("span", class_="name")
                val_el = li.find("span", class_="number")
                if not name_el or not val_el:
                    continue
                label = name_el.get_text(" ", strip=True).lower()
                raw_num = val_el.get_text(strip=True).replace(",", "")
                m = re.search(r"-?\d+(?:\.\d+)?", raw_num)
                if not m:
                    continue
                num = round(float(m.group(0)), 2)

                if "market cap" in label:
                    out["market_cap"] = round(num * 1e7, 2)  # Screener shows ₹ Cr
                elif "stock p/e" in label or label == "p/e":
                    out["pe_ratio"] = num
                elif "dividend yield" in label:
                    out["dividend_yield"] = num
                elif "face value" in label:
                    out["face_value"] = num
                elif "book value" in label:
                    out["book_value"] = num
                elif label == "roe":
                    out["roe"] = num
                elif "industry pe" in label or "industry p/e" in label:
                    out["industry_pe"] = num

            if any(v is not None for v in out.values()):
                return out
        except Exception:
            continue

    return out


@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch_market_data(yf_ticker: str, company_name: Optional[str] = None) -> MarketDataBundle:
    return fetch_market_data(yf_ticker, company_name)


def fetch_market_data(yf_ticker: str, company_name: Optional[str] = None) -> MarketDataBundle:
    """Fetch snapshot, annual P&L/Balance Sheet, and 1Y price history for an NSE/BSE ticker."""
    ticker = yf.Ticker(yf_ticker)

    # 1. Info / Snapshot (safe against 401/429 rate limits)
    info: dict = {}
    try:
        info = _fetch_with_retry(lambda: ticker.info or {}, retries=1, delay=0.5)
    except Exception:
        info = {}

    div_yield_raw = info.get("dividendYield")
    div_yield = None
    if div_yield_raw is not None:
        val = _safe_float(div_yield_raw)
        if val is not None:
            div_yield = round(val * 100, 2) if val < 0.25 else round(val, 2)

    screener_extra = _fetch_screener_ratios(yf_ticker)

    current_price = _safe_float(info.get("currentPrice") or info.get("regularMarketPrice"))
    previous_close = _safe_float(info.get("previousClose"))
    high_52w = _safe_float(info.get("fiftyTwoWeekHigh"))
    low_52w = _safe_float(info.get("fiftyTwoWeekLow"))

    # Crumb-free fallback for live/delayed price, 52W range & 1Y history
    chart_meta, chart_history = ({}, [])
    if current_price is None:
        chart_meta, chart_history = _fetch_chart_fallback(yf_ticker)
        current_price = chart_meta.get("current_price")
        previous_close = previous_close or chart_meta.get("previous_close")
        high_52w = high_52w or chart_meta.get("fifty_two_week_high")
        low_52w = low_52w or chart_meta.get("fifty_two_week_low")

    # Screener.in fallbacks when Yahoo is blocked
    market_cap = _safe_float(info.get("marketCap")) or screener_extra["market_cap"]
    pe_ratio = _safe_float(info.get("trailingPE")) or screener_extra["pe_ratio"]
    div_yield = div_yield if div_yield is not None else screener_extra["dividend_yield"]
    book_value = _safe_float(info.get("bookValue")) or screener_extra["book_value"]

    # Derive P/B and EPS when Yahoo is blocked
    pb_ratio = _safe_float(info.get("priceToBook"))
    if pb_ratio is None and current_price is not None and book_value not in (None, 0):
        pb_ratio = round(current_price / book_value, 2)

    eps = _safe_float(info.get("trailingEps"))
    if eps is None and current_price is not None and pe_ratio not in (None, 0):
        eps = round(current_price / pe_ratio, 2)

    # yfinance reports debtToEquity as a percentage (e.g., 10.52 means 0.11x)
    dte_raw = _safe_float(info.get("debtToEquity"))
    debt_to_equity = round(dte_raw / 100, 2) if dte_raw is not None else None

    # yfinance reports returnOnEquity as a decimal (e.g., 0.458 means 45.80%)
    roe_raw = _safe_float(info.get("returnOnEquity"))
    roe = round(roe_raw * 100, 2) if roe_raw is not None else screener_extra["roe"]

    snapshot = StockSnapshot(
        yf_ticker=yf_ticker,
        company_name=company_name or info.get("longName") or info.get("shortName") or yf_ticker,
        currency=info.get("currency") or chart_meta.get("currency", "INR"),
        current_price=current_price,
        previous_close=previous_close,
        market_cap=market_cap,
        fifty_two_week_high=high_52w,
        fifty_two_week_low=low_52w,
        pe_ratio=pe_ratio,
        forward_pe=_safe_float(info.get("forwardPE")),
        pb_ratio=pb_ratio,
        dividend_yield=div_yield,
        beta=_safe_float(info.get("beta")),
        sector=info.get("sector"),
        industry=info.get("industry"),
        website=info.get("website"),
        business_summary=info.get("longBusinessSummary"),
        industry_pe=screener_extra["industry_pe"],
        debt_to_equity=debt_to_equity,
        roe=roe,
        eps=eps,
        book_value=book_value,
        face_value=screener_extra["face_value"],
    )

    # 2. Annual Income Statement (P&L) & Balance Sheet (safe against 401/429)
    income_df = None
    balance_df = None
    try:
        income_df = _fetch_with_retry(lambda: ticker.income_stmt, retries=1, delay=0.5)
    except Exception:
        income_df = None

    try:
        balance_df = _fetch_with_retry(lambda: ticker.balance_sheet, retries=1, delay=0.5)
    except Exception:
        balance_df = None

    all_cols = set()
    if income_df is not None and not income_df.empty:
        all_cols.update(income_df.columns)
    if balance_df is not None and not balance_df.empty:
        all_cols.update(balance_df.columns)

    sorted_cols = sorted(all_cols, reverse=True)
    financials: list[AnnualFinancialRow] = []

    for col in sorted_cols:
        period_str = col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)
        row = AnnualFinancialRow(
            period=f"FY {period_str}",
            # P&L
            total_revenue=_pick_value(income_df, col, ["Total Revenue", "Operating Revenue"]),
            cost_of_revenue=_pick_value(income_df, col, ["Cost Of Revenue"]),
            operating_expense=_pick_value(income_df, col, ["Operating Expense", "Total Operating Expenses"]),
            ebitda=_pick_value(income_df, col, ["EBITDA", "Normalized EBITDA"]),
            operating_income=_pick_value(income_df, col, ["Operating Income", "EBIT"]),
            interest_expense=_pick_value(income_df, col, ["Interest Expense", "Interest Expense Non Operating"]),
            tax_provision=_pick_value(income_df, col, ["Tax Provision", "Income Tax Expense"]),
            net_income=_pick_value(income_df, col, ["Net Income", "Net Income Common Stockholders"]),
            basic_eps=_pick_value(income_df, col, ["Basic EPS", "Diluted EPS"]),
            # Assets
            total_assets=_pick_value(balance_df, col, ["Total Assets"]),
            current_assets=_pick_value(balance_df, col, ["Current Assets", "Total Current Assets"]),
            cash_and_equivalents=_pick_value(
                balance_df, col,
                ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"],
            ),
            accounts_receivable=_pick_value(balance_df, col, ["Accounts Receivable", "Receivables", "Net Receivables"]),
            inventory=_pick_value(balance_df, col, ["Inventory"]),
            non_current_assets=_pick_value(balance_df, col, ["Total Non Current Assets"]),
            net_ppe=_pick_value(balance_df, col, ["Net PPE", "Gross PPE"]),
            goodwill_and_intangibles=_pick_value(
                balance_df, col, ["Goodwill And Other Intangible Assets", "Intangible Assets", "Goodwill"]
            ),
            # Liabilities & Equity
            total_liabilities=_pick_value(
                balance_df, col, ["Total Liabilities Net Minority Interest", "Total Liabilities"]
            ),
            current_liabilities=_pick_value(balance_df, col, ["Current Liabilities", "Total Current Liabilities"]),
            accounts_payable=_pick_value(balance_df, col, ["Accounts Payable", "Payables"]),
            current_debt=_pick_value(balance_df, col, ["Current Debt", "Current Debt And Capital Lease Obligation"]),
            non_current_liabilities=_pick_value(
                balance_df, col, ["Total Non Current Liabilities Net Minority Interest", "Total Non Current Liabilities"]
            ),
            long_term_debt=_pick_value(balance_df, col, ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"]),
            lease_obligations=_pick_value(
                balance_df, col, ["Capital Lease Obligations", "Long Term Capital Lease Obligation"]
            ),
            total_debt=_pick_value(balance_df, col, ["Total Debt"]),
            total_equity=_pick_value(
                balance_df, col, ["Stockholders Equity", "Total Equity Gross Minority Interest"]
            ),
            retained_earnings=_pick_value(balance_df, col, ["Retained Earnings"]),
        )
        financials.append(row)

    # 3. 1-Year Daily Price History (reuse crumb-free chart fallback first)
    price_history = chart_history
    if not price_history:
        try:
            hist = _fetch_with_retry(lambda: ticker.history(period="1y"), retries=1, delay=0.5)
            if hist is not None and not hist.empty:
                hist = hist.copy()
                hist.index = hist.index.tz_localize(None)
                for dt, r in hist.iterrows():
                    close_val = _safe_float(r.get("Close"))
                    if close_val is None:
                        continue
                    price_history.append(
                        PricePoint(
                            date=dt.strftime("%Y-%m-%d"),
                            close=close_val,
                            volume=int(r["Volume"]) if pd.notna(r.get("Volume")) else None,
                        )
                    )
        except Exception:
            pass

    return MarketDataBundle(
        snapshot=snapshot.model_dump(),
        annual_financials=[row.model_dump() for row in financials],
        price_history_1y=[pt.model_dump() for pt in price_history],
    )


if __name__ == "__main__":
    from src.utils.ticker_resolver import TickerResolver

    resolver = TickerResolver()
    resolved = resolver.resolve("TCS")
    if not resolved:
        raise SystemExit("Ticker not found.")

    bundle = fetch_market_data(resolved["yf_ticker"], resolved["company_name"])
    print("=== SNAPSHOT ===")
    print(bundle.snapshot.model_dump_json(indent=2))
    print("\n=== ANNUAL FINANCIALS ===")
    for yr in bundle.annual_financials:
        print(yr.model_dump())
    print(f"\n=== 1Y PRICE POINTS: {len(bundle.price_history_1y)} ===")
