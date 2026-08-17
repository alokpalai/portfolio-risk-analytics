-- ============================================================================
-- Daily returns per asset, plus a couple of standalone queries that show
-- what the return series looks like without needing Python.
-- ============================================================================

-- fact_returns_daily: simple daily percent return per ticker, using LAG to
-- compare each close against the previous trading day's close.
DROP VIEW IF EXISTS fact_returns_daily;
CREATE VIEW fact_returns_daily AS
SELECT
    date,
    ticker,
    adj_close,
    adj_close / LAG(adj_close) OVER (PARTITION BY ticker ORDER BY date) - 1.0 AS daily_return
FROM fact_price_daily;


-- fact_cumulative_return: growth of $1 invested at the start of the window,
-- per ticker. Built by summing log returns (additive) and exponentiating
-- back, which is the standard way to get a running product out of a window
-- function without SQLite needing a native PRODUCT() aggregate.
DROP VIEW IF EXISTS fact_cumulative_return;
CREATE VIEW fact_cumulative_return AS
SELECT
    date,
    ticker,
    EXP(
        SUM(LN(1.0 + daily_return)) OVER (
            PARTITION BY ticker ORDER BY date
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        )
    ) - 1.0 AS cumulative_return
FROM fact_returns_daily
WHERE daily_return IS NOT NULL;


-- Standalone: best and worst single trading day per ticker.
-- SELECT ticker, date, daily_return
-- FROM (
--     SELECT *, RANK() OVER (PARTITION BY ticker ORDER BY daily_return DESC) AS rnk_best,
--                RANK() OVER (PARTITION BY ticker ORDER BY daily_return ASC) AS rnk_worst
--     FROM fact_returns_daily WHERE daily_return IS NOT NULL
-- )
-- WHERE rnk_best = 1 OR rnk_worst = 1;

-- Standalone: monthly return per ticker, built off the last trading day's
-- close in each calendar month.
-- WITH month_end AS (
--     SELECT date, ticker, adj_close, strftime('%Y-%m', date) AS year_month,
--            ROW_NUMBER() OVER (
--                PARTITION BY ticker, strftime('%Y-%m', date) ORDER BY date DESC
--            ) AS rn
--     FROM fact_price_daily
-- )
-- SELECT ticker, year_month, adj_close AS month_end_close,
--        adj_close / LAG(adj_close) OVER (PARTITION BY ticker ORDER BY year_month) - 1.0 AS monthly_return
-- FROM month_end WHERE rn = 1;
