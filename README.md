# NSE Equity SQL Warehouse, Risk Analytics & Portfolio Backtesting

**Author:** Ayush Rathi | M.Sc. Data Science, MAHE | [GitHub](https://github.com/Ayush-Rathi85) | [LinkedIn](https://linkedin.com/in/ayush-rathi04)

An automated 3-layer SQLite market data warehouse (`data/nse_market.db`, 17.8 MB, tracked locally for immediate offline exploration) and quantitative analytics suite covering the 40 NIFTY-50 constituents with complete 5-year history plus the `^NSEI` benchmark index (50,675 daily rows, 2021-12-02 to 2026-12-02).

*Disclaimer: Educational quantitative analytics project only; not investment or financial advice.*

## Repository Contents

- `sql/01_warehouse_schema.sql` & `sql/02_analytics_views.sql` — 3-layer star schema (`raw_prices`, `stg_prices`, `dim_stock`, `dim_date`, `fact_daily_price`, `dq_log`) and 8 analytical SQL views (`vw_daily_returns`, `vw_moving_averages`, `vw_volatility_30d`, `vw_drawdowns`, `vw_rolling_corr_nifty`, `vw_sector_monthly_perf`, `vw_52w_high_low`, `vw_volume_zscore`).
- `src/ingest_nse_data.py`, `src/data_quality.py`, `src/quant_analytics.py`, `src/run_pipeline.py` — Ingestion, 5-gate DQ checks (`< 1e-9` SQL-vs-pandas return parity), CAPM/Sharpe/Sortino risk metrics, VaR/CVaR, Markowitz optimization, and 1-day-lagged SMA backtesting.
- `app/streamlit_app.py` — 4-page interactive Streamlit dashboard.
- `notebooks/01_risk_portfolio_backtest.ipynb` — Executed quantitative risk, PCA, and out-of-sample portfolio notebook.
- `.github/workflows/daily_nse_pipeline.yml` — Weekday scheduled GitHub Actions workflow running `src/run_pipeline.py --offline` and `pytest`.
- `docs/` — [Data dictionary](docs/data_dictionary.md) and [KPI definitions](docs/kpi_definitions.md).
- `tests/test_dq.py` — Warehouse DQ, SQL-vs-pandas parity, and quantitative invariant tests.

## Key Results

- **CAPM & Risk-Adjusted Leaders ($R_f = 6.8\%$ Indian 10Y G-Sec):** Top Sharpe constituent is `M&M.NS` (Auto: 34.05% annualized return, 28.04% volatility, Sharpe 0.943, Sortino 1.02, Beta 1.212 with 95% CI `[1.123, 1.302]`, Alpha +23.95%/yr).
- **Tail Risk (VaR / CVaR):** Equal-weight 1-day 99% Historical VaR is -2.092% (CVaR -2.851%, 1.05% actual exceedances vs. 1.00% expected), whereas Parametric Normal VaR (-1.868%) understates tail losses (1.46% exceedances).
- **Factor Structure (PCA):** PC1 explains 29.04% of cross-sectional daily return variance; the top 3 principal components explain 42.82%.
- **Out-of-Sample Portfolio Optimization (3Y Train -> 2Y Test, 10% Cap):** Equal-Weight (40 stocks) returned +13.75% OOS (6.79% ann., -11.62% max drawdown), outperforming `^NSEI` (+5.44%), Max-Sharpe (+4.33%), and Min-Variance (+1.44%, lowest volatility at 11.46%).
- **50/200 SMA Crossover Backtest:** On `^NSEI` with a 1-day execution lag and 10 bps per trade cost, 50/200 SMA crossover returned +19.45% (6 trades, 10.08% vol) vs. +44.46% for Buy & Hold (12.87% vol), lowering volatility while lagging sharp bull recoveries.

![Correlation, PCA and Efficient Frontier](assets/corr_pca_and_frontier.png)

![Out-of-Sample Portfolios and SMA Backtest](assets/oos_and_ma_backtest.png)

## How to Run

```bash
pip install -r requirements.txt
make test
make run
make app
```
