"""Automated Data Quality, SQL-vs-Pandas parity, and quantitative analytics tests."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "nse_market.db"
sys.path.insert(0, str(ROOT / "src"))

from data_quality import run_dq_checks  # noqa: E402
from quant_analytics import (  # noqa: E402
    backtest_sma_crossover,
    compute_var_cvar,
    optimize_markowitz_weights,
)


def test_warehouse_dq_and_sql_pandas_parity():
    dq = run_dq_checks(db_path=DB, log_to_db=False)
    assert len(dq) >= 5
    assert (dq["status"] == "PASS").all()

    conn = sqlite3.connect(DB)
    try:
        n_stocks = conn.execute("SELECT COUNT(*) FROM dim_stock WHERE is_index = 0").fetchone()[0]
        n_idx = conn.execute("SELECT COUNT(*) FROM dim_stock WHERE is_index = 1").fetchone()[0]
        assert n_stocks == 40
        assert n_idx == 1

        sql_df = pd.read_sql(
            "SELECT r.trade_date, r.adj_close, r.daily_return, m.sma_20 "
            "FROM vw_daily_returns r JOIN vw_moving_averages m "
            "ON r.ticker = m.ticker AND r.trade_date = m.trade_date "
            "WHERE r.ticker = 'RELIANCE.NS' ORDER BY r.trade_date",
            conn,
        )
    finally:
        conn.close()

    pd_ret = sql_df["adj_close"].pct_change()
    pd_sma20 = sql_df["adj_close"].rolling(20, min_periods=1).mean()
    assert (sql_df["daily_return"] - pd_ret).abs().max() < 1e-9
    assert (sql_df["sma_20"] - pd_sma20).abs().max() < 1e-6


def test_quant_analytics_invariants():
    rng = np.random.default_rng(42)
    synth_port = pd.Series(rng.normal(0.0005, 0.012, size=500))
    var_df = compute_var_cvar(synth_port)
    assert len(var_df) == 2
    assert (var_df["hist_cvar_1d_pct"] <= var_df["hist_var_1d_pct"]).all()
    assert (var_df["param_cvar_1d_pct"] <= var_df["param_var_1d_pct"]).all()

    synth_stocks = pd.DataFrame(rng.normal(0.0004, 0.015, size=(200, 15)))
    w_min = optimize_markowitz_weights(synth_stocks, objective="min_var", max_weight=0.15)
    w_max = optimize_markowitz_weights(synth_stocks, objective="max_sharpe", max_weight=0.15)
    assert abs(w_min.sum() - 1.0) < 1e-6
    assert abs(w_max.sum() - 1.0) < 1e-6
    assert (w_min <= 0.15 + 1e-6).all() and (w_min >= -1e-9).all()

    ma_df = backtest_sma_crossover(db_path=DB)
    assert len(ma_df) == 2
    assert ma_df["trades_executed"].iloc[1] > 1
