"""
Export the daily-grain tables Power BI reads directly: prices, returns,
cumulative returns, rolling volatility, drawdown, correlation, portfolio vs
benchmark, and a date dimension. Whole-window summary metrics (Sharpe, beta,
etc.) come from analysis.py instead — see fact_holding_metrics.csv.

Reads portfolio.db. Writes data/processed/*.csv. This is what BUILD_GUIDE.md
tells you to point Power BI's Get Data at.
"""

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "portfolio.db"
PROCESSED_DIR = ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def export_dim_date(conn: sqlite3.Connection) -> None:
    dates = pd.read_sql("SELECT DISTINCT date FROM fact_price_daily ORDER BY date", conn,
                         parse_dates=["date"])
    d = dates["date"]
    dim_date = pd.DataFrame({
        "date": d,
        "year": d.dt.year,
        "month_no": d.dt.month,
        "month_name": d.dt.strftime("%b"),
        "quarter": "Q" + d.dt.quarter.astype(str),
        "year_month": d.dt.strftime("%Y-%m"),
        "day_of_week": d.dt.strftime("%a"),
    })
    dim_date.to_csv(PROCESSED_DIR / "dim_date.csv", index=False)


def export_table(conn: sqlite3.Connection, sql: str, filename: str, **read_sql_kwargs) -> pd.DataFrame:
    df = pd.read_sql(sql, conn, **read_sql_kwargs)
    df.to_csv(PROCESSED_DIR / filename, index=False)
    print(f"wrote {filename} ({len(df):,} rows)")
    return df


def export_correlation_matrix(conn: sqlite3.Connection) -> None:
    """Mirror the upper-triangle fact_correlation view into a full square
    matrix — nicer for a Power BI matrix visual / heatmap than a long table
    the reader has to mentally transpose."""
    long = pd.read_sql("SELECT ticker_a, ticker_b, correlation FROM fact_correlation", conn)
    mirrored = pd.concat([
        long,
        long.rename(columns={"ticker_a": "ticker_b", "ticker_b": "ticker_a"}),
    ], ignore_index=True).drop_duplicates(subset=["ticker_a", "ticker_b"])
    mirrored.to_csv(PROCESSED_DIR / "fact_correlation_matrix.csv", index=False)
    print(f"wrote fact_correlation_matrix.csv ({len(mirrored):,} rows)")


def main() -> None:
    conn = sqlite3.connect(DB_PATH)

    export_dim_date(conn)

    export_table(conn, "SELECT ticker, sector, weight, is_benchmark FROM dim_asset",
                 "dim_asset.csv")

    export_table(conn, "SELECT date, yield_pct FROM fact_risk_free ORDER BY date",
                 "fact_risk_free.csv", parse_dates=["date"])

    export_table(
        conn,
        "SELECT date, ticker, adj_close, volume FROM fact_price_daily ORDER BY date",
        "fact_price_daily.csv", parse_dates=["date"],
    )

    export_table(
        conn,
        """
        SELECT r.date, r.ticker, r.daily_return, c.cumulative_return
        FROM fact_returns_daily r
        LEFT JOIN fact_cumulative_return c ON c.date = r.date AND c.ticker = r.ticker
        WHERE r.daily_return IS NOT NULL
        ORDER BY r.date
        """,
        "fact_returns_daily.csv", parse_dates=["date"],
    )

    export_table(
        conn,
        "SELECT date, ticker, rolling_vol_30d, rolling_vol_90d FROM fact_rolling_metrics ORDER BY date",
        "fact_rolling_metrics.csv", parse_dates=["date"],
    )

    export_table(
        conn,
        "SELECT date, ticker, wealth_index, drawdown FROM fact_drawdown ORDER BY date",
        "fact_drawdown.csv", parse_dates=["date"],
    )

    export_correlation_matrix(conn)

    pvb = export_table(
        conn,
        "SELECT * FROM fact_portfolio_vs_benchmark ORDER BY date",
        "fact_portfolio_vs_benchmark.csv", parse_dates=["date"],
    )
    # Add drawdown for the blended portfolio and the benchmark — the SQL view
    # fact_drawdown is per-ticker only, and the portfolio isn't a ticker.
    for col, ret_col in [("portfolio_drawdown", "portfolio_cumulative_return"),
                          ("benchmark_drawdown", "benchmark_cumulative_return")]:
        wealth = 1.0 + pvb[ret_col]
        pvb[col] = wealth / wealth.cummax() - 1.0
    pvb.to_csv(PROCESSED_DIR / "fact_portfolio_vs_benchmark.csv", index=False)
    print("added portfolio/benchmark drawdown columns to fact_portfolio_vs_benchmark.csv")

    export_table(conn, "SELECT ticker, sector, weight FROM fact_asset_summary",
                 "fact_asset_summary.csv")

    conn.close()
    print(f"\nall Power BI source tables written to {PROCESSED_DIR}")


if __name__ == "__main__":
    main()
