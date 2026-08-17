-- ============================================================================
-- Pairwise Pearson correlation of daily returns between every two tickers,
-- computed with the raw-score formula so it works as a single aggregate
-- query, no external stats functions needed:
--
--   r = ( n*Sum(xy) - Sum(x)*Sum(y) )
--       / sqrt( (n*Sum(x^2) - Sum(x)^2) * (n*Sum(y^2) - Sum(y)^2) )
--
-- Self-joined on date so only trading days both tickers have a return count.
-- `a.ticker <= b.ticker` keeps one row per pair (upper triangle, including
-- the diagonal where correlation is 1 by construction) — export_bi.py
-- mirrors it into a full square matrix for the heatmap.
-- ============================================================================

DROP VIEW IF EXISTS fact_correlation;
CREATE VIEW fact_correlation AS
SELECT
    a.ticker AS ticker_a,
    b.ticker AS ticker_b,
    COUNT(*) AS n_obs,
    (
        COUNT(*) * SUM(a.daily_return * b.daily_return) - SUM(a.daily_return) * SUM(b.daily_return)
    ) / (
        sqrt(COUNT(*) * SUM(a.daily_return * a.daily_return) - SUM(a.daily_return) * SUM(a.daily_return))
        * sqrt(COUNT(*) * SUM(b.daily_return * b.daily_return) - SUM(b.daily_return) * SUM(b.daily_return))
    ) AS correlation
FROM fact_returns_daily a
JOIN fact_returns_daily b
    ON a.date = b.date AND a.ticker <= b.ticker
WHERE a.daily_return IS NOT NULL AND b.daily_return IS NOT NULL
GROUP BY a.ticker, b.ticker;


-- Standalone: the single most correlated pair of distinct holdings — the
-- weakest link in the diversification story.
-- SELECT * FROM fact_correlation
-- WHERE ticker_a != ticker_b
-- ORDER BY correlation DESC LIMIT 1;

-- Standalone: the most negatively correlated (or least correlated) pair —
-- the hedge that's actually doing work.
-- SELECT * FROM fact_correlation
-- WHERE ticker_a != ticker_b
-- ORDER BY correlation ASC LIMIT 1;
