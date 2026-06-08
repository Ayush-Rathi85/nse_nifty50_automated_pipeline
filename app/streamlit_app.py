"""NSE NIFTY-40 Quantitative Analytics & Risk Dashboard (4-Page Streamlit App)."""

import sqlite3
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="NSE Equity Quant Pipeline", layout="wide")
ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "nse_market.db"


@st.cache_data
def load_tables():
    conn = sqlite3.connect(DB)
    try:
        dq = pd.read_sql("SELECT * FROM dq_log", conn)
        sec = pd.read_sql("SELECT * FROM vw_sector_monthly_perf", conn)
    finally:
        conn.close()
    risk = pd.read_csv(ROOT / "outputs" / "01_stock_risk_metrics.csv")
    var = pd.read_csv(ROOT / "outputs" / "02_var_cvar_backtest.csv")
    oos = pd.read_csv(ROOT / "outputs" / "03_portfolio_oos_performance.csv")
    ma = pd.read_csv(ROOT / "outputs" / "04_ma_crossover_backtest.csv")
    return dq, sec, risk, var, oos, ma


dq, sec, risk, var, oos, ma = load_tables()

all_pass = (dq["status"] == "PASS").all()
st.sidebar.title("NSE Quant Pipeline")
st.sidebar.success("Warehouse DQ Gate: ALL PASS" if all_pass else "Warehouse DQ Gate: CHECK REQUIRED")
page = st.sidebar.radio(
    "Navigate",
    ["1. Market Overview", "2. Stock Explorer", "3. Risk & Tail VaR/CVaR", "4. Portfolio & MA Backtest"],
)
st.sidebar.caption("Educational quantitative analytics project only; not investment advice.")

if page == "1. Market Overview":
    st.title("NSE Equity Market Overview (40 NIFTY-50 Constituents + ^NSEI)")
    st.dataframe(risk.head(15), use_container_width=True)
    st.subheader("Sector Monthly Return Trend")
    st.plotly_chart(
        px.line(
            sec.sort_values(["sector", "ym"]),
            x="ym",
            y="sector_monthly_return_pct",
            color="sector",
            title="Average Monthly Return (%) by Sector",
        ),
        use_container_width=True,
    )
    st.subheader("Automated Data Quality Log (`dq_log`)")
    st.dataframe(dq, use_container_width=True)

elif page == "2. Stock Explorer":
    st.title("Single-Stock Risk & Moving Average Explorer")
    tk = st.selectbox("Select Ticker", sorted(risk["ticker"].unique()))
    conn = sqlite3.connect(DB)
    try:
        px_df = pd.read_sql(
            "SELECT trade_date, adj_close, sma_20, sma_50, sma_200 "
            "FROM vw_moving_averages WHERE ticker = ? ORDER BY trade_date",
            conn,
            params=(tk,),
        )
    finally:
        conn.close()
    st.plotly_chart(
        px.line(px_df, x="trade_date", y=["adj_close", "sma_50", "sma_200"], title=f"{tk} Price & 50/200-Day Moving Averages"),
        use_container_width=True,
    )

elif page == "3. Risk & Tail VaR/CVaR":
    st.title("CAPM Risk-Return & 1-Day Tail Risk (VaR / CVaR)")
    st.plotly_chart(
        px.scatter(
            risk,
            x="ann_vol_pct",
            y="ann_return_pct",
            color="sector",
            hover_name="ticker",
            title="Annualized Return vs. Volatility (40 Stocks)",
        ),
        use_container_width=True,
    )
    st.dataframe(var, use_container_width=True)

else:
    st.title("Out-of-Sample Portfolio Optimization & 50/200 SMA Backtest")
    st.subheader("2-Year Out-of-Sample Portfolio Performance (Trained on Years 1–3, 10% Stock Cap)")
    st.dataframe(oos, use_container_width=True)
    st.subheader("NIFTY 50 50/200-Day SMA Crossover Backtest (1-Day Lag, 10 bps Cost)")
    st.dataframe(ma, use_container_width=True)
