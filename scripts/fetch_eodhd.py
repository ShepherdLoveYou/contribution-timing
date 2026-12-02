"""Fetch the Tier-2 panel from EODHD.

The vendor licence forbids redistributing the prices, so this script is the
only way the full universe reaches a fresh clone: the user supplies their own
token and the files land in a git-ignored directory.

    EODHD_TOKEN=xxxx python scripts/fetch_eodhd.py
    EODHD_TOKEN=xxxx python scripts/fetch_eodhd.py --only GSPC N225.INDX
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

START, END = "1950-01-01", "2026-12-01"

# symbol -> (de-duplication key, kind)
#
# The key is the unit that may appear at most once in a cross-section. A
# national index and its country ETF share a key, so the longer history wins
# and the pair is never double-counted. US sector ETFs get their own key:
# they are distinct exposures, not duplicates of the S&P 500.
UNIVERSE: dict[str, tuple[str, str]] = {
    # national indices
    "GSPC.INDX": ("US", "index"),
    "DJI.INDX": ("US", "index"),
    "IXIC.INDX": ("US", "index"),
    "N225.INDX": ("JP", "index"),
    "GDAXI.INDX": ("DE", "index"),
    "AXJO.INDX": ("AU", "index"),
    "GSPTSE.INDX": ("CA", "index"),
    "HSI.INDX": ("HK", "index"),
    "STOXX50E.INDX": ("EU", "index"),
    "FCHI.INDX": ("FR", "index"),
    "NSEI.INDX": ("IN", "index"),
    "BSESN.INDX": ("IN", "index"),
    "KS11.INDX": ("KR", "index"),
    "TWII.INDX": ("TW", "index"),
    "MXX.INDX": ("MX", "index"),
    "BVSP.INDX": ("BR", "index"),
    # country ETFs — same key as their index, so they lose the de-dup
    "EWJ.US": ("JP", "etf"),
    "EWU.US": ("UK", "etf"),
    "EWA.US": ("AU", "etf"),
    "EWG.US": ("DE", "etf"),
    "EWC.US": ("CA", "etf"),
    "EWH.US": ("HK", "etf"),
    "EWW.US": ("MX", "etf"),
    "EWT.US": ("TW", "etf"),
    "EWY.US": ("KR", "etf"),
    "EWZ.US": ("BR", "etf"),
    "EEM.US": ("EM", "etf"),
    "EFA.US": ("EAFE", "etf"),
    "VGK.US": ("EU", "etf"),
    "ILF.US": ("LATAM", "etf"),
    "EPP.US": ("PACIFIC", "etf"),
    "FXI.US": ("CN", "etf"),
    "SPY.US": ("US", "etf"),
    "QQQ.US": ("US", "etf"),
    "DIA.US": ("US", "etf"),
    "IWM.US": ("US", "etf"),
    # US sector ETFs — one key each
    "XLB.US": ("US-XLB", "etf"),
    "XLC.US": ("US-XLC", "etf"),
    "XLE.US": ("US-XLE", "etf"),
    "XLF.US": ("US-XLF", "etf"),
    "XLI.US": ("US-XLI", "etf"),
    "XLK.US": ("US-XLK", "etf"),
    "XLP.US": ("US-XLP", "etf"),
    "XLRE.US": ("US-XLRE", "etf"),
    "XLU.US": ("US-XLU", "etf"),
    "XLV.US": ("US-XLV", "etf"),
    "XLY.US": ("US-XLY", "etf"),
    "SMH.US": ("US-SMH", "etf"),
    "SOXX.US": ("US-SOXX", "etf"),
    "XSD.US": ("US-XSD", "etf"),
    "IGV.US": ("US-IGV", "etf"),
    "FDN.US": ("US-FDN", "etf"),
    "VGT.US": ("US-VGT", "etf"),
    "XBI.US": ("US-XBI", "etf"),
    "IBB.US": ("US-IBB", "etf"),
    "XPH.US": ("US-XPH", "etf"),
    "IHI.US": ("US-IHI", "etf"),
    "KRE.US": ("US-KRE", "etf"),
    "KBE.US": ("US-KBE", "etf"),
    "KCE.US": ("US-KCE", "etf"),
    "IAI.US": ("US-IAI", "etf"),
    "XOP.US": ("US-XOP", "etf"),
    "OIH.US": ("US-OIH", "etf"),
    "IEO.US": ("US-IEO", "etf"),
    "ITA.US": ("US-ITA", "etf"),
    "PPA.US": ("US-PPA", "etf"),
    "IYT.US": ("US-IYT", "etf"),
    "XRT.US": ("US-XRT", "etf"),
    "XHB.US": ("US-XHB", "etf"),
    "GDX.US": ("US-GDX", "etf"),
    "XME.US": ("US-XME", "etf"),
    "IYR.US": ("US-IYR", "etf"),
}

BASE = "https://eodhd.com/api/eod"


def fetch(session: requests.Session, token: str, sym: str) -> dict | None:
    params = {
        "from": START,
        "to": END,
        "period": "d",
        "fmt": "json",
        "api_token": token,
    }
    for attempt in range(4):
        try:
            r = session.get(f"{BASE}/{sym}", params=params, timeout=90)
            if r.status_code == 200:
                rows = r.json()
                if not isinstance(rows, list) or len(rows) < 300:
                    return None
                dates, close, adj = [], [], []
                for row in rows:
                    c = row.get("close")
                    if not c or c <= 0:
                        continue
                    dates.append(row["date"])
                    close.append(float(c))
                    adj.append(float(row["adjusted_close"]) if row.get("adjusted_close") else None)
                market, kind = UNIVERSE[sym]
                return {
                    "symbol": sym.split(".")[0],
                    "market": market,
                    "kind": kind,
                    "dates": dates,
                    "close": close,
                    "adjusted_close": adj if any(adj) else None,
                }
            if r.status_code in (429, 500, 502, 503):
                time.sleep(2 + 2 * attempt)
                continue
            return None
        except Exception:
            time.sleep(2)
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/eodhd")
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args(argv)

    token = os.environ.get("EODHD_TOKEN")
    if not token:
        print("EODHD_TOKEN is not set. Get a key at eodhd.com and export it.", file=sys.stderr)
        return 2

    os.makedirs(args.out, exist_ok=True)
    symbols = args.only or list(UNIVERSE)
    unknown = [s for s in symbols if s not in UNIVERSE]
    if unknown:
        print(f"unknown symbols: {unknown}", file=sys.stderr)
        return 2

    ok = 0
    with requests.Session() as session, ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch, session, token, s): s for s in symbols}
        for fut in as_completed(futures):
            sym = futures[fut]
            data = fut.result()
            if data is None:
                print(f"FAIL {sym}")
                continue
            with open(os.path.join(args.out, f"{data['symbol']}.json"), "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            print(f"OK   {sym:16s} {len(data['dates']):6d}  {data['dates'][0]} ~ {data['dates'][-1]}")
            ok += 1

    print(f"\n{ok}/{len(symbols)} written to {args.out}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
