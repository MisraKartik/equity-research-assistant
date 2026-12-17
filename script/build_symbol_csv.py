import io
from pathlib import Path
import pandas as pd
import requests

DATA_DIR = Path("data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_CSV = DATA_DIR / "nse_bse_symbols.csv"
BSE_LOCAL_CSV = DATA_DIR / "Equity.csv"  # Download from bseindia.com/corporates/List_Scrips.html

NSE_EQUITY_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
BSE_API_URL = (
    "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w"
    "?Group=&Scripcode=&industry=&segment=Equity&status=Active"
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/csv, */*",
    "Referer": "https://www.bseindia.com/",
}


def fetch_nse_df() -> pd.DataFrame:
    """Download NSE official EQUITY_L.csv."""
    print("Fetching NSE equity list...")
    session = requests.Session()
    session.headers.update(HEADERS)
    resp = session.get(NSE_EQUITY_URL, timeout=30)
    resp.raise_for_status()

    df = pd.read_csv(io.BytesIO(resp.content))
    df.columns = df.columns.str.strip()

    # Keep only standard columns and normalize values
    nse = pd.DataFrame({
        "isin": df["ISIN NUMBER"].astype(str).str.strip().str.upper(),
        "company_name_nse": df["NAME OF COMPANY"].astype(str).str.strip(),
        "nse_symbol": df["SYMBOL"].astype(str).str.strip().str.upper(),
        "series": df["SERIES"].astype(str).str.strip().str.upper(),
    })

    # Prefer EQ series if a stock appears under multiple series
    nse["is_eq"] = (nse["series"] == "EQ").astype(int)
    nse = (
        nse.sort_values(by=["isin", "is_eq"], ascending=[True, False])
        .drop_duplicates(subset=["isin"], keep="first")
        .drop(columns=["is_eq", "series"])
    )
    print(f"Loaded {len(nse)} unique NSE equities.")
    return nse


def fetch_bse_df() -> pd.DataFrame:
    """Fetch BSE active equities via API, falling back to local data/Equity.csv."""
    print("Fetching BSE equity list...")
    try:
        resp = requests.get(BSE_API_URL, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        raw = resp.json()
        df = pd.DataFrame(raw)
        bse = pd.DataFrame({
            "isin": df["ISIN_NUMBER"].astype(str).str.strip().str.upper(),
            "company_name_bse": df["Scrip_Name"].astype(str).str.strip(),
            "bse_code": df["SCRIP_CD"].astype(str).str.strip(),
            "bse_id": df["scrip_id"].astype(str).str.strip().str.upper(),
        })
        print(f"Loaded {len(bse)} BSE equities from API.")
    except Exception as exc:
        print(f"BSE API fetch failed ({exc}). Falling back to {BSE_LOCAL_CSV}...")
        if not BSE_LOCAL_CSV.exists():
            print(
                "\n[ACTION NEEDED] Download the BSE Equity CSV manually from:\n"
                "  https://www.bseindia.com/corporates/List_Scrips.html\n"
                "  (Segment: Equity | Status: Active -> Click Download)\n"
                f"and save it to: {BSE_LOCAL_CSV.resolve()}\n"
            )
            return pd.DataFrame(
                columns=["isin", "company_name_bse", "bse_code", "bse_id"]
            )

        df = pd.read_csv(BSE_LOCAL_CSV)
        df.columns = df.columns.str.strip()
        bse = pd.DataFrame({
            "isin": df["ISIN No"].astype(str).str.strip().str.upper(),
            "company_name_bse": df["Security Name"].astype(str).str.strip(),
            "bse_code": df["Security Code"].astype(str).str.strip(),
            "bse_id": df["Security Id"].astype(str).str.strip().str.upper(),
        })
        print(f"Loaded {len(bse)} BSE equities from local CSV.")

    # Filter out invalid/blank ISINs and deduplicate
    bse = bse[bse["isin"].str.startswith("IN", na=False)]
    bse = bse.drop_duplicates(subset=["isin"], keep="first")
    print(f"Retained {len(bse)} unique BSE equities.")
    return bse


def build_master_csv() -> None:
    nse = fetch_nse_df()
    bse = fetch_bse_df()

    # Outer merge on ISIN so we get BOTH NSE-only, BSE-only, and dual-listed companies
    merged = pd.merge(nse, bse, on="isin", how="outer")

    # Unified company name (prefer NSE's official name, fall back to BSE's)
    merged["company_name"] = merged["company_name_nse"].fillna(merged["company_name_bse"])

    # Clean up exchange flags and default Yahoo Finance ticker
    merged["exchanges"] = merged.apply(
        lambda r: (
            "NSE,BSE"
            if pd.notna(r["nse_symbol"]) and pd.notna(r["bse_code"])
            else ("NSE" if pd.notna(r["nse_symbol"]) else "BSE")
        ),
        axis=1,
    )
    merged["yf_ticker"] = merged.apply(
        lambda r: (
            f"{r['nse_symbol']}.NS"
            if pd.notna(r["nse_symbol"])
            else f"{r['bse_id']}.BO"
        ),
        axis=1,
    )

    final_cols = [
        "isin",
        "company_name",
        "nse_symbol",
        "bse_code",
        "bse_id",
        "exchanges",
        "yf_ticker",
    ]
    merged = (
        merged[final_cols]
        .drop_duplicates(subset=["isin"])
        .sort_values(by="company_name")
        .reset_index(drop=True)
    )

    merged.to_csv(OUTPUT_CSV, index=False)
    print(f"\nSaved {len(merged)} unique companies to {OUTPUT_CSV}")
    print(merged["exchanges"].value_counts().to_string())


if __name__ == "__main__":
    build_master_csv()
