# Data Dictionary — NSE NIFTY-40 Automated Pipeline

| Table / View | Grain | Description |
|---|---|---|
| `raw_prices` | `(ticker, trade_date)` | Raw 5-year daily OHLCV ingest from Yahoo Finance (40 NIFTY 50 `.NS` stocks + `^NSEI`) |
| `fact_daily_price` | `(ticker, trade_date)` | Cleaned, deduplicated OHLCV fact table with positive-price and `high >= low` checks |
| `dim_stock` | `ticker` | Sector mapping and `is_index` flag |
| `dim_date` | `trade_date` | Calendar attributes (`year`, `quarter`, `month`, `day_of_week`) |
| `dq_log` | `(run_ts, check_name)` | Automated data quality gate results (`PASS`/`FAIL`, `rows_checked`, `failed_rows`) |
| `vw_daily_returns` .. `vw_volume_zscore` | `(ticker, trade_date)` | 8 SQL analytical views (returns, SMAs, 30D vol, drawdowns, 60D NIFTY corr, sector perf, 52W range, vol z-score) |
