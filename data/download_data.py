"""Fetch 5-year daily OHLCV for 40 NIFTY-50 constituents + ^NSEI via Yahoo Finance Chart API."""

from __future__ import annotations

import json
from pathlib import Path
import time
import urllib.request

RAW_DIR = Path(__file__).resolve().parent / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

UNIVERSE: dict[str, tuple[str, int]] = {
    "^NSEI": ("Index", 1),
    "APOLLOHOSP.NS": ("Pharma", 0),
    "ASIANPAINT.NS": ("Consumer", 0),
    "AXISBANK.NS": ("Banking", 0),
    "BAJAJ-AUTO.NS": ("Auto", 0),
    "BAJAJFINSV.NS": ("Financials", 0),
    "BAJFINANCE.NS": ("Financials", 0),
    "BHARTIARTL.NS": ("Telecom", 0),
    "BRITANNIA.NS": ("FMCG", 0),
    "CIPLA.NS": ("Pharma", 0),
    "COALINDIA.NS": ("Energy", 0),
    "DRREDDY.NS": ("Pharma", 0),
    "EICHERMOT.NS": ("Auto", 0),
    "HCLTECH.NS": ("IT", 0),
    "HDFCBANK.NS": ("Banking", 0),
    "HINDALCO.NS": ("Metals", 0),
    "HINDUNILVR.NS": ("FMCG", 0),
    "ICICIBANK.NS": ("Banking", 0),
    "INDUSINDBK.NS": ("Banking", 0),
    "INFY.NS": ("IT", 0),
    "ITC.NS": ("FMCG", 0),
    "JSWSTEEL.NS": ("Metals", 0),
    "KOTAKBANK.NS": ("Banking", 0),
    "LT.NS": ("Infrastructure", 0),
    "M&M.NS": ("Auto", 0),
    "MARUTI.NS": ("Auto", 0),
    "NESTLEIND.NS": ("FMCG", 0),
    "NTPC.NS": ("Energy", 0),
    "ONGC.NS": ("Energy", 0),
    "POWERGRID.NS": ("Energy", 0),
    "RELIANCE.NS": ("Energy", 0),
    "SBILIFE.NS": ("Financials", 0),
    "SBIN.NS": ("Banking", 0),
    "SUNPHARMA.NS": ("Pharma", 0),
    "TATACONSUM.NS": ("FMCG", 0),
    "TATASTEEL.NS": ("Metals", 0),
    "TCS.NS": ("IT", 0),
    "TECHM.NS": ("IT", 0),
    "TITAN.NS": ("Consumer", 0),
    "ULTRACEMCO.NS": ("Materials", 0),
    "WIPRO.NS": ("IT", 0),
}


def fetch_symbol(symbol: str, range_str: str = "5y") -> dict:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_str}&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_all(range_str: str = "5y") -> list[str]:
    saved = []
    for sym in UNIVERSE:
        safe = sym.replace("^", "IDX_").replace(".", "_")
        dest = RAW_DIR / f"{safe}.json"
        if not dest.exists():
            try:
                payload = fetch_symbol(sym, range_str=range_str)
                dest.write_text(json.dumps(payload), encoding="utf-8")
                saved.append(sym)
                time.sleep(0.15)
            except Exception as exc:
                print(f"Warning: failed to fetch {sym}: {exc}")
        else:
            saved.append(sym)
    print(f"Yahoo Finance JSON payloads ready for {len(saved)}/{len(UNIVERSE)} symbols in {RAW_DIR}")
    return saved


if __name__ == "__main__":
    download_all()
