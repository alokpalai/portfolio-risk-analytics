# Building the Power BI report

The .pbix is not in this repo because it's a binary Power BI file and does
not diff usefully in git. This is the spec to build it from the exported
tables. It takes about an hour, most of it on page 1.

Everything the report needs is in `data/processed/`. Run the pipeline first:

```bash
python src/fetch_data.py
python src/build_db.py
python src/analysis.py
python src/export_bi.py
```

## 1. Load the tables

Home > Get data > Text/CSV, and load these ten from `data/processed/`:

| File | Role |
|---|---|
| `dim_date.csv` | date dimension |
| `dim_asset.csv` | ticker, sector, weight, is_benchmark flag |
| `fact_price_daily.csv` | adjusted close and volume, one row per date/ticker |
| `fact_returns_daily.csv` | daily return and cumulative return, per ticker |
| `fact_rolling_metrics.csv` | 30-day and 90-day annualized rolling volatility, per ticker |
| `fact_drawdown.csv` | wealth index and drawdown from peak, per ticker |
| `fact_correlation_matrix.csv` | pairwise correlation, full square (mirrored) |
| `fact_portfolio_vs_benchmark.csv` | blended portfolio and S&P 500 daily returns, cumulative returns, drawdowns |
| `fact_holding_metrics.csv` | annualized return/vol/Sharpe/Sortino/beta/VaR per holding, plus PORTFOLIO and `^GSPC` summary rows |
| `fact_risk_free.csv` | 13-week T-bill yield, used as the risk-free rate |

In Power Query, set `date` to Date type in every table that has one. Set
`weight`, all `*_return`, `*_volatility`, `correlation`, and `yield_pct`
columns to Decimal Number. Leave `ticker`, `sector`, `year_month` as Text.

## 2. Relationships

Model view. All one to many, single direction, from the dimension to the
fact table:

```
dim_date[date]        -> fact_price_daily[date]
dim_date[date]        -> fact_returns_daily[date]
dim_date[date]        -> fact_rolling_metrics[date]
dim_date[date]        -> fact_drawdown[date]
dim_date[date]        -> fact_portfolio_vs_benchmark[date]
dim_date[date]        -> fact_risk_free[date]
dim_asset[ticker]     -> fact_price_daily[ticker]
dim_asset[ticker]     -> fact_returns_daily[ticker]
dim_asset[ticker]     -> fact_rolling_metrics[ticker]
dim_asset[ticker]     -> fact_drawdown[ticker]
```

`fact_holding_metrics` and `fact_correlation_matrix` are intentionally left
unrelated to `dim_asset` — they carry `PORTFOLIO` and `^GSPC` rows that
don't exist in `dim_asset`, and a relationship would silently blank filter
them out. Reference their `ticker` / `ticker_a` columns directly in visuals
and measures instead.

Mark `dim_date` as the date table: right-click it > Mark as date table >
`date`. Nothing in the time-intelligence measures works without this.

## 3. Measures

Paste everything from `measures.dax`. No what-if parameters needed this
time — every measure reads straight off the fact tables.

## 4. Theme

Import `theme.json` (View > Themes > Browse for themes) so the visuals pick
up the palette the Python figures use. Data colours in order: blue, orange,
aqua, red, violet, gold, green, magenta, indigo, brown. Do not let a chart
with more than 10 series cycle back to the start of the palette — split it
instead.

## 5. Pages

### Page 1 — Overview & Allocation

Card row across the top, four cards: `Portfolio Ann Return`,
`Portfolio Ann Volatility`, `Portfolio Sharpe Ratio`, `Portfolio Max Drawdown`.

| Visual | Type | Fields |
|---|---|---|
| Allocation by holding | Donut chart | Legend `dim_asset[ticker]`, Values `dim_asset[weight]`, filtered `is_benchmark = 0` |
| Allocation by sector | Bar chart | Axis `dim_asset[sector]`, Values `dim_asset[weight]`, sorted descending |
| Holdings | Table | `dim_asset[ticker]`, `dim_asset[sector]`, `dim_asset[weight]`, `Holding Ann Return`, `Holding Ann Volatility`, `Holding Sharpe Ratio`, sorted by weight descending |

