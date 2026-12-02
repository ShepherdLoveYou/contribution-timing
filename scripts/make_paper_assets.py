"""Write LaTeX-compatible table fragments from the generated CSVs.

Reads ``$CT_OUT/tables`` (default ``results/tier2/tables``, matching
``make_paper.py``) and writes one fragment per table that exists there; a
missing table is skipped with a message rather than aborting the build.

The manuscript itself is built by ``make_paper.py`` because this machine has
no pdflatex; the fragments are kept so a LaTeX submission can be assembled
without retyping any number.
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
# Same default as ``make_paper.py``: the fragments describe the release
# manuscript, which is built from the Tier-2 tree.
TABLES = ROOT / os.environ.get("CT_OUT", "results/tier2") / "tables"
OUT = ROOT / "paper" / "tables"

COLUMNS = {
    "t1_series": ["symbol", "market", "years", "p", "corr", "cv_a", "cv_u", "improvement", "cash_years", "flag"],
    "t2_factors": ["symbol", "p", "corr", "cv_a", "cv_u", "improvement", "predicted", "residual", "convention"],
    "t2b_dividend": ["symbol", "convention", "corr", "improvement"],
    "t3_families": ["symbol", "kind", "improvement"],
    "t4_funding": ["symbol", "regime", "improvement", "deployed_fraction", "avg_time_in_cash"],
    "t5_windows": ["symbol", "start", "end", "p", "corr", "improvement"],
    "t6_placebo": ["symbol", "real", "placebo_mean", "placebo_sd", "pctile"],
    "t7_predictor": ["symbol", "vr12", "corr"],
    "s1": ["mu", "sigma", "corr", "cv_a", "cv_u", "median_improvement", "win_rate"],
    "s2": ["kind", "sigma", "cv_a", "median_improvement", "win_rate"],
    "s3": ["phi", "theta", "net_improvement", "deployed_fraction"],
    "s4": ["kind", "horizon", "median_improvement", "win_rate"],
    "s5": ["process", "corr_mean"],
    "s1_drift": ["quantity", "mu_start", "mu_end", "start", "end", "source"],
    "p2_validation": ["symbol", "exact", "approx", "rel_error"],
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    written = 0
    for name, cols in COLUMNS.items():
        path = TABLES / f"{name}.csv"
        if not path.is_file():
            # A tier may legitimately have no such table (the P2 comparison is
            # not written for every tree); skip the fragment instead of
            # failing the whole build.
            print(f"skipping {name}: no {path.name} in {TABLES}")
            continue
        df = pd.read_csv(path)
        cols = [c for c in cols if c in df.columns]
        def cell(v) -> str:
            try:
                return f"{float(v):.6f}"
            except (TypeError, ValueError):
                return str(v).replace("&", r"\&").replace("%", r"\%")

        lines = [r"\begin{tabular}{" + "l" * len(cols) + "}", r"\hline",
                 " & ".join(c.replace("_", r"\_") for c in cols) + r" \\", r"\hline"]
        for row in df[cols].itertuples(index=False, name=None):
            lines.append(" & ".join(cell(v) for v in row) + r" \\")
        lines += [r"\hline", r"\end{tabular}"]
        (OUT / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        written += 1
    print(f"wrote {written} LaTeX table fragments to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
