# Where the data comes from

Real, public market data — not simulated, unlike a couple of the other
projects in this portfolio series.

- **Prices**: daily OHLCV for 10 holdings plus the S&P 500 index, pulled
  from Yahoo Finance via the `yfinance` library (`src/fetch_data.py`).
  Adjusted close is used everywhere returns are calculated, so splits and
  dividends are accounted for.
- **Risk-free rate**: the 13-week U.S. Treasury bill discount rate
  (`^IRX` on Yahoo Finance), averaged over the analysis window. If that
  download fails (Yahoo doesn't always serve `^IRX` reliably), `build_db.py`
  falls back to a flat 4% annualized assumption and the console output says
  so — check for that warning before trusting a Sharpe ratio.
- **Window**: a rolling 5 years ending on whatever date `fetch_data.py` was
  last run (`period="5y"` in the yfinance call). The exact start/end dates
  for the numbers in this repo are recorded in
  `reports/headline_numbers.json` under `"window"`.

## Portfolio construction

The 10 holdings and their weights (`src/fetch_data.py`, `PORTFOLIO` dict)
are a deliberately built sample, not a real brokerage account: large-cap
names spanning technology, healthcare, financials, energy, consumer
staples, industrials and communication services, plus a bond ETF (`BND`)
and gold (`GLD`) for genuine asset-class diversification. Weights are
static for the whole window — no rebalancing is simulated, so drift over
the period is real and shows up if you look at what the weights would
imply versus what a true buy-and-hold portfolio's value-weighted exposure
would have become.

## Why these choices

- **252 trading days/year** for annualization — the standard U.S. equity
  market convention, not calendar days.
- **Population (not sample) statistics** for rolling volatility in SQL —
  see the comment in `sql/04_risk_metrics.sql`. With 30+ observations the
  n vs n-1 correction is under a percent.
- **Geometric (CAGR-style) annualized return**, not the arithmetic mean of
  daily returns scaled up — the arithmetic version overstates return for
  any series with volatility, since it ignores the variance drag from
  compounding.
- **Historical VaR** as the headline risk figure, with a parametric
  (variance-covariance, normal-distribution) VaR alongside it for
  comparison. Historical VaR makes no distributional assumption; the gap
  between the two numbers is itself informative about how fat the tails
  in this window actually were.

## Limitations

- Five years is one market regime more than a full cycle, but it's still
  one sample path. None of these Sharpe/Sortino/beta numbers should be
  read as forward-looking estimates.
- No transaction costs, taxes, dividends reinvestment timing, or slippage
  are modeled. Adjusted close already bakes dividends into the return
  series, but nothing here simulates actually holding and rebalancing a
  real account.
- The risk-free proxy is a discount rate on `^IRX`, which is not exactly
  the same thing as a T-bill's investment yield — close enough for a
  Sharpe ratio, not close enough for a fixed-income desk.
- Static weights with no rebalancing means the "current" allocation shown
  on the overview page is the *starting* allocation, not what the drifted
  portfolio actually looks like today. That drift is a fair thing to add
  as a follow-up (see the README's "possible extensions").
