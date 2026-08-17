# Raw data

Not tracked in git — regenerate it locally:

```bash
python src/fetch_data.py
```

This pulls 5 years of daily OHLCV price history from Yahoo Finance (via the
`yfinance` library) for the 10 portfolio holdings, the S&P 500 benchmark
(`^GSPC`), and the 13-week Treasury bill yield (`^IRX`) used as the risk-free
rate. It writes:

- `prices.csv` — long format, one row per (date, ticker)
- `risk_free.csv` — one row per date
- `portfolio_weights.csv` — the static holding weights and sectors defined in
  `src/fetch_data.py`

This is real market data, not simulated. Re-running the script later will
pick up a later end date and slightly different history, so the exact numbers
in `reports/` and the Power BI report reflect whatever window was current
when they were last generated — see `reports/headline_numbers.json` for the
window's start/end dates.
