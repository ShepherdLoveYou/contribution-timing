"""One-command reproduction of every table, figure and the manuscript assets.

    CT_TIER=1 python scripts/run_all.py        # public data only
    CT_TIER=2 python scripts/run_all.py        # requires cached EODHD JSONs

Outputs go to ``CT_OUT`` (default ``results/``). The tier-1 output is
byte-identical across runs; the manifest records the git SHA, seed and library
versions so a reader can tell exactly what produced it.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ct import data, empirical, figures, funding, simulate  # noqa: E402
from ct.cleaning import clean  # noqa: E402
from ct.paths import default_out  # noqa: E402
from ct.types import Config  # noqa: E402

CFG = Config()
SEED = 0
CORE_TABLES = ("t1_series", "t2_factors", "t3_families", "t4_funding",
               "t6_placebo", "t7_predictor")


def design_drift_rows() -> pd.DataFrame:
    """Read the pre-registered drift numbers from the authoritative design note.

    They are quoted in the manuscript as the original (failed) hypothesis, not
    as output of the current seeded grid. Extracting them generically keeps the
    paper free of hand-typed empirical numbers.
    """
    text = (ROOT / "docs" / "design.md").read_text(encoding="utf-8")
    line = next((ln for ln in text.splitlines() if "Corr" in ln and "→" in ln), "")
    pairs = re.findall(r"([0-9]+\.[0-9]+)→([0-9]+\.[0-9]+)", line)
    rows = []
    if len(pairs) >= 2:
        for quantity, pair in zip(("corr", "cv_u"), pairs[:2]):
            rows.append({"quantity": quantity, "mu_start": 0.0, "mu_end": 0.10,
                         "start": float(pair[0]), "end": float(pair[1]),
                         "source": "docs/design.md"})
    s1 = simulate.s1()
    sub = s1[s1["sigma"] == 0.15].sort_values("mu")
    rows.append({"quantity": "corr", "mu_start": 0.0, "mu_end": 0.10,
                 "start": float(sub["corr"].iloc[0]), "end": float(sub["corr"].iloc[-1]),
                 "source": "S1 reproduction"})
    rows.append({"quantity": "cv_u", "mu_start": 0.0, "mu_end": 0.10,
                 "start": float(sub["cv_u"].iloc[0]), "end": float(sub["cv_u"].iloc[-1]),
                 "source": "S1 reproduction"})
    return pd.DataFrame(rows, columns=["quantity", "mu_start", "mu_end", "start", "end", "source"])


def write_csv(path: Path, df: pd.DataFrame) -> None:
    df.to_csv(path, index=False, float_format="%.12g", lineterminator="\n")


def main(argv: list[str] | None = None) -> int:
    tier = int(os.environ.get("CT_TIER", "1"))
    if tier not in (1, 2):
        print(f"CT_TIER must be 1 or 2, got {tier}", file=sys.stderr)
        return 2
    out = Path(os.environ.get("CT_OUT", str(default_out(tier))))
    tables, figures_dir = out / "tables", out / "figures"
    tables.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    panels = data.load_tier1() if tier == 1 else data.load_tier2()
    if not panels:
        print("no panels loaded", file=sys.stderr)
        return 1

    # cash_rate is annualised; funding.run expects the per-period rate.
    cash = {sym: data.cash_rate(p.dates) / 12.0 for sym, p in panels.items()}

    kept, report = clean(panels, CFG)
    write_csv(tables / "t0_cleaning.csv", report)

    products = {
        "t1_series": empirical.t1_series(panels, CFG),
        "t2_factors": empirical.t2_factors(panels, CFG),
        "t2b_dividend": empirical.t2b_dividend(panels, CFG),
        "t3_families": empirical.t3_families(panels, CFG),
        "t4_funding": empirical.t4_funding(panels, CFG, cash),
        "t5_windows": empirical.t5_windows(panels, CFG),
        "t6_placebo": empirical.t6_placebo(panels, CFG),
        "t7_predictor": empirical.t7_predictor(panels, CFG),
        "s1": simulate.s1(),
        "s2": simulate.s2(),
        "s3": simulate.s3(),
        "s4": simulate.s4(),
        "s5": simulate.s5(),
        "s1_drift": design_drift_rows(),
    }
    if hasattr(funding, "p2_error"):
        products["p2_validation"] = funding.p2_error(panels, CFG, cash)
    else:
        products["p2_validation"] = pd.DataFrame(
            columns=["symbol", "exact", "approx", "rel_error"]
        )

    for name, df in products.items():
        write_csv(tables / f"{name}.csv", df)

    # verify_panel.py writes the fetch audit to the canonical results tree. Copy
    # it into the product directory so each output tier is self-contained.
    fetch_src = ROOT / "results" / "tables" / "t0_fetch.csv"
    fetch_dst = tables / "t0_fetch.csv"
    if fetch_src.is_file() and fetch_src.resolve() != fetch_dst.resolve():
        shutil.copyfile(fetch_src, fetch_dst)

    figures.f1_factor_scatter(products["t2_factors"], str(figures_dir / "f1.pdf"))
    figures.f2_win_rate(products["s2"], str(figures_dir / "f2.pdf"))
    figures.f3_funding(products["s3"], str(figures_dir / "f3.pdf"))
    case = empirical.case_panel(panels, CFG)
    figures.f4_case_panel(case, str(figures_dir / "f4.pdf"))

    empty_core = [n for n in CORE_TABLES if products[n].empty]
    if empty_core:
        print(f"empty required tables: {empty_core}", file=sys.stderr)
        return 1

    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                      text=True).strip()
    except Exception:
        sha = "unknown"
    manifest = {
        "seed": SEED,
        "tier": tier,
        "git_sha": sha,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "n_panels_loaded": len(panels),
        "n_panels_kept": len(kept),
        "versions": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "matplotlib": matplotlib.__version__,
        },
    }
    (out / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"tier {tier}: wrote {len(products)} tables, 4 figures to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
