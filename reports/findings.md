# Findings

Window: **18 Aug 2021 – 17 Aug 2026**, 1,254 trading days. Full numbers in
[`headline_numbers.json`](headline_numbers.json); this is the narrative
behind them. Regenerate both with `python src/analysis.py`.

## Portfolio vs benchmark

| | Ann. Return | Ann. Volatility | Sharpe | Sortino | Max Drawdown | Beta |
|---|---|---|---|---|---|---|
| **Portfolio** | 14.28% | 12.44% | 0.85 | 1.21 | -16.77% | 0.65 |
| **S&P 500** | 11.82% | 17.04% | 0.48 | 0.66 | -25.43% | 1.00 |

Risk-free rate used: 3.66% annualized (average 13-week T-bill yield over
the window). The portfolio beat the benchmark on return *and* on every
risk measure at the same time — it didn't win by taking more risk, it won
by taking less.

## Why: the diversification is doing real work, not just diluting

- **Average pairwise correlation between holdings: 0.20.** Low enough that
  combining them isn't just averaging risk, it's cancelling some of it.
- **Effective number of assets: 9.49 of 10** (inverse Herfindahl of the
  weights) — the weighting is close enough to equal that no single holding
  dominates the concentration math.
- **Diversification ratio: 1.75** — the weighted average of the 10
  holdings' *standalone* volatilities is 1.75x the portfolio's *actual*
  volatility. That gap is the quantified benefit of the mix, not an
  assumption.
- **The bond and gold sleeve (BND 15% + GLD 7% = 22% of the portfolio)**
  carries betas of 0.07 and 0.16 against the S&P 500 — they barely move
  with the market at all, which is exactly what pulls portfolio beta down
  to 0.65 and shrinks the drawdown.

See [`04_correlation_heatmap.png`](figures/04_correlation_heatmap.png):
the tightest correlations are all inside the equity sleeve (MSFT-GOOGL
0.55, AAPL-MSFT 0.53, AAPL-GOOGL 0.52), which is unsurprising — mega-cap
tech and communications names share macro sensitivity. BND and GLD sit
apart from that cluster and from each other, which is the diversification
the portfolio actually gets paid for.

## Where the return came from — and where it didn't

Per-holding annualized return, sorted by contribution intuition rather
than just Sharpe:

| Ticker | Sector | Weight | Ann. Return | Ann. Vol | Sharpe | Beta |
|---|---|---|---|---|---|---|
| XOM | Energy | 8% | 28.2% | 26.7% | 0.92 | 0.41 |
| JPM | Financials | 10% | 21.4% | 24.4% | 0.73 | 0.89 |
| GOOGL | Communication Services | 10% | 20.6% | 32.1% | 0.53 | 1.27 |
| GLD | Commodities | 7% | 19.5% | 18.6% | 0.85 | 0.16 |
| AAPL | Technology | 12% | 15.8% | 28.0% | 0.43 | 1.19 |
| MSFT | Technology | 12% | 11.3% | 28.2% | 0.27 | 1.15 |
| JNJ | Healthcare | 10% | 11.0% | 17.5% | 0.42 | 0.16 |
| PG | Consumer Staples | 8% | 2.3% | 18.1% | -0.07 | 0.29 |
| HON | Industrials | 8% | 2.1% | 22.6% | -0.07 | 0.78 |
| BND | Fixed Income | 15% | -0.3% | 6.0% | -0.66 | 0.07 |

Two things worth naming plainly:

1. **XOM and GLD had the best risk-adjusted returns in the portfolio**
   (Sharpe 0.92 and 0.85), and neither is a large weight (8% and 7%). The
   two biggest weights, AAPL and MSFT at 12% each, actually have two of
   the *weaker* Sharpe ratios among the equities (0.43 and 0.27) — sized
   for stability and sector representation, not because they were the
   best performers in hindsight.
2. **BND lost money on a standalone basis** (-0.3% annualized, Sharpe
   -0.66) over a window that included a sustained bond bear market. It's
   still doing its job: beta 0.07 to the S&P 500 and the lowest standalone
   volatility of any holding (6.0%), which is why it's sized at 15%, the
   largest single weight in the portfolio — its purpose here is the
   drawdown reduction visible in the portfolio-level numbers, not return.

## Risk in a single bad day

1-day historical VaR: **95% confidence, 1.22%** of portfolio value;
**99% confidence, 2.11%**. The parametric (normal-distribution) VaR at 95%
comes out to 1.23% — close enough to the historical figure that daily
returns in this window don't show serious fat-tail behavior beyond what a
normal distribution would predict. That's a property of this specific
5-year window, not a guarantee about the next one.

## Reading these numbers honestly

- One 5-year sample, one specific set of 10 tickers and static weights.
  Nothing here forecasts future performance, and the "possible extensions"
  section of the README (rebalancing simulation, Monte Carlo forward VaR)
  exists specifically because a single historical backtest isn't enough to
  stand on for anything forward-looking.
- The equity sleeve leans mega-cap tech/communications (34% combined in
  AAPL+MSFT+GOOGL) — the portfolio's strong showing versus the S&P 500 is
  partly a bet on names that happen to have outperformed the broader index
  over this exact window, not purely a diversification effect. The
  diversification ratio and correlation numbers above isolate the part of
  the outperformance that *is* structural (lower correlation, lower beta)
  from the part that's just holding-selection luck.
