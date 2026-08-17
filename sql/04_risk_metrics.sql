-- ============================================================================
-- Rolling volatility and drawdown, per ticker.
--
-- SQLite has no native STDEV, so rolling volatility is built from the
-- identity Var(X) = E[X^2] - E[X]^2, computed with two windowed AVG() calls.
-- This is population variance, not sample variance (n, not n-1) — with 30-
-- and 90-row windows the difference is under a percent, not worth the extra
-- CASE logic.
-- ============================================================================

DROP VIEW IF EXISTS fact_rolling_metrics;
CREATE VIEW fact_rolling_metrics AS
WITH w AS (
    SELECT
        date, ticker, daily_return,
        COUNT(*) OVER (
            PARTITION BY ticker ORDER BY date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS n30,
        AVG(daily_return) OVER (
            PARTITION BY ticker ORDER BY date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS avg30,
        AVG(daily_return * daily_return) OVER (
            PARTITION BY ticker ORDER BY date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS avgsq30,
        COUNT(*) OVER (
            PARTITION BY ticker ORDER BY date ROWS BETWEEN 89 PRECEDING AND CURRENT ROW
        ) AS n90,
        AVG(daily_return) OVER (
            PARTITION BY ticker ORDER BY date ROWS BETWEEN 89 PRECEDING AND CURRENT ROW
        ) AS avg90,
        AVG(daily_return * daily_return) OVER (
            PARTITION BY ticker ORDER BY date ROWS BETWEEN 89 PRECEDING AND CURRENT ROW
        ) AS avgsq90
    FROM fact_returns_daily
    WHERE daily_return IS NOT NULL
)
SELECT
    date,
    ticker,
    -- annualized: daily stdev * sqrt(252 trading days)
    CASE WHEN n30 = 30 THEN sqrt(MAX(avgsq30 - avg30 * avg30, 0.0)) * sqrt(252.0) END AS rolling_vol_30d,
    CASE WHEN n90 = 90 THEN sqrt(MAX(avgsq90 - avg90 * avg90, 0.0)) * sqrt(252.0) END AS rolling_vol_90d
FROM w;


-- fact_drawdown: running peak of the wealth index and the drop from it, per
-- ticker. Max drawdown per ticker is MIN(drawdown) grouped by ticker.
DROP VIEW IF EXISTS fact_drawdown;
CREATE VIEW fact_drawdown AS
WITH wealth AS (
    SELECT date, ticker, 1.0 + cumulative_return AS wealth_index
    FROM fact_cumulative_return
),
peak AS (
    SELECT
        date, ticker, wealth_index,
        MAX(wealth_index) OVER (
            PARTITION BY ticker ORDER BY date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS running_peak
    FROM wealth
)
SELECT
    date, ticker, wealth_index, running_peak,
    wealth_index / running_peak - 1.0 AS drawdown
FROM peak;


-- Standalone: max drawdown per ticker, worst point in the whole window.
-- SELECT ticker, MIN(drawdown) AS max_drawdown
-- FROM fact_drawdown
-- GROUP BY ticker;

-- Standalone: the date each max drawdown trough happened on.
-- SELECT d.ticker, d.date AS trough_date, d.drawdown
-- FROM fact_drawdown d
-- JOIN (SELECT ticker, MIN(drawdown) AS max_drawdown FROM fact_drawdown GROUP BY ticker) m
--   ON m.ticker = d.ticker AND m.max_drawdown = d.drawdown;
