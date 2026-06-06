-- View 1: Daily Simple Return, Log Return, and Cumulative Return
CREATE VIEW vw_daily_returns AS
WITH lagged AS (
    SELECT
        ticker,
        trade_date,
        adj_close,
        LAG(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date) AS prev_adj_close,
        FIRST_VALUE(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date) AS first_adj_close
    FROM fact_daily_price
)
SELECT
    ticker,
    trade_date,
    adj_close,
    CASE WHEN prev_adj_close > 0 THEN (adj_close - prev_adj_close) / prev_adj_close END AS daily_return,
    CASE WHEN prev_adj_close > 0 THEN LN(adj_close / prev_adj_close) END AS log_return,
    (adj_close / first_adj_close) - 1.0 AS cumulative_return
FROM lagged;

-- View 2: 20-Day, 50-Day, and 200-Day Simple Moving Averages
CREATE VIEW vw_moving_averages AS
SELECT
    ticker,
    trade_date,
    adj_close,
    AVG(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) AS sma_20,
    AVG(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 49 PRECEDING AND CURRENT ROW) AS sma_50,
    AVG(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 199 PRECEDING AND CURRENT ROW) AS sma_200
FROM fact_daily_price;

-- View 3: 30-Day Rolling Annualized Volatility
CREATE VIEW vw_volatility_30d AS
WITH stats_30 AS (
    SELECT
        ticker,
        trade_date,
        COUNT(daily_return) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS n_obs,
        AVG(daily_return) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS mean_r,
        AVG(daily_return * daily_return) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) AS mean_r2
    FROM vw_daily_returns
)
SELECT
    ticker,
    trade_date,
    CASE
        WHEN n_obs >= 20 AND (mean_r2 - mean_r * mean_r) > 0
        THEN SQRT(mean_r2 - mean_r * mean_r) * SQRT(252.0)
    END AS ann_vol_30d
FROM stats_30;

-- View 4: Running Peak and Daily Drawdown
CREATE VIEW vw_drawdowns AS
WITH peaks AS (
    SELECT
        ticker,
        trade_date,
        adj_close,
        MAX(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_peak
    FROM fact_daily_price
)
SELECT
    ticker,
    trade_date,
    adj_close,
    running_peak,
    (adj_close - running_peak) / running_peak AS drawdown_pct
FROM peaks;

-- View 5: 60-Day Rolling Correlation with NIFTY 50 Benchmark (^NSEI)
CREATE VIEW vw_rolling_corr_nifty AS
WITH paired AS (
    SELECT
        s.ticker,
        s.trade_date,
        s.daily_return AS r_s,
        m.daily_return AS r_m
    FROM vw_daily_returns s
    JOIN vw_daily_returns m
      ON s.trade_date = m.trade_date
     AND m.ticker = '^NSEI'
    WHERE s.ticker != '^NSEI'
      AND s.daily_return IS NOT NULL
      AND m.daily_return IS NOT NULL
),
roll AS (
    SELECT
        ticker,
        trade_date,
        COUNT(*) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 59 PRECEDING AND CURRENT ROW) AS n_obs,
        AVG(r_s) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 59 PRECEDING AND CURRENT ROW) AS mx,
        AVG(r_m) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 59 PRECEDING AND CURRENT ROW) AS my,
        AVG(r_s * r_m) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 59 PRECEDING AND CURRENT ROW) AS mxy,
        AVG(r_s * r_s) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 59 PRECEDING AND CURRENT ROW) AS mx2,
        AVG(r_m * r_m) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 59 PRECEDING AND CURRENT ROW) AS my2
    FROM paired
)
SELECT
    ticker,
    trade_date,
    CASE
        WHEN n_obs >= 40 AND (mx2 - mx*mx) > 0 AND (my2 - my*my) > 0
        THEN (mxy - mx*my) / (SQRT(mx2 - mx*mx) * SQRT(my2 - my*my))
    END AS corr_60d_nifty
FROM roll;

-- View 6: Sector Monthly Returns & Best/Worst Month Rank
CREATE VIEW vw_sector_monthly_perf AS
WITH monthly AS (
    SELECT
        ds.sector,
        SUBSTR(r.trade_date, 1, 7) AS ym,
        AVG(r.daily_return) * 21.0 AS approx_monthly_return,
        COUNT(DISTINCT r.ticker) AS stock_count
    FROM vw_daily_returns r
    JOIN dim_stock ds ON r.ticker = ds.ticker
    WHERE ds.is_index = 0 AND r.daily_return IS NOT NULL
    GROUP BY ds.sector, SUBSTR(r.trade_date, 1, 7)
)
SELECT
    sector,
    ym,
    stock_count,
    ROUND(approx_monthly_return * 100.0, 2) AS sector_monthly_return_pct,
    RANK() OVER (PARTITION BY sector ORDER BY approx_monthly_return DESC) AS best_month_rank,
    RANK() OVER (PARTITION BY sector ORDER BY approx_monthly_return ASC) AS worst_month_rank
FROM monthly;

-- View 7: 52-Week (252-Trading-Day) High/Low & Distance
CREATE VIEW vw_52w_high_low AS
WITH w52 AS (
    SELECT
        ticker,
        trade_date,
        adj_close,
        MAX(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 251 PRECEDING AND CURRENT ROW) AS high_52w,
        MIN(adj_close) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 251 PRECEDING AND CURRENT ROW) AS low_52w
    FROM fact_daily_price
)
SELECT
    ticker,
    trade_date,
    adj_close,
    high_52w,
    low_52w,
    (adj_close - high_52w) / high_52w AS pct_from_52w_high
FROM w52;

-- View 8: Volume Z-Score vs 20-Day Rolling Average
CREATE VIEW vw_volume_zscore AS
WITH v20 AS (
    SELECT
        ticker,
        trade_date,
        volume,
        AVG(CAST(volume AS REAL)) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) AS mean_v20,
        AVG(CAST(volume AS REAL) * CAST(volume AS REAL)) OVER (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) AS mean_v20_sq
    FROM fact_daily_price
)
SELECT
    ticker,
    trade_date,
    volume,
    mean_v20,
    CASE
        WHEN (mean_v20_sq - mean_v20 * mean_v20) > 0
        THEN (volume - mean_v20) / SQRT(mean_v20_sq - mean_v20 * mean_v20)
    END AS volume_zscore_20d
FROM v20;
