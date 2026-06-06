"""Quantitative risk, VaR/CVaR, Markowitz OOS optimization, and SMA backtest for NSE warehouse."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "nse_market.db"
OUTPUTS_DIR = ROOT / "outputs"
RISK_FREE_ANNUAL = 0.068
TRADING_DAYS = 252


def load_returns_matrix(db_path: Path = DB_PATH) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """Load pivoted daily returns for 40 stocks, ^NSEI benchmark returns, and stock metadata."""
    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql(
            "SELECT r.ticker, s.sector, s.is_index, r.trade_date, r.adj_close, r.daily_return "
            "FROM vw_daily_returns r JOIN dim_stock s ON r.ticker = s.ticker ORDER BY r.trade_date",
            conn,
        )
        meta = pd.read_sql("SELECT ticker, sector, is_index FROM dim_stock", conn)
    finally:
        conn.close()

    ret_wide = df.pivot(index="trade_date", columns="ticker", values="daily_return").sort_index()
    bench = ret_wide["^NSEI"].dropna()
    stocks = ret_wide.drop(columns=["^NSEI"]).dropna(how="all")
    return stocks, bench, meta


def compute_stock_risk_metrics(
    stocks: pd.DataFrame,
    bench: pd.Series,
    meta: pd.DataFrame,
    rf_annual: float = RISK_FREE_ANNUAL,
) -> pd.DataFrame:
    """Compute annualized return, volatility, Sharpe, Sortino, max drawdown, and CAPM Beta/Alpha."""
    sector_map = dict(zip(meta["ticker"], meta["sector"]))
    rf_daily = rf_annual / TRADING_DAYS
    rows = []

    for tk in stocks.columns:
        pair = pd.concat([stocks[tk], bench], axis=1, keys=["stk", "mkt"]).dropna()
        r = pair["stk"]
        m = pair["mkt"]
        n = len(r)
        if n < 60:
            continue

        ann_ret = float((1.0 + r).prod() ** (TRADING_DAYS / n) - 1.0)
        ann_vol = float(r.std(ddof=1) * np.sqrt(TRADING_DAYS))
        excess = r - rf_daily
        sharpe = float((excess.mean() / r.std(ddof=1)) * np.sqrt(TRADING_DAYS)) if r.std(ddof=1) > 0 else 0.0
        downside = r[r < rf_daily] - rf_daily
        downside_std = float(np.sqrt(np.mean(downside ** 2))) * np.sqrt(TRADING_DAYS) if len(downside) > 0 else 0.0
        sortino = float((ann_ret - rf_annual) / downside_std) if downside_std > 0 else 0.0

        wealth = (1.0 + r).cumprod()
        mdd = float((wealth / wealth.cummax() - 1.0).min())

        slope, intercept, r_val, _, std_err = stats.linregress(m.to_numpy(), r.to_numpy())
        beta = float(slope)
        beta_ci_low = beta - 1.96 * float(std_err)
        beta_ci_high = beta + 1.96 * float(std_err)
        alpha_ann = float((intercept - rf_daily * (1.0 - beta)) * TRADING_DAYS)

        rows.append(
            {
                "ticker": tk,
                "sector": sector_map.get(tk, "Other"),
                "ann_return_pct": round(ann_ret * 100.0, 2),
                "ann_vol_pct": round(ann_vol * 100.0, 2),
                "sharpe_ratio": round(sharpe, 3),
                "sortino_ratio": round(sortino, 3),
                "max_drawdown_pct": round(mdd * 100.0, 2),
                "beta": round(beta, 3),
                "beta_ci_95_low": round(beta_ci_low, 3),
                "beta_ci_95_high": round(beta_ci_high, 3),
                "alpha_ann_pct": round(alpha_ann * 100.0, 2),
                "r_squared": round(float(r_val ** 2), 3),
            }
        )
    return pd.DataFrame(rows).sort_values("sharpe_ratio", ascending=False).reset_index(drop=True)


def compute_var_cvar(port_returns: pd.Series) -> pd.DataFrame:
    """Compute 95% and 99% Historical and Parametric Normal 1-day VaR/CVaR and exceedances."""
    r = port_returns.dropna().to_numpy(dtype=float)
    mu = float(np.mean(r))
    sigma = float(np.std(r, ddof=1))
    rows = []

    for conf in (0.95, 0.99):
        alpha = 1.0 - conf
        hist_var = float(np.quantile(r, alpha))
        hist_cvar = float(r[r <= hist_var].mean())
        z = float(stats.norm.ppf(alpha))
        param_var = mu + z * sigma
        param_cvar = mu - sigma * float(stats.norm.pdf(z) / alpha)

        rows.append(
            {
                "confidence_level": f"{int(conf * 100)}%",
                "hist_var_1d_pct": round(hist_var * 100.0, 3),
                "hist_cvar_1d_pct": round(hist_cvar * 100.0, 3),
                "param_var_1d_pct": round(param_var * 100.0, 3),
                "param_cvar_1d_pct": round(param_cvar * 100.0, 3),
                "expected_exceedance_pct": round(alpha * 100.0, 2),
                "actual_hist_exceedance_pct": round(float(np.mean(r <= hist_var) * 100.0), 2),
                "actual_param_exceedance_pct": round(float(np.mean(r <= param_var) * 100.0), 2),
            }
        )
    return pd.DataFrame(rows)


def optimize_markowitz_weights(
    train_returns: pd.DataFrame,
    objective: str = "min_var",
    max_weight: float = 0.10,
    rf_annual: float = RISK_FREE_ANNUAL,
) -> np.ndarray:
    """Solve long-only capped portfolio optimization (min_var or max_sharpe)."""
    mu = train_returns.mean().to_numpy() * TRADING_DAYS
    cov = train_returns.cov().to_numpy() * TRADING_DAYS
    n = len(mu)
    w0 = np.full(n, 1.0 / n)
    bounds = [(0.0, max_weight)] * n
    cons = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]

    if objective == "min_var":
        fn = lambda w: float(w @ cov @ w)
    elif objective == "max_sharpe":
        fn = lambda w: -float((w @ mu - rf_annual) / np.sqrt(max(float(w @ cov @ w), 1e-12)))
    else:
        raise ValueError(f"Unknown objective: {objective}")

    res = optimize.minimize(fn, w0, method="SLSQP", bounds=bounds, constraints=cons)
    w = np.clip(res.x, 0.0, max_weight)
    return w / w.sum()


def evaluate_oos_portfolios(stocks: pd.DataFrame, bench: pd.Series, train_frac: float = 0.60) -> pd.DataFrame:
    """Train Markowitz weights on first 3Y (60%) and evaluate out-of-sample on final 2Y (40%)."""
    aligned = stocks.dropna(axis=1).loc[bench.index].dropna()
    cut = int(len(aligned) * train_frac)
    tr, te = aligned.iloc[:cut], aligned.iloc[cut:]
    te_bench = bench.loc[te.index]

    n = aligned.shape[1]
    strategies = {
        "Equal-Weight (40 Stocks)": te.to_numpy() @ np.full(n, 1.0 / n),
        "Min-Variance (10% Cap)": te.to_numpy() @ optimize_markowitz_weights(tr, "min_var"),
        "Max-Sharpe (10% Cap)": te.to_numpy() @ optimize_markowitz_weights(tr, "max_sharpe"),
        "NIFTY 50 Benchmark (^NSEI)": te_bench.to_numpy(),
    }

    rows = []
    rf_daily = RISK_FREE_ANNUAL / TRADING_DAYS
    for name, r in strategies.items():
        s = pd.Series(r)
        wealth = (1.0 + s).cumprod()
        tot = float(wealth.iloc[-1] - 1.0)
        ann = float(wealth.iloc[-1] ** (TRADING_DAYS / len(s)) - 1.0)
        vol = float(s.std(ddof=1) * np.sqrt(TRADING_DAYS))
        sharpe = float(((s.mean() - rf_daily) / s.std(ddof=1)) * np.sqrt(TRADING_DAYS)) if s.std(ddof=1) > 0 else 0.0
        mdd = float((wealth / wealth.cummax() - 1.0).min())
        rows.append(
            {
                "strategy": name,
                "oos_total_return_pct": round(tot * 100.0, 2),
                "oos_ann_return_pct": round(ann * 100.0, 2),
                "oos_ann_vol_pct": round(vol * 100.0, 2),
                "oos_sharpe": round(sharpe, 3),
                "oos_max_drawdown_pct": round(mdd * 100.0, 2),
            }
        )
    return pd.DataFrame(rows)


def backtest_sma_crossover(
    db_path: Path = DB_PATH,
    ticker: str = "^NSEI",
    cost_bps: float = 10.0,
) -> pd.DataFrame:
    """Run a 1-day-lagged 50/200 SMA crossover backtest with transaction costs."""
    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql(
            "SELECT m.trade_date, m.adj_close, m.sma_50, m.sma_200, r.daily_return "
            "FROM vw_moving_averages m JOIN vw_daily_returns r "
            "ON m.ticker = r.ticker AND m.trade_date = r.trade_date "
            "WHERE m.ticker = ? ORDER BY m.trade_date",
            conn,
            params=(ticker,),
        )
    finally:
        conn.close()

    df = df.dropna(subset=["daily_return"]).iloc[200:].reset_index(drop=True)
    # 1-day execution lag prevents look-ahead bias
    raw_sig = (df["sma_50"] > df["sma_200"]).astype(float)
    pos = raw_sig.shift(1).fillna(0.0)
    trades = pos.diff().abs().fillna(pos.iloc[0])
    net_ret = pos * df["daily_return"] - trades * (cost_bps / 10000.0)

    rf_daily = RISK_FREE_ANNUAL / TRADING_DAYS
    rows = []
    for name, r, t_cnt, tim in [
        ("NIFTY 50 Buy & Hold", df["daily_return"], 1, 100.0),
        ("50/200 SMA Crossover (1d Lag, 10 bps)", net_ret, int((trades > 0).sum()), float(pos.mean() * 100.0)),
    ]:
        wealth = (1.0 + r).cumprod()
        tot = float(wealth.iloc[-1] - 1.0)
        ann = float(wealth.iloc[-1] ** (TRADING_DAYS / len(r)) - 1.0)
        vol = float(r.std(ddof=1) * np.sqrt(TRADING_DAYS))
        sharpe = float(((r.mean() - rf_daily) / r.std(ddof=1)) * np.sqrt(TRADING_DAYS)) if r.std(ddof=1) > 0 else 0.0
        mdd = float((wealth / wealth.cummax() - 1.0).min())
        rows.append(
            {
                "strategy": name,
                "oos_total_return_pct": round(tot * 100.0, 2),
                "oos_ann_return_pct": round(ann * 100.0, 2),
                "oos_ann_vol_pct": round(vol * 100.0, 2),
                "oos_sharpe": round(sharpe, 3),
                "oos_max_drawdown_pct": round(mdd * 100.0, 2),
                "trades_executed": t_cnt,
                "time_in_market_pct": round(tim, 1),
            }
        )
    return pd.DataFrame(rows)


def run_quant_suite(db_path: Path = DB_PATH, outputs_dir: Path = OUTPUTS_DIR) -> dict:
    """Compute and export all 4 quant tables and summary_metrics.json from nse_market.db."""
    outputs_dir.mkdir(parents=True, exist_ok=True)
    stocks, bench, meta = load_returns_matrix(db_path)

    risk_df = compute_stock_risk_metrics(stocks, bench, meta)
    eq_port = stocks.mean(axis=1)
    var_df = compute_var_cvar(eq_port)
    oos_df = evaluate_oos_portfolios(stocks, bench)
    ma_df = backtest_sma_crossover(db_path)

    risk_df.to_csv(outputs_dir / "01_stock_risk_metrics.csv", index=False)
    var_df.to_csv(outputs_dir / "02_var_cvar_backtest.csv", index=False)
    oos_df.to_csv(outputs_dir / "03_portfolio_oos_performance.csv", index=False)
    ma_df.to_csv(outputs_dir / "04_ma_crossover_backtest.csv", index=False)

    corr = stocks.dropna(axis=1).corr().to_numpy()
    eigvals = np.sort(np.linalg.eigvalsh(corr))[::-1]
    pc1 = float(eigvals[0] / eigvals.sum() * 100.0)
    pc3 = float(eigvals[:3].sum() / eigvals.sum() * 100.0)

    conn = sqlite3.connect(db_path)
    total_rows, min_dt, max_dt = conn.execute(
        "SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM fact_daily_price"
    ).fetchone()
    conn.close()

    summary = {
        "total_fact_rows": int(total_rows),
        "date_range": [min_dt, max_dt],
        "stock_count": int(stocks.shape[1]),
        "top_sharpe_stock": risk_df.iloc[0].to_dict(),
        "var_cvar": var_df.to_dict(orient="records"),
        "pca_pc1_var_pct": round(pc1, 2),
        "pca_pc3_cum_pct": round(pc3, 2),
        "oos_portfolios": oos_df.to_dict(orient="records"),
        "ma_backtest": ma_df.to_dict(orient="records"),
    }
    (outputs_dir / "summary_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
