"""Automated Data Quality checks against the NSE 3-layer warehouse."""

from __future__ import annotations

from datetime import datetime, timezone
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "nse_market.db"


def run_dq_checks(db_path: Path = DB_PATH, log_to_db: bool = True) -> pd.DataFrame:
    """Run 5 warehouse data-quality checks and optionally record results in dq_log."""
    conn = sqlite3.connect(db_path)
    run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        total_fact = int(conn.execute("SELECT COUNT(*) FROM fact_daily_price").fetchone()[0])

        null_cnt = int(
            conn.execute(
                "SELECT COUNT(*) FROM fact_daily_price WHERE open IS NULL OR high IS NULL "
                "OR low IS NULL OR close IS NULL OR adj_close IS NULL OR volume IS NULL"
            ).fetchone()[0]
        )
        ohlc_bad = int(
            conn.execute(
                "SELECT COUNT(*) FROM fact_daily_price WHERE high < low OR close <= 0 OR adj_close <= 0"
            ).fetchone()[0]
        )
        dup_cnt = int(
            conn.execute(
                "SELECT COUNT(*) FROM (SELECT ticker, trade_date FROM fact_daily_price "
                "GROUP BY ticker, trade_date HAVING COUNT(*) > 1)"
            ).fetchone()[0]
        )
        univ_cnt = int(conn.execute("SELECT COUNT(*) FROM dim_stock").fetchone()[0])
        univ_fail = 0 if univ_cnt == 41 else abs(41 - univ_cnt)

        sql_ret = pd.read_sql(
            "SELECT trade_date, adj_close, daily_return FROM vw_daily_returns "
            "WHERE ticker = 'RELIANCE.NS' ORDER BY trade_date",
            conn,
        )
        pd_ret = sql_ret["adj_close"].pct_change()
        ret_mismatch = int(((sql_ret["daily_return"] - pd_ret).abs() > 1e-9).sum())

        checks = [
            ("non_null_ohlcv", total_fact, null_cnt, "No NULL OHLCV fields in fact_daily_price"),
            ("ohlc_positive_bounds", total_fact, ohlc_bad, "high >= low and positive close/adj_close"),
            ("unique_ticker_date_pk", total_fact, dup_cnt, "No duplicate (ticker, trade_date) keys"),
            ("universe_40_plus_index", univ_cnt, univ_fail, "40 NIFTY-50 stocks + ^NSEI index present"),
            ("sql_vs_pandas_return_parity", len(sql_ret), ret_mismatch, "vw_daily_returns matches pandas pct_change < 1e-9"),
        ]
        rows = [
            {
                "run_ts": run_ts,
                "check_name": name,
                "status": "PASS" if failed == 0 else "FAIL",
                "rows_checked": checked,
                "failed_rows": failed,
                "notes": note,
            }
            for name, checked, failed, note in checks
        ]
        dq_df = pd.DataFrame(rows)
        if log_to_db:
            conn.execute("DELETE FROM dq_log")
            dq_df.to_sql("dq_log", conn, if_exists="append", index=False)
            conn.commit()
        return dq_df
    finally:
        conn.close()


if __name__ == "__main__":
    print(run_dq_checks().to_string(index=False))
