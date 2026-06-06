"""Warehouse ingestion for the 3-layer NSE SQLite star schema."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "nse_market.db"
RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"

sys.path.insert(0, str(ROOT / "data"))
from download_data import UNIVERSE  # noqa: E402


def _parse_yahoo_json(symbol: str, sector: str, payload: dict) -> pd.DataFrame:
    result = payload["chart"]["result"][0]
    timestamps = result.get("timestamp", [])
    quote = result["indicators"]["quote"][0]
    adj = result["indicators"].get("adjclose", [{}])[0].get("adjclose", quote["close"])
    dates = pd.to_datetime(timestamps, unit="s", utc=True).tz_convert("Asia/Kolkata").strftime("%Y-%m-%d")
    df = pd.DataFrame(
        {
            "ticker": symbol,
            "sector": sector,
            "trade_date": dates,
            "open": quote["open"],
            "high": quote["high"],
            "low": quote["low"],
            "close": quote["close"],
            "adj_close": adj,
            "volume": quote["volume"],
        }
    )
    return df.dropna(subset=["open", "high", "low", "close", "adj_close"]).copy()


def ensure_schema_and_views(conn: sqlite3.Connection) -> None:
    """Create warehouse tables and analytics views if missing."""
    existing_tables = {
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    if "fact_daily_price" not in existing_tables:
        conn.executescript((SQL_DIR / "01_warehouse_schema.sql").read_text(encoding="utf-8"))
    existing_views = {
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='view'").fetchall()
    }
    if "vw_daily_returns" not in existing_views:
        conn.executescript((SQL_DIR / "02_analytics_views.sql").read_text(encoding="utf-8"))
    conn.commit()


def ingest_from_raw(db_path: Path = DB_PATH, raw_dir: Path = RAW_DIR) -> int:
    """Load downloaded Yahoo Finance JSONs into raw -> staging -> star schema."""
    frames = []
    for sym, (sector, _) in UNIVERSE.items():
        safe = sym.replace("^", "IDX_").replace(".", "_")
        path = raw_dir / f"{safe}.json"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            frames.append(_parse_yahoo_json(sym, sector, payload))

    if not frames:
        raise FileNotFoundError(f"No raw JSON files found in {raw_dir}. Run `python data/download_data.py` first.")

    raw_df = pd.concat(frames, ignore_index=True)
    raw_df["volume"] = raw_df["volume"].fillna(0).astype(int)

    stg_df = (
        raw_df.sort_values(["ticker", "trade_date"])
        .drop_duplicates(subset=["ticker", "trade_date"], keep="last")
        .copy()
    )
    stg_df = stg_df[stg_df["high"] >= stg_df["low"]]

    dim_stock = pd.DataFrame(
        [{"ticker": t, "sector": s, "is_index": idx} for t, (s, idx) in UNIVERSE.items()]
    )
    dt = pd.to_datetime(stg_df["trade_date"].unique())
    dim_date = pd.DataFrame(
        {
            "trade_date": dt.strftime("%Y-%m-%d"),
            "year": dt.year,
            "quarter": dt.quarter,
            "month": dt.month,
            "day_of_week": dt.dayofweek,
        }
    ).sort_values("trade_date")

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript((SQL_DIR / "01_warehouse_schema.sql").read_text(encoding="utf-8"))
        raw_df.to_sql("raw_prices", conn, if_exists="append", index=False)
        stg_cols = ["ticker", "trade_date", "open", "high", "low", "close", "adj_close", "volume"]
        stg_df[stg_cols].to_sql("stg_prices", conn, if_exists="append", index=False)
        dim_stock.to_sql("dim_stock", conn, if_exists="append", index=False)
        dim_date.to_sql("dim_date", conn, if_exists="append", index=False)
        stg_df[stg_cols].to_sql("fact_daily_price", conn, if_exists="append", index=False)
        conn.executescript((SQL_DIR / "02_analytics_views.sql").read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()
    return len(stg_df)
