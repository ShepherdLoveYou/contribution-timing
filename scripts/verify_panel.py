"""Verify what EODHD actually returned for the Tier-2 panel.

For every symbol in the fetch universe, report whether its JSON file is
present and readable, and record the coverage of the returned series. The
audit trail lands in results/tables/t0_fetch.csv.

    python scripts/verify_panel.py --dir data/eodhd --out results/tables/t0_fetch.csv
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

COLUMNS = ["symbol", "status", "first", "last", "rows", "bytes", "error"]


def _empty_row(symbol: str, status: str, error: str) -> dict:
    """A row with no coverage: used for missing or invalid fetch files."""
    return {
        "symbol": symbol,
        "status": status,
        "first": "",
        "last": "",
        "rows": 0,
        "bytes": 0,
        "error": error,
    }


def build_report(panel_dir: Path, universe: dict[str, tuple[str, str]]) -> pd.DataFrame:
    """Build one row per universe symbol, in universe order."""
    rows = []
    for symbol in universe:
        path = Path(panel_dir) / f"{symbol.split('.')[0]}.json"
        if not path.exists():
            rows.append(_empty_row(symbol, "missing", "file not found"))
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            dates = data["dates"]
            data["close"]  # a file without prices is not a usable panel
            rows.append({
                "symbol": symbol,
                "status": "ok",
                "first": dates[0],
                "last": dates[-1],
                "rows": len(dates),
                "bytes": path.stat().st_size,
                "error": "",
            })
        except Exception as exc:
            row = _empty_row(symbol, "invalid", f"{type(exc).__name__}: {exc}")
            row["bytes"] = path.stat().st_size  # the file exists; record what it weighs
            rows.append(row)
    return pd.DataFrame(rows, columns=COLUMNS)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default="data/eodhd", help="directory of fetched EODHD JSON files")
    ap.add_argument("--out", default="results/tables/t0_fetch.csv", help="output CSV path")
    args = ap.parse_args(argv)

    # Imported lazily so build_report needs no network dependencies. The
    # guard supports both `python scripts/verify_panel.py` (scripts/ is on
    # sys.path) and `python -m scripts.verify_panel` (repo root is).
    if __package__:
        from scripts.fetch_eodhd import UNIVERSE
    else:
        from fetch_eodhd import UNIVERSE

    df = build_report(Path(args.dir), UNIVERSE)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, float_format="%.12g", lineterminator="\n")

    ok = int((df["status"] == "ok").sum())
    print(f"{ok}/{len(df)} ok -> {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
