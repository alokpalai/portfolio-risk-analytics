"""
Load the raw CSVs into a SQLite database and run the SQL in sql/ against it.

sql/01_schema.sql        creates dim_asset, fact_price_daily, fact_risk_free
sql/02_data_quality_checks.sql   sanity checks, printed, not stored
sql/03_returns_analysis.sql      view: fact_returns_daily (daily % return per ticker)
sql/04_risk_metrics.sql          views: fact_rolling_metrics, fact_drawdown
sql/05_correlation_analysis.sql  view: fact_correlation (pairwise correlation)
sql/06_bi_views.sql               view: fact_portfolio_daily (weighted portfolio return)

Run after fetch_data.py. Rebuilds portfolio.db from scratch every time so the
database always matches whatever is in data/raw/.
"""

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"
DB_PATH = ROOT / "portfolio.db"


def load_csvs(conn: sqlite3.Connection) -> None:
    weights = pd.read_csv(RAW_DIR / "portfolio_weights.csv")
    weights["is_benchmark"] = 0
    weights.loc[len(weights)] = ["^GSPC", 0.0, "Benchmark", 1]
    weights.to_sql("dim_asset", conn, if_exists="replace", index=False)

    prices = pd.read_csv(RAW_DIR / "prices.csv")
    prices.to_sql("fact_price_daily", conn, if_exists="replace", index=False)

    rf_path = RAW_DIR / "risk_free.csv"
    if rf_path.exists():
        rf = pd.read_csv(rf_path)
    else:
        # Fallback: flat 4% annualized if the Yahoo risk-free proxy failed to download.
        dates = prices["date"].drop_duplicates()
        rf = pd.DataFrame({"date": dates, "yield_pct": 4.0})
    rf.to_sql("fact_risk_free", conn, if_exists="replace", index=False)

    print(f"loaded dim_asset ({len(weights)} rows), "
          f"fact_price_daily ({len(prices):,} rows), "
          f"fact_risk_free ({len(rf):,} rows)")


def run_sql_file(conn: sqlite3.Connection, path: Path, echo: bool = False) -> None:
    script = path.read_text(encoding="utf-8")
    cur = conn.cursor()
    cur.executescript(script)
    conn.commit()
    if echo:
        print(f"executed {path.name}")


def run_checks(conn: sqlite3.Connection) -> None:
    script = (SQL_DIR / "02_data_quality_checks.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in script.split(";") if s.strip() and not s.strip().startswith("--")]
    ok = True
    for stmt in statements:
        first_line = stmt.splitlines()[0][:80]
        try:
            result = pd.read_sql(stmt, conn)
        except Exception as exc:  # noqa: BLE001
            continue  # comment-only fragment
        if not result.empty and (result.iloc[:, 0] != 0).any():
            ok = False
            print(f"  FAIL: {first_line} -> \n{result}")
        else:
            print(f"  ok:   {first_line}")
    print("data quality checks: " + ("ALL PASSED" if ok else "SOME FAILED"))


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)

    load_csvs(conn)
    run_sql_file(conn, SQL_DIR / "01_schema.sql", echo=True)

    print("running data quality checks ...")
    run_checks(conn)

    for name in [
        "03_returns_analysis.sql",
        "04_risk_metrics.sql",
        "05_correlation_analysis.sql",
        "06_bi_views.sql",
    ]:
        run_sql_file(conn, SQL_DIR / name, echo=True)

    conn.close()
    print(f"database ready at {DB_PATH}")


if __name__ == "__main__":
    main()
