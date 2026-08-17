"""
Download daily adjusted price history for the portfolio holdings, the
benchmark, and a risk-free rate proxy from Yahoo Finance.

Real market data, not simulated. Yahoo Finance occasionally throttles or
rate-limits anonymous requests, so this retries with backoff and fails loudly
rather than silently writing partial data.

Output: data/raw/prices.csv (long format: date, ticker, open, high, low,
close, adj_close, volume) and data/raw/risk_free.csv (13-week T-bill yield).
"""

import time
import sys
from pathlib import Path

import pandas as pd
import yfinance as yf

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# Portfolio holdings and static weights, chosen to span sectors and asset
# classes (equities, bonds, gold) so correlation and diversification analysis
# has something real to show.
PORTFOLIO = {
    "AAPL": {"weight": 0.12, "sector": "Technology"},
    "MSFT": {"weight": 0.12, "sector": "Technology"},
    "GOOGL": {"weight": 0.10, "sector": "Communication Services"},
    "JNJ": {"weight": 0.10, "sector": "Healthcare"},
    "JPM": {"weight": 0.10, "sector": "Financials"},
    "XOM": {"weight": 0.08, "sector": "Energy"},
    "PG": {"weight": 0.08, "sector": "Consumer Staples"},
    "HON": {"weight": 0.08, "sector": "Industrials"},
    "BND": {"weight": 0.15, "sector": "Fixed Income"},
    "GLD": {"weight": 0.07, "sector": "Commodities"},
}

BENCHMARK = "^GSPC"          # S&P 500
RISK_FREE_PROXY = "^IRX"     # 13-week Treasury bill discount rate (annualized, %)

PERIOD = "5y"
INTERVAL = "1d"


def download_with_retry(ticker: str, period: str, interval: str, tries: int = 4) -> pd.DataFrame:
    last_err = None
    for attempt in range(1, tries + 1):
        try:
            df = yf.download(
                ticker, period=period, interval=interval,
                auto_adjust=False, progress=False, threads=False,
            )
            if df is not None and not df.empty:
                return df
            last_err = ValueError(f"empty response for {ticker}")
        except Exception as exc:  # noqa: BLE001 - want to retry on anything transient
            last_err = exc
        wait = 2 ** attempt
        print(f"  retry {attempt}/{tries} for {ticker} in {wait}s ({last_err})")
        time.sleep(wait)
    raise RuntimeError(f"failed to download {ticker} after {tries} attempts") from last_err


def main() -> None:
    tickers = list(PORTFOLIO.keys()) + [BENCHMARK]
    frames = []

    for ticker in tickers:
        print(f"downloading {ticker} ...")
        df = download_with_retry(ticker, PERIOD, INTERVAL)
        df = df.reset_index()
        df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
        df.columns = [str(c).lower().replace(" ", "_") for c in df.columns]
        df["ticker"] = ticker
        frames.append(df)

    prices = pd.concat(frames, ignore_index=True)
    prices = prices.rename(columns={"date": "date", "adj_close": "adj_close"})
    keep = ["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"]
    prices = prices[[c for c in keep if c in prices.columns]]
    prices["date"] = pd.to_datetime(prices["date"]).dt.date

    out_path = RAW_DIR / "prices.csv"
    prices.to_csv(out_path, index=False)
    print(f"wrote {len(prices):,} rows to {out_path}")

    print(f"downloading risk-free proxy {RISK_FREE_PROXY} ...")
    try:
        rf = download_with_retry(RISK_FREE_PROXY, PERIOD, INTERVAL)
        rf = rf.reset_index()
        rf.columns = [c[0] if isinstance(c, tuple) else c for c in rf.columns]
        rf.columns = [str(c).lower().replace(" ", "_") for c in rf.columns]
        rf = rf[["date", "close"]].rename(columns={"close": "yield_pct"})
        rf["date"] = pd.to_datetime(rf["date"]).dt.date
        rf_path = RAW_DIR / "risk_free.csv"
        rf.to_csv(rf_path, index=False)
        print(f"wrote {len(rf):,} rows to {rf_path}")
    except Exception as exc:  # noqa: BLE001
        print(f"WARNING: could not fetch risk-free proxy ({exc}); "
              f"analysis.py will fall back to a fixed 4% assumption", file=sys.stderr)

    weights_path = RAW_DIR / "portfolio_weights.csv"
    pd.DataFrame(
        [{"ticker": t, "weight": v["weight"], "sector": v["sector"]} for t, v in PORTFOLIO.items()]
    ).to_csv(weights_path, index=False)
    print(f"wrote weights to {weights_path}")


if __name__ == "__main__":
    main()
