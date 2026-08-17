# Portfolio Risk & Performance Analytics

A 10-holding, multi-asset-class portfolio (large-cap equities across seven
sectors, plus a bond ETF and gold) analyzed against the S&P 500 over a
rolling 5-year window: returns, volatility, Sharpe and Sortino ratios,
drawdown, Value-at-Risk, beta, and correlation-based diversification. SQL
for the modelling, Python for the pipeline and risk math, Power BI for the
report.

> **The prices are real.** Pulled from Yahoo Finance via `yfinance`, not
> simulated. The portfolio itself — which 10 tickers, what weights — is a
> constructed example built to span sectors and asset classes, not an
> actual brokerage account. See [`docs/data_notes.md`](docs/data_notes.md)
> for the exact construction and every methodology choice.

## The headline

**The portfolio outran the S&P 500 (14.3% vs 11.8% annualized) while
carrying about a quarter less volatility and a third smaller drawdown —
a Sharpe ratio of 0.85 against the index's 0.48.**

![Cumulative return: portfolio vs S&P 500](reports/figures/01_cumulative_return_vs_benchmark.png)

Over 18 Aug 2021 to 17 Aug 2026 (1,254 trading days), the portfolio returned
14.28% annualized against 11.82% for the S&P 500, at 12.44% annualized
volatility versus the index's 17.04%. Sharpe ratio 0.85 against the
benchmark's 0.48, using the average 13-week T-bill yield over the window
(3.66%) as the risk-free rate. Max drawdown was -16.8% against the index's
-25.4%, and portfolio beta to the S&P 500 came out to 0.65 — the bond and
gold sleeve (22% combined) is doing real work, not just padding the
holdings count.

None of that is a claim that the construction is repeatable — it's one
5-year sample with 60% of its weight in mega-cap tech/communications names
that happened to have a strong run. The point worth taking from it is
methodological: the same SQL views and Python risk math would surface a
*worse* Sharpe ratio just as clearly if the sample window had been
different, and the diversification metrics (below) explain mechanically
*why* the drawdown was smaller, rather than just asserting that it was.

Full numbers in [`reports/findings.md`](reports/findings.md) and
[`reports/headline_numbers.json`](reports/headline_numbers.json).

## What is in here

```
sql/          schema, data quality checks, and the analysis queries
src/          data fetch, database build, risk/performance analysis, exports, charts
powerbi/      DAX measures, theme, and the report build spec
reports/      findings, headline numbers, figures
docs/         how the data was built and every methodology choice
data/         raw prices (not tracked) and processed tables for Power BI (tracked)
```

## Running it

Python 3.11 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate          # .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

python src/fetch_data.py        # pulls 5y daily prices from Yahoo Finance, ~1-2 minutes
python src/build_db.py          # loads portfolio.db, runs SQL views + data quality checks
python src/analysis.py          # risk/performance metrics -> reports/headline_numbers.json
python src/export_bi.py         # writes data/processed/ for Power BI
python src/make_visuals.py      # charts -> reports/figures/
```

Prices come from a live API, so re-running `fetch_data.py` on a different
day pulls a different 5-year window and every downstream number moves.
`portfolio.db` and `data/raw/` are not tracked in git for that reason;
`data/processed/` is, so the Power BI report and the charts in this README
reflect one specific, reproducible run — see
[`reports/headline_numbers.json`](reports/headline_numbers.json) for its
exact date range.

For the Power BI report, follow
[`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md). The .pbix isn't
committed because a binary file doesn't diff usefully in git, so the spec
covers the model, relationships, every DAX measure, and every page.

## How the analysis is put together

**SQL does the return, drawdown and correlation math**, not just the
loading. `sql/03_returns_analysis.sql` through `06_bi_views.sql` build daily
returns with `LAG`, cumulative growth with a log-sum-exp running product
(`SUM(LN(1+r)) OVER (...)` then `EXP`), rolling volatility from the
`E[X²] - E[X]²` identity since SQLite has no native `STDEV`, running-peak
drawdown, and pairwise Pearson correlation via a self-join — all as views,
so Python and Power BI read the same numbers instead of recomputing them
differently in three places.

**Python handles what doesn't reduce cleanly to SQL**: annualization
(geometric, CAGR-style, not the arithmetic mean scaled up — see
`docs/data_notes.md` for why that distinction matters), Sharpe and Sortino
ratios, beta via covariance, historical and parametric Value-at-Risk, and
the diversification ratio and effective-N-assets concentration measures.

**Power BI's DAX recomputes the portfolio-level performance measures live**
off the daily fact table (`PRODUCTX`, `STDEV.P`, `COVARIANCE.P`,
`PERCENTILE.INC`), so slicing the date range on the report actually
re-annualizes rather than just filtering a precomputed number. Per-holding
metrics and the two diversification scalars are precomputed in Python over
the fixed 5-year window instead — `powerbi/measures.dax` documents exactly
which measures are which and why.

## The SQL

`sql/` is the part worth reading if you want to see the modelling rather
than just the results.

- `01_schema.sql` — indexes and documented grain for the three base tables
- `02_data_quality_checks.sql` — duplicate rows, bad prices, weight
  mismatches, missing tickers, and gap detection. Every check returns zero
  when the data is clean; `build_db.py` runs and reports all of them.
- `03_returns_analysis.sql` — daily returns (`LAG`) and cumulative growth
- `04_risk_metrics.sql` — rolling 30d/90d volatility, running-peak drawdown
- `05_correlation_analysis.sql` — pairwise Pearson correlation, self-join
- `06_bi_views.sql` — the weighted portfolio blend and the portfolio-vs-
  benchmark view everything else is built on

Written for SQLite so it runs with no server. `LN`/`EXP`/`sqrt` are SQLite's
math extension functions (available since 3.35, mirrored in Postgres as
`ln`/`exp`/`sqrt` too); the two-argument `MAX(x, 0.0)` used as a scalar
floor in `04_risk_metrics.sql` is the one SQLite-specific idiom — Postgres
would want `GREATEST(x, 0.0)` instead.

## Diversification

Average pairwise correlation across the 10 holdings is 0.20 — low enough
that the portfolio's effective number of assets (inverse Herfindahl of the
weights) comes out to 9.49 of 10, and the diversification ratio (weighted
average standalone volatility over actual portfolio volatility) is 1.75:
the mix is genuinely getting a volatility discount from not everything
moving together, not just from holding more tickers.

![Allocation by holding](reports/figures/05_allocation.png)

![Correlation between holdings](reports/figures/04_correlation_heatmap.png)

## Charts

![Rolling 30-day volatility](reports/figures/02_rolling_volatility.png)

![Drawdown from peak](reports/figures/03_drawdown.png)

![Risk vs return](reports/figures/06_risk_return_scatter.png)

## Limitations

- Five years is one sample path through one market regime, not a
  forward-looking estimate of anything.
- Static weights, no rebalancing modeled — see `docs/data_notes.md`.
- No transaction costs, taxes, or slippage.
- The risk-free proxy (`^IRX`) is a discount rate, not an investment yield;
  close enough for a Sharpe ratio, not for fixed-income work.
- SQLite's rolling volatility uses population (not sample) variance — the
  n vs n-1 correction is under a percent at 30+ observations, noted rather
  than hidden.

## Possible extensions

- Simulate periodic rebalancing (quarterly, threshold-based) and compare
  the drift-let-run portfolio against it.
- Monte Carlo forward simulation off the fitted return distribution, for a
  forward-looking VaR alongside the historical one.
- Factor decomposition (Fama-French) instead of a single-benchmark beta.
