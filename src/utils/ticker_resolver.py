from pathlib import Path
from typing import Optional
import pandas as pd
from rapidfuzz import fuzz, process


class TickerResolver:
    def __init__(self, csv_path: str | Path = "data/nse_bse_symbols.csv"):
        self.csv_path = Path(csv_path)
        if not self.csv_path.exists():
            raise FileNotFoundError(
                f"{self.csv_path} not found. Run scripts/build_symbol_csv.py first."
            )

        self.df = pd.read_csv(self.csv_path, dtype=str).fillna("")
        self.df["name_upper"] = self.df["company_name"].str.upper()

        # Precompute lookup list for fast fuzzy matching
        self._names = self.df["name_upper"].tolist()

    def resolve(self, query: str, min_score: int = 75) -> Optional[dict]:
        """Resolve a company name, NSE symbol, BSE code, or ISIN."""
        q = query.strip().upper()
        if not q:
            return None

        # Strip .NS / .BO if user passed a Yahoo ticker directly
        q_clean = q.removesuffix(".NS").removesuffix(".BO")

        # 1. Exact match on ISIN, NSE symbol, BSE code, or BSE ID
        for col in ("isin", "nse_symbol", "bse_code", "bse_id"):
            match = self.df[self.df[col] == q_clean]
            if not match.empty:
                return self._format_row(match.iloc[0], match_type=f"exact_{col}", score=100)

        # 2. Exact match on company name
        match = self.df[self.df["name_upper"] == q_clean]
        if not match.empty:
            return self._format_row(match.iloc[0], match_type="exact_name", score=100)

        # 3. Fuzzy match on company name
        best = process.extractOne(q_clean, self._names, scorer=fuzz.WRatio)
        if best and best[1] >= min_score:
            _, score, idx = best
            return self._format_row(self.df.iloc[idx], match_type="fuzzy_name", score=round(score, 1))

        return None

    def search(self, query: str, limit: int = 5) -> list[dict]:
        """Return top candidate matches for autocomplete or disambiguation."""
        q = query.strip().upper()
        if not q:
            return []

        results = process.extract(q, self._names, scorer=fuzz.WRatio, limit=limit)
        return [
            self._format_row(self.df.iloc[idx], match_type="search", score=round(score, 1))
            for _, score, idx in results
        ]

    @staticmethod
    def _format_row(row: pd.Series, match_type: str, score: float) -> dict:
        return {
            "isin": row["isin"],
            "company_name": row["company_name"],
            "nse_symbol": row["nse_symbol"] or None,
            "bse_code": row["bse_code"] or None,
            "bse_id": row["bse_id"] or None,
            "exchanges": row["exchanges"],
            "yf_ticker": row["yf_ticker"],
            "match_type": match_type,
            "confidence": score,
        }


if __name__ == "__main__":
    resolver = TickerResolver()
    for test_query in ["TCS", "532540", "Tata Consultancy", "INE002A01018", "Reliance"]:
        print(f"{test_query!r} -> {resolver.resolve(test_query)}")
