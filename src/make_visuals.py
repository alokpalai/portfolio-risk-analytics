"""
Static charts for the README and reports/findings.md — the same numbers the
Power BI report shows, rendered as PNGs so the analysis is visible without
opening Power BI.

Reads data/processed/*.csv (run export_bi.py first). Writes reports/figures/.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
FIGURES_DIR = ROOT / "reports" / "figures"
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid", context="talk")
PALETTE = ["#2C6E9B", "#E08E45", "#4FA893", "#D66C6C", "#8B6BAE",
           "#C9A227", "#5B8C5A", "#B0567C", "#6E7DAB", "#A65D3B"]


def savefig(fig, name: str) -> None:
    path = FIGURES_DIR / name
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {path}")


def chart_cumulative_vs_benchmark() -> None:
    df = pd.read_csv(PROCESSED_DIR / "fact_portfolio_vs_benchmark.csv", parse_dates=["date"])
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.plot(df["date"], df["portfolio_cumulative_return"] * 100, label="Portfolio",
            color=PALETTE[0], linewidth=2)
    ax.plot(df["date"], df["benchmark_cumulative_return"] * 100, label="S&P 500",
            color=PALETTE[1], linewidth=2, linestyle="--")
    ax.set_title("Cumulative Return: Portfolio vs S&P 500")
    ax.set_ylabel("Cumulative return (%)")
    ax.set_xlabel("")
    ax.legend()
    ax.yaxis.set_major_formatter(mticker.PercentFormatter())
    savefig(fig, "01_cumulative_return_vs_benchmark.png")


def chart_rolling_volatility() -> None:
    df = pd.read_csv(PROCESSED_DIR / "fact_rolling_metrics.csv", parse_dates=["date"])
    pvb = pd.read_csv(PROCESSED_DIR / "fact_portfolio_vs_benchmark.csv", parse_dates=["date"])
    bm = df[df["ticker"] == "^GSPC"]

    # Portfolio-level rolling vol isn't a per-ticker SQL view, so build it
    # here the same way the DB views do: rolling stdev of the blended daily
    # return, annualized.
    port = pvb.set_index("date")["portfolio_return"]
    port_roll_30 = port.rolling(30).std() * (252 ** 0.5)

    fig, ax = plt.subplots(figsize=(11, 6))
    ax.plot(port.index, port_roll_30 * 100, label="Portfolio (30d)", color=PALETTE[0], linewidth=2)
    ax.plot(bm["date"], bm["rolling_vol_30d"] * 100, label="S&P 500 (30d)",
            color=PALETTE[1], linewidth=2, linestyle="--")
    ax.set_title("Rolling 30-Day Annualized Volatility")
    ax.set_ylabel("Annualized volatility (%)")
    ax.set_xlabel("")
    ax.legend()
    savefig(fig, "02_rolling_volatility.png")


def chart_drawdown() -> None:
    df = pd.read_csv(PROCESSED_DIR / "fact_portfolio_vs_benchmark.csv", parse_dates=["date"])
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.fill_between(df["date"], df["portfolio_drawdown"] * 100, 0, color=PALETTE[0], alpha=0.5,
                     label="Portfolio")
    ax.plot(df["date"], df["benchmark_drawdown"] * 100, color=PALETTE[1], linewidth=1.5,
            linestyle="--", label="S&P 500")
    ax.set_title("Drawdown from Prior Peak")
    ax.set_ylabel("Drawdown (%)")
    ax.set_xlabel("")
    ax.legend()
    savefig(fig, "03_drawdown.png")


def chart_correlation_heatmap() -> None:
    df = pd.read_csv(PROCESSED_DIR / "fact_correlation_matrix.csv")
    df = df[(df["ticker_a"] != "^GSPC") & (df["ticker_b"] != "^GSPC")]
    matrix = df.pivot(index="ticker_a", columns="ticker_b", values="correlation")
    order = sorted(matrix.columns)
    matrix = matrix.loc[order, order]

    fig, ax = plt.subplots(figsize=(9, 7.5))
    sns.heatmap(matrix, annot=True, fmt=".2f", cmap="RdYlBu_r", center=0,
                vmin=-1, vmax=1, square=True, linewidths=0.5, ax=ax,
                cbar_kws={"label": "Pearson correlation"})
    ax.set_title("Daily Return Correlation Between Holdings")
    ax.set_xlabel("")
    ax.set_ylabel("")
    savefig(fig, "04_correlation_heatmap.png")


def chart_allocation() -> None:
    df = pd.read_csv(PROCESSED_DIR / "fact_asset_summary.csv").sort_values("weight", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.pie(df["weight"], labels=df["ticker"], autopct="%1.0f%%",
           colors=PALETTE[: len(df)], startangle=90,
           wedgeprops={"width": 0.4, "edgecolor": "white"})
    ax.set_title("Portfolio Allocation by Holding")
    savefig(fig, "05_allocation.png")


def chart_risk_return_scatter() -> None:
    df = pd.read_csv(ROOT / "data" / "processed" / "fact_holding_metrics.csv")
    fig, ax = plt.subplots(figsize=(10, 7))
    for _, row in df.iterrows():
        is_special = row["ticker"] in ("PORTFOLIO", "^GSPC")
        ax.scatter(row["annualized_volatility"] * 100, row["annualized_return"] * 100,
                   s=220 if is_special else 130,
                   color=PALETTE[2] if row["ticker"] == "PORTFOLIO" else
                         (PALETTE[1] if row["ticker"] == "^GSPC" else PALETTE[0]),
                   edgecolors="white", linewidths=1, zorder=3)
        ax.annotate(row["ticker"], (row["annualized_volatility"] * 100, row["annualized_return"] * 100),
                    textcoords="offset points", xytext=(8, 4), fontsize=11)
    ax.set_title("Risk vs Return: Holdings, Portfolio, Benchmark")
    ax.set_xlabel("Annualized volatility (%)")
    ax.set_ylabel("Annualized return (%)")
    ax.axhline(0, color="grey", linewidth=0.8)
    savefig(fig, "06_risk_return_scatter.png")


def main() -> None:
    chart_cumulative_vs_benchmark()
    chart_rolling_volatility()
    chart_drawdown()
    chart_correlation_heatmap()
    chart_allocation()
    chart_risk_return_scatter()


if __name__ == "__main__":
    main()
