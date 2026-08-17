"""
Compute the headline risk and performance numbers: annualized return and
volatility, Sharpe and Sortino ratios, max drawdown, beta, historical and
parametric Value-at-Risk, and diversification metrics — per holding and for
the blended portfolio against the S&P 500 benchmark.

Reads portfolio.db (built by build_db.py). Writes reports/headline_numbers.json
and prints a summary table to stdout.
"""

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "portfolio.db"
REPORTS_DIR = ROOT / "reports"
REPORTS_DIR.mkdir(exist_ok=True)
PROCESSED_DIR = ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

TRADING_DAYS = 252


def annualized_return(daily_returns: pd.Series) -> float:
    """Geometric (CAGR-style) annualized return from a daily return series."""
    n = daily_returns.count()
    if n == 0:
        return float("nan")
    total_growth = (1.0 + daily_returns).prod()
    return total_growth ** (TRADING_DAYS / n) - 1.0


def annualized_volatility(daily_returns: pd.Series) -> float:
    return daily_returns.std(ddof=1) * np.sqrt(TRADING_DAYS)


def max_drawdown(daily_returns: pd.Series) -> float:
    wealth = (1.0 + daily_returns).cumprod()
    peak = wealth.cummax()
    return (wealth / peak - 1.0).min()


def sharpe_ratio(ann_return: float, ann_vol: float, risk_free: float) -> float:
    if ann_vol == 0 or np.isnan(ann_vol):
        return float("nan")
    return (ann_return - risk_free) / ann_vol


def sortino_ratio(daily_returns: pd.Series, ann_return: float, risk_free: float) -> float:
    downside = daily_returns[daily_returns < 0]
    if downside.empty:
        return float("nan")
    downside_dev = downside.std(ddof=1) * np.sqrt(TRADING_DAYS)
    if downside_dev == 0 or np.isnan(downside_dev):
        return float("nan")
    return (ann_return - risk_free) / downside_dev


def beta(asset_returns: pd.Series, benchmark_returns: pd.Series) -> float:
    aligned = pd.concat([asset_returns, benchmark_returns], axis=1, sort=False).dropna()
    if len(aligned) < 2:
        return float("nan")
    cov = np.cov(aligned.iloc[:, 0], aligned.iloc[:, 1])
    var_bm = cov[1, 1]
    if var_bm == 0:
        return float("nan")
    return cov[0, 1] / var_bm


def historical_var(daily_returns: pd.Series, confidence: float) -> float:
    """1-day historical VaR, as a positive loss fraction."""
    return -np.percentile(daily_returns.dropna(), (1 - confidence) * 100)


def parametric_var(ann_return: float, ann_vol: float, confidence: float) -> float:
    """1-day parametric (variance-covariance) VaR assuming normal returns."""
    from scipy.stats import norm
    daily_mu = ann_return / TRADING_DAYS
    daily_sigma = ann_vol / np.sqrt(TRADING_DAYS)
    z = norm.ppf(1 - confidence)
    return -(daily_mu + z * daily_sigma)


