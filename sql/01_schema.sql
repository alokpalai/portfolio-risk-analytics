-- ============================================================================
-- Schema notes
-- ============================================================================
-- The three base tables are loaded straight from CSV by src/build_db.py
-- (pandas .to_sql), not created here — that keeps the column types in sync
-- with whatever pandas inferred from data/raw/. This file only adds the
-- indexes those loads don't create, and documents the grain of each table.
--
--   dim_asset          one row per ticker: weight, sector, is_benchmark flag
--                       grain: ticker
--
--   fact_price_daily    one row per (date, ticker): OHLCV + adjusted close
--                       grain: date, ticker
--
--   fact_risk_free      one row per date: 13-week T-bill yield, percent,
--                       annualized (falls back to a flat 4% if the Yahoo
--                       download failed — see build_db.py)
--                       grain: date
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_price_ticker_date ON fact_price_daily (ticker, date);
CREATE INDEX IF NOT EXISTS idx_price_date ON fact_price_daily (date);
CREATE INDEX IF NOT EXISTS idx_asset_ticker ON dim_asset (ticker);
CREATE INDEX IF NOT EXISTS idx_riskfree_date ON fact_risk_free (date);
