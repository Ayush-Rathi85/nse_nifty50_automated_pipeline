"""Orchestrate NSE warehouse ingestion, DQ gates, and quantitative analytics."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

SRC_DIR = Path(__file__).resolve().parent
ROOT = SRC_DIR.parent
sys.path.insert(0, str(SRC_DIR))

from data_quality import run_dq_checks  # noqa: E402
from ingest_nse_data import ensure_schema_and_views, ingest_from_raw  # noqa: E402
from quant_analytics import run_quant_suite  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="NSE NIFTY-50 Warehouse & Quant Pipeline")
    parser.add_argument("--ingest", action="store_true", help="Rebuild warehouse from data/raw/*.json before running DQ and quant analytics")
    parser.add_argument("--offline", action="store_true", help="Run DQ checks and quant analytics against existing data/nse_market.db")
    args = parser.parse_args()

    db_path = ROOT / "data" / "nse_market.db"
    if args.ingest:
        rows = ingest_from_raw(db_path=db_path)
        print(f"Ingested {rows} staging rows into {db_path.name}.")
    else:
        import sqlite3
        conn = sqlite3.connect(db_path)
        ensure_schema_and_views(conn)
        conn.close()

    dq = run_dq_checks(db_path=db_path, log_to_db=True)
    print(dq[["check_name", "status", "rows_checked", "failed_rows"]].to_string(index=False))
    if not (dq["status"] == "PASS").all():
        raise RuntimeError("Data quality gate failed!")

    summary = run_quant_suite(db_path=db_path, outputs_dir=ROOT / "outputs")
    print(f"Exported quant outputs for {summary['stock_count']} stocks ({summary['total_fact_rows']} rows).")


if __name__ == "__main__":
    main()