Format `weight` as a percentage everywhere it appears. Add a text box
stating the window: pull `MIN(dim_date[date])` and `MAX(dim_date[date])`
into two cards or just hardcode it from `reports/headline_numbers.json`
after generation and update it if you re-run the pipeline.

### Page 2 — Performance vs Benchmark

Card row: `Portfolio Sharpe Ratio`, `Benchmark Sharpe Ratio`,
`Portfolio Beta`, `Risk Free Rate`.

| Visual | Type | Fields |
|---|---|---|
| Cumulative return | Line chart | Axis `fact_portfolio_vs_benchmark[date]`, Values `Portfolio Cumulative Return` and `Benchmark Cumulative Return` as two series |
| Rolling volatility | Line chart | Axis `dim_date[date]`, one line per ticker plus a portfolio line — simplest is two visuals: `fact_rolling_metrics[rolling_vol_30d]` filtered to a ticker slicer, and a second small multiple for the benchmark |
| Holding performance | Table | `fact_holding_metrics[ticker]`, `annualized_return`, `annualized_volatility`, `sharpe_ratio`, `sortino_ratio`, `beta_vs_sp500`, sorted by Sharpe descending, excluding the `PORTFOLIO` row via a visual-level filter |
| Risk vs return | Scatter chart | X `fact_holding_metrics[annualized_volatility]`, Y `fact_holding_metrics[annualized_return]`, Legend `ticker`, Size `weight` |

Set the cumulative return lines to percentage format with 1 decimal place.
Add a reference line at 0%.

### Page 3 — Risk & Drawdown

Card row: `Portfolio Max Drawdown`, `Portfolio VaR 95 (1-day)`,
`Portfolio VaR 99 (1-day)`, `Portfolio Sortino Ratio`.

| Visual | Type | Fields |
|---|---|---|
| Drawdown | Area chart | Axis `fact_portfolio_vs_benchmark[date]`, Values `portfolio_drawdown` and `benchmark_drawdown` |
| Max drawdown by holding | Bar chart | Axis `fact_holding_metrics[ticker]`, Values `max_drawdown`, ascending (most negative first), excluding `PORTFOLIO`/`^GSPC` via filter |
| VaR by holding | Bar chart | Axis `ticker`, Values `var_95_1day_historical` |

Drawdown values are negative; format the area chart's y-axis to show the
sign so a reader doesn't misread "smaller magnitude" as "worse."

### Page 4 — Diversification & Correlation

Card row: `Diversification Ratio (full period)`, `Effective N Assets`,
`Avg Pairwise Correlation`.

| Visual | Type | Fields |
|---|---|---|
| Correlation matrix | Matrix visual | Rows `fact_correlation_matrix[ticker_a]`, Columns `ticker_b`, Values `AVERAGE(correlation)`, with conditional formatting > background color scale (red–white–blue, centered on 0, min −1, max 1) to approximate a heatmap |
| Correlation table | Table | `ticker_a`, `ticker_b`, `correlation`, filtered `ticker_a <> ticker_b`, sorted by correlation descending, to surface the highest and lowest pairs at the top and bottom |

Add a text box explaining Effective N Assets: 10 nominal holdings but an
effective count below 10 because the weights aren't equal — that's the
point of the card, make sure the page says so rather than leaving the
reader to guess what "8.4 of 10" means.

## 6. Before you call it done

- Every page has a title and states the analysis window (start/end date,
  number of trading days).
- No visual uses a second y-axis — put related series in matched units
  instead (e.g. both cumulative return lines are already percentages).
- Cross-filtering works: selecting a ticker on page 2's table filters the
  scatter chart.
- The correlation matrix's conditional formatting scale is centered on 0,
  not on the data's min/max — otherwise a page full of positive
  correlations reads as "half red, half blue" when it's actually all one
  color.
- Export a PNG of each page into `reports/figures/` (or reuse the ones
  `src/make_visuals.py` already generated) so the README can show the
  report without the reader installing Power BI.
