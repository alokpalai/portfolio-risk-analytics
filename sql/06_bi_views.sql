-- ============================================================================
-- Portfolio-level views: the weighted blend of the 10 holdings, and its
-- comparison against the S&P 500 benchmark. These are what export_bi.py and
-- the Power BI report actually read for the allocation, benchmark comparison
-- and cumulative return pages.
-- ============================================================================

-- fact_portfolio_daily: weighted daily portfolio return. HAVING guards
-- against a day where one holding is missing a price (e.g. a bad tick or a
-- gap in the download) silently understating the portfolio return — such a
-- day is dropped rather than computed on a partial weight base.
DROP VIEW IF EXISTS fact_portfolio_daily;
CREATE VIEW fact_portfolio_daily AS
SELECT
    r.date,
    SUM(r.daily_return * d.weight) AS portfolio_return
FROM fact_returns_daily r
JOIN dim_asset d ON d.ticker = r.ticker AND d.is_benchmark = 0
WHERE r.daily_return IS NOT NULL
GROUP BY r.date
HAVING COUNT(*) = (SELECT COUNT(*) FROM dim_asset WHERE is_benchmark = 0);


-- fact_portfolio_vs_benchmark: portfolio and S&P 500 daily returns side by
-- side, plus both cumulative growth curves (same log-sum-exp running product
-- trick used in 03_returns_analysis.sql).
DROP VIEW IF EXISTS fact_portfolio_vs_benchmark;
CREATE VIEW fact_portfolio_vs_benchmark AS
WITH combined AS (
    SELECT
        p.date,
        p.portfolio_return,
        b.daily_return AS benchmark_return
    FROM fact_portfolio_daily p
    JOIN fact_returns_daily b ON b.date = p.date AND b.ticker = '^GSPC'
    WHERE b.daily_return IS NOT NULL
)
SELECT
    date,
    portfolio_return,
    benchmark_return,
    EXP(SUM(LN(1.0 + portfolio_return)) OVER (
        ORDER BY date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )) - 1.0 AS portfolio_cumulative_return,
    EXP(SUM(LN(1.0 + benchmark_return)) OVER (
        ORDER BY date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )) - 1.0 AS benchmark_cumulative_return
FROM combined
ORDER BY date;


-- fact_asset_summary: one row per holding, current weight next to sector,
-- for the allocation page. Kept as a thin view over dim_asset so Power BI
-- has a single obvious table to build the allocation donut from.
DROP VIEW IF EXISTS fact_asset_summary;
CREATE VIEW fact_asset_summary AS
SELECT ticker, sector, weight
FROM dim_asset
WHERE is_benchmark = 0
ORDER BY weight DESC;