def main() -> None:
    conn = sqlite3.connect(DB_PATH)

    returns = pd.read_sql("SELECT date, ticker, daily_return FROM fact_returns_daily", conn,
                           parse_dates=["date"])
    returns_wide = returns.pivot(index="date", columns="ticker", values="daily_return")

    weights = pd.read_sql("SELECT ticker, weight, sector FROM dim_asset WHERE is_benchmark = 0", conn)
    weights_map = dict(zip(weights["ticker"], weights["weight"]))

    rf = pd.read_sql("SELECT AVG(yield_pct) AS avg_yield FROM fact_risk_free", conn)
    risk_free_rate = float(rf["avg_yield"].iloc[0]) / 100.0

    pvb = pd.read_sql("SELECT * FROM fact_portfolio_vs_benchmark", conn, parse_dates=["date"])
    pvb = pvb.set_index("date")

    print(f"risk-free rate (avg 13-week T-bill over window): {risk_free_rate:.2%}")
    print(f"trading days in window: {len(pvb)}\n")

    # ---- per-holding metrics ----------------------------------------------
    rows = []
    benchmark_returns = returns_wide["^GSPC"]
    for ticker in weights["ticker"]:
        s = returns_wide[ticker].dropna()
        ar = annualized_return(s)
        av = annualized_volatility(s)
        rows.append({
            "ticker": ticker,
            "sector": weights.loc[weights["ticker"] == ticker, "sector"].iloc[0],
            "weight": weights_map[ticker],
            "annualized_return": ar,
            "annualized_volatility": av,
            "sharpe_ratio": sharpe_ratio(ar, av, risk_free_rate),
            "sortino_ratio": sortino_ratio(s, ar, risk_free_rate),
            "max_drawdown": max_drawdown(s),
            "beta_vs_sp500": beta(s, benchmark_returns),
            "var_95_1day_historical": historical_var(s, 0.95),
        })
    holdings_df = pd.DataFrame(rows).sort_values("weight", ascending=False)

    # ---- benchmark row ------------------------------------------------------
    bm_ar = annualized_return(benchmark_returns)
    bm_av = annualized_volatility(benchmark_returns)
    benchmark_row = {
        "ticker": "^GSPC",
        "sector": "Benchmark",
        "weight": None,
        "annualized_return": bm_ar,
        "annualized_volatility": bm_av,
        "sharpe_ratio": sharpe_ratio(bm_ar, bm_av, risk_free_rate),
        "sortino_ratio": sortino_ratio(benchmark_returns, bm_ar, risk_free_rate),
        "max_drawdown": max_drawdown(benchmark_returns),
        "beta_vs_sp500": 1.0,
        "var_95_1day_historical": historical_var(benchmark_returns, 0.95),
    }

    # ---- portfolio-level metrics --------------------------------------------
    port_returns = pvb["portfolio_return"]
    port_ar = annualized_return(port_returns)
    port_av = annualized_volatility(port_returns)
    port_sharpe = sharpe_ratio(port_ar, port_av, risk_free_rate)
    port_sortino = sortino_ratio(port_returns, port_ar, risk_free_rate)
    port_mdd = max_drawdown(port_returns)
    port_beta = beta(port_returns, benchmark_returns)
    var95_hist = historical_var(port_returns, 0.95)
    var99_hist = historical_var(port_returns, 0.99)
    var95_param = parametric_var(port_ar, port_av, 0.95)

    # Diversification: weighted-average standalone volatility vs actual
    # portfolio volatility. Ratio > 1 means the mix is genuinely diversified
    # (assets don't all move together); ratio == 1 would mean no benefit at all.
    weighted_avg_vol = sum(
        weights_map[row["ticker"]] * row["annualized_volatility"] for row in rows
    )
    diversification_ratio = weighted_avg_vol / port_av if port_av else float("nan")

    # Effective number of assets (inverse Herfindahl index of weights) — a
    # concentration measure independent of correlation.
    effective_n_assets = 1.0 / sum(w ** 2 for w in weights_map.values())

    correlation = pd.read_sql(
        "SELECT ticker_a, ticker_b, correlation FROM fact_correlation "
        "WHERE ticker_a != ticker_b AND ticker_a != '^GSPC' AND ticker_b != '^GSPC'",
        conn,
    )
    avg_pairwise_correlation = correlation["correlation"].mean()

    headline = {
        "window": {
            "start_date": str(pvb.index.min().date()),
            "end_date": str(pvb.index.max().date()),
            "trading_days": int(len(pvb)),
        },
        "risk_free_rate_annualized": risk_free_rate,
        "portfolio": {
            "annualized_return": port_ar,
            "annualized_volatility": port_av,
            "sharpe_ratio": port_sharpe,
            "sortino_ratio": port_sortino,
            "max_drawdown": port_mdd,
            "beta_vs_sp500": port_beta,
            "var_95_1day_historical": var95_hist,
            "var_99_1day_historical": var99_hist,
            "var_95_1day_parametric": var95_param,
            "diversification_ratio": diversification_ratio,
            "effective_n_assets": effective_n_assets,
            "avg_pairwise_correlation": avg_pairwise_correlation,
        },
        "benchmark_sp500": {
            "annualized_return": bm_ar,
            "annualized_volatility": bm_av,
            "sharpe_ratio": benchmark_row["sharpe_ratio"],
            "max_drawdown": benchmark_row["max_drawdown"],
        },
        "holdings": holdings_df.to_dict(orient="records"),
    }

    out_path = REPORTS_DIR / "headline_numbers.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(headline, f, indent=2, default=float)
    print(f"wrote {out_path}\n")

    # Combined per-holding + benchmark + portfolio metrics table, for the
    # Power BI cards/tables that need a whole-window summary rather than a
    # DAX aggregation over daily grain (annualizing and beta don't reduce
    # cleanly through arbitrary date-range slicers, so these are computed
    # once here and treated as fixed for the analysis window).
    portfolio_row = {
        "ticker": "PORTFOLIO", "sector": "Portfolio (blended)", "weight": 1.0,
        "annualized_return": port_ar, "annualized_volatility": port_av,
        "sharpe_ratio": port_sharpe, "sortino_ratio": port_sortino,
        "max_drawdown": port_mdd, "beta_vs_sp500": port_beta,
        "var_95_1day_historical": var95_hist,
    }
    metrics_table = pd.concat([
        holdings_df,
        pd.DataFrame([benchmark_row]),
        pd.DataFrame([portfolio_row]),
    ], ignore_index=True)
    metrics_path = PROCESSED_DIR / "fact_holding_metrics.csv"
    metrics_table.to_csv(metrics_path, index=False)
    print(f"wrote {metrics_path}")

    pd.set_option("display.float_format", lambda x: f"{x:.4f}")
    print("=== Per-holding metrics ===")
    print(holdings_df.to_string(index=False))
    print("\n=== Portfolio vs benchmark ===")
    summary = pd.DataFrame([
        {"": "Portfolio", "Ann. Return": port_ar, "Ann. Vol": port_av,
         "Sharpe": port_sharpe, "Sortino": port_sortino, "Max DD": port_mdd, "Beta": port_beta},
        {"": "S&P 500", "Ann. Return": bm_ar, "Ann. Vol": bm_av,
         "Sharpe": benchmark_row["sharpe_ratio"], "Sortino": benchmark_row["sortino_ratio"],
         "Max DD": benchmark_row["max_drawdown"], "Beta": 1.0},
    ])
    print(summary.to_string(index=False))
    print(f"\nDiversification ratio: {diversification_ratio:.3f}  "
          f"(weighted avg standalone vol / portfolio vol)")
    print(f"Effective number of assets: {effective_n_assets:.2f} of {len(weights_map)} holdings")
    print(f"Average pairwise correlation (holdings only): {avg_pairwise_correlation:.3f}")
    print(f"1-day historical VaR: 95% = {var95_hist:.2%}, 99% = {var99_hist:.2%}")

    conn.close()


if __name__ == "__main__":
    main()
