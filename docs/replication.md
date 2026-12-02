# Replication guide

This document takes you from a clean clone to `paper/main.pdf` and a passing
test suite. All commands assume Python 3.11 or later. On Windows use
`.venv/Scripts/...`; on macOS and Linux use `.venv/bin/...`.

Expected runtime on a 2026 laptop: install under a minute, `run_all.py` about
15 seconds for Tier 1, `make_paper.py` about 5 seconds, the full test suite
about one minute. Tier 2 fetching time depends on the vendor API.

## 1. Clone and install

```bash
git clone https://github.com/ShepherdLoveYou/contribution-timing.git
cd contribution-timing
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"
.venv/Scripts/python -c "import ct; print(ct.__name__)"     # -> ct
```

The `dev` extra installs `pytest` and `reportlab`. `reportlab` is needed only
to build the PDF; the numerical pipeline does not use it.

## 2. Tier 1 — public data, theory and simulation

```bash
CT_TIER=1 python scripts/run_all.py
```

Reads the shipped Shiller monthly S&P 500 series and FRED `DTB3`, writes
`results/tables/*.csv`, `results/figures/*.pdf` (and `.png`), and
`results/run_manifest.json`. Tier 1 produces the P1/C1/P2 verification, the
five simulation blocks S1–S5, figures F1–F3 and the S&P 500 row of T1. It does
**not** produce the cross-market tables; that limit is stated in the paper and
in `README.md`.

Confirm byte-level reproducibility:

```bash
CT_TIER=1 python scripts/run_all.py
sha256sum results/tables/t1_series.csv results/figures/f1.pdf
CT_TIER=1 python scripts/run_all.py
sha256sum results/tables/t1_series.csv results/figures/f1.pdf   # same hashes
```

The figures are deterministic because the PDF creation timestamp is stripped
in `src/ct/figures.py`. The manifest records the git SHA of the commit that
produced the results.

## 3. Tier 2 — full cross-section (optional, needs a vendor token)

Tier-2 prices are not shipped: the EODHD licence forbids redistribution.

```bash
export EODHD_TOKEN=your_token_here        # Windows: set EODHD_TOKEN=...
python scripts/fetch_eodhd.py
CT_TIER=2 python scripts/run_all.py
```

`fetch_eodhd.py` refuses to run without the token and writes one JSON per
symbol to `data/eodhd/` (git-ignored). Tier 2 reproduces T1–T7 and F1–F4. The
cached snapshot used for the committed draft contains only a subset of the
planned universe, and the P2 stop-condition numbers from it are preserved in
`results/tables/p2_validation_tier2.csv` so the manuscript can report them
without a live API call.

## 4. Build the manuscript

```bash
python scripts/make_paper_assets.py   # paper/tables/*.tex fragments
python scripts/make_paper.py          # paper/main.pdf
```

`make_paper.py` reads `paper/main.md` and the CSVs in `results/tier2/tables/`
(the manuscript is a Tier-2 artifact). Every
numeric token is resolved from a CSV row, so there are no hand-typed empirical
numbers in the paper. The build is deterministic: `reportlab.rl_config.invariant`
is set and no timestamp is embedded. Set `CT_OUT` to point at a different
results directory if you built Tier 2 elsewhere. There is no `pdflatex` step;
the target machine has no TeX installation, so the PDF is produced directly by
ReportLab. The `.tex` fragments are kept so a LaTeX submission can be assembled
without retyping anything.

## 5. Verify

```bash
.venv/Scripts/pytest -q                 # 97 passed
```

The suite checks the P1 identity to `1e-12`, the C1 sign corollary, cleaning
rules, seeded simulation reproducibility, byte-identical `run_all.py` output,
manuscript token coverage and deterministic PDF construction. Two tests are
worth naming:

- `tests/test_reproduce.py` compares a fresh Tier-1 table with the committed
  CSV, so a committed result cannot silently drift from the code.
- `tests/test_paper.py` fails if the P2 stop-condition demotion disappears
  from the generated text or if two PDF builds differ.

## 6. What the paper reports and why

- **P1** is exact; the residual in `t2_factors.csv` is at machine precision.
- **C1** makes the win rate invariant to contribution intensity.
- **P2 is a heuristic, not a validated approximation.** The maximum relative
  error against exact simulation is 3.4576 (Tier 1) and 6.6147 (Tier 2),
  above the pre-specified 0.20 threshold. The manuscript demotes P2 in the
  theory, reconciliation and limitations sections and uses the exact discrete
  identity for every reported funding number. This is a stop condition in the
  design note, not a defect to be tuned away.

The failed drift hypothesis, the monthly `L=200` bug, the discarded series and
the Tier-1 coverage limit are documented in `README.md` and Appendix C of the
paper.
