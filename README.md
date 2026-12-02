# contribution-timing

A reproducible decomposition of contribution-timing rules against
equal-weighted dollar-cost averaging, with the code and generated evidence for
the SSRN working paper *Why Studies Disagree About Buying the Dip*. The paper's
central claim is that Lo (2012) and Dong (2026) answer different questions
because they assume different funding conventions: reallocating a fixed budget
versus withholding cash until a drawdown trigger. A covariance identity
separates the terminal-wealth gain into a reallocation term and a funding term,
and this repository lets a reader reproduce every reported number from the
committed CSVs.

## What this is

`src/ct/` is a small Python library. `decompose.py` holds the P1 identity and
its C1 sign corollary; `rules.py` defines five mean-normalised contribution
schedules; `funding.py` implements the reallocation, deferral and withholding
regimes plus the exact-versus-approximate P2 check; `simulate.py` runs the five
seeded Monte Carlo blocks S1–S5; `placebo.py` builds the random-trigger
distribution; `data.py` and `cleaning.py` load and clean the two data tiers;
`empirical.py` produces tables T1–T7; `figures.py` produces figures F1–F4.
`scripts/run_all.py` writes every table and figure in one command, and
`scripts/make_paper.py` builds the manuscript PDF from those CSVs. No empirical
number is typed by hand into the paper: each numeric token in `paper/main.md`
is resolved from a CSV row.

## Install

```bash
git clone https://github.com/ShepherdLoveYou/contribution-timing.git
cd contribution-timing
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"      # Windows
# source .venv/bin/activate && pip install -e ".[dev]"   # macOS / Linux
```

Requires Python 3.11 or later. Dependencies are numpy, pandas, matplotlib and
requests; `pytest` and `reportlab` are in the `dev` extra.

## Data tiers

| Tier | Source | Reproduces | Does not reproduce |
|---|---|---|---|
| 1 | Shiller monthly S&P 500 (1871–) and FRED `DTB3`, both shipped | P1/C1/P2 checks, S1–S5, F1–F3, the S&P 500 row of T1 | Every cross-market table (T1 full section, T2–T7, F4) |
| 2 | EODHD prices fetched by the user with `EODHD_TOKEN` | T1–T7, F1–F4, the full cross-section | Nothing below Tier 1 is excluded; licence forbids redistribution of the panel |

The vendor licence forbids redistribution, so Tier-2 prices are fetched rather
than shipped. See `data/README.md` for sources, the price-only convention and
the known bad series.

## Reproducing

```bash
CT_TIER=1 python scripts/run_all.py          # public data only
CT_TIER=1 python scripts/make_paper_assets.py  # LaTeX table fragments
CT_TIER=1 python scripts/make_paper.py          # paper/main.pdf

EODHD_TOKEN=xxxx python scripts/fetch_eodhd.py
CT_TIER=2 python scripts/run_all.py          # full universe
```

`run_all.py` writes `results/tables/*.csv`, `results/figures/*.pdf` and
`results/run_manifest.json` (git SHA, seed and dependency versions). Tier-1
output is byte-identical across repeated runs, including the figures; the
manifest records the commit that produced it. The P2 validation CSVs are
`results/tables/p2_validation.csv` (Tier 1) and
`results/tables/p2_validation_tier2.csv` (Tier 2). `tests/test_reproduce.py`
checks that a fresh run matches the committed tables; `tests/test_paper.py`
checks that every manuscript token resolves and that the PDF build is
deterministic. Full walkthrough: `docs/replication.md`.

## Citation

```bibtex
@software{jiang2026contributiontiming,
  author = {Jiang, Mac},
  title = {Why Studies Disagree About Buying the Dip: A Decomposition of Contribution-Timing Rules},
  version = {0.1.0},
  date-released = {2026-12-02},
  license = {MIT},
  url = {https://github.com/ShepherdLoveYou/contribution-timing}
}
```

See `CITATION.cff` for the machine-readable form.

## What did not work

This section is required, not optional. It records the failed hypothesis, the
bug that produced a wrong number, the discarded series and the coverage limit.

1. **The drift hypothesis.** The pre-registered story was that positive drift
   pushes the signal factor to zero. The design note records Corr falling from
   **0.154 to 0.068** as drift rises, but CV(1/P) rising from **0.339 to
   0.865**; because P1 depends on the product, the reallocation gain does not
   fall. The current seeded grid reproduces the same direction. Drift is not
   the mechanism. The numbers are in `results/tables/s1_drift.csv` and the
   failure is recorded in Appendix C of the paper.

2. **The monthly `L=200` bug.** An earlier draft applied the daily
   moving-average length to a monthly SPY series, driving the below-MA trigger
   fraction to zero and manufacturing a large improvement. Fixed by making the
   length a function of frequency; `tests/test_simulate.py` asserts a
   non-degenerate monthly fraction so the error cannot recur. Appendix B of the
   paper records it.

3. **Discarded series.** `BVSP.INDX` is dropped by the nonpositive and
   extreme-ratio rules (a vendor artefact compounded by hyperinflation);
   `IYT.US` is dropped by the extreme-ratio rule (a split-adjustment artefact
   giving a price ratio of 88,625). They are reported in `data/README.md` and
   Appendix C rather than quietly omitted.

4. **Tier-1 coverage limit.** Tier 1 reproduces the theory and the simulation
   but **cannot** reproduce the cross-market evidence: there is only one
   public long-history series in the prescribed convention. The design note
   originally promised "every table from Tier 1 alone"; that promise is
   withdrawn. The cached Tier-2 snapshot used for this draft covers fewer
   series than the full universe, and the pre-registered KOSPI and Nikkei
   counterexamples are not in it. No prices were fabricated to fill the gap.

## Licence

MIT. See `LICENSE`.
