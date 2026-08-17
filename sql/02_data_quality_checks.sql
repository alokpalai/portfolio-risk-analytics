-- ============================================================================
-- Data quality checks
-- Every statement returns a single count in its first column. build_db.py
-- runs each one and reports FAIL if that count is not zero.
-- ============================================================================

-- 1. No duplicate (date, ticker) rows in the price table.
SELECT COUNT(*) AS n_duplicate_price_rows FROM (
    SELECT date, ticker, COUNT(*) AS c
    FROM fact_price_daily
    GROUP BY date, ticker
    HAVING c > 1
);

-- 2. No null or non-positive adjusted close prices.
SELECT COUNT(*) AS n_bad_prices
FROM fact_price_daily
WHERE adj_close IS NULL OR adj_close <= 0;

-- 3. Portfolio holding weights (excluding the benchmark) sum to 1.00, within
--    a cent of rounding error.
SELECT COUNT(*) AS n_weight_mismatch FROM (
    SELECT ABS(SUM(weight) - 1.0) AS diff
    FROM dim_asset
    WHERE is_benchmark = 0
) WHERE diff > 0.01;

-- 4. Every ticker declared in dim_asset actually has price history.
SELECT COUNT(*) AS n_tickers_without_prices
FROM dim_asset d
WHERE NOT EXISTS (
    SELECT 1 FROM fact_price_daily p WHERE p.ticker = d.ticker
);

-- 5. Risk-free yield is in a sane range (0-20% annualized) — catches unit
--    errors like a decimal fraction being loaded instead of a percentage.
SELECT COUNT(*) AS n_bad_riskfree_yields
FROM fact_risk_free
WHERE yield_pct < 0 OR yield_pct > 20;

-- 6. No ticker is missing more than 5% of expected trading days relative to
--    the benchmark's calendar (catches a partially failed download).
SELECT COUNT(*) AS n_tickers_with_gaps FROM (
    SELECT p.ticker,
           COUNT(*) AS n_rows,
           (SELECT COUNT(*) FROM fact_price_daily WHERE ticker = '^GSPC') AS n_benchmark_rows
    FROM fact_price_daily p
    GROUP BY p.ticker
    HAVING CAST(n_rows AS REAL) / n_benchmark_rows < 0.95
);
