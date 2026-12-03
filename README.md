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

The Tier-2 universe lists 72 symbols and all 72 returned a valid history;
cleaning keeps 54 and drops 18 (16 duplicate listings of a market already
represented by a longer series, 2 extreme-ratio failures). The fetch report
`results/tier2/tables/t0_fetch.csv` records the status, date range, row count
and byte size of every symbol, and the cleaning table `t0_cleaning.csv`
records every drop with its reason. Those CSVs are committed, so the panel
composition is auditable without a token.

The vendor licence forbids redistribution, so Tier-2 prices are fetched rather
than shipped. See `data/README.md` for sources, the price-only convention and
the known bad series.

## Reproducing

```bash
CT_TIER=1 python scripts/run_all.py          # public data only

EODHD_TOKEN=xxxx python scripts/fetch_eodhd.py
CT_TIER=2 python scripts/run_all.py          # full universe

python scripts/make_paper_assets.py          # LaTeX fragments from results/tier2
python scripts/make_paper.py                 # release paper/main.pdf from results/tier2
```

The manuscript is a Tier-2 artifact: `make_paper.py` and `make_paper_assets.py`
read `results/tier2/` by default, because the Tier-1 tree holds a one-row
panel that cannot support the cross-section the text reports. Set `CT_OUT` to
point at a different results tree.

`run_all.py` writes `tables/*.csv` and `figures/*` under the selected tree
(`results/` for Tier 1, `results/tier2/` for Tier 2), plus a
`run_manifest.json` (git SHA, seed and dependency versions). Tier-1 output is
byte-identical across repeated runs, including the figures; the manifest
records the commit that produced it. There is one P2 validation table per
tree, `p2_validation.csv`. `tests/test_reproduce.py` checks that a fresh run
matches the committed tables; `tests/test_paper.py` checks that every
manuscript token resolves and that the PDF build is deterministic. Full
walkthrough: `docs/replication.md`; SSRN form fields: `docs/submission.md`.

## Citation

```bibtex
@software{jiang2026contributiontiming,
  author = {Jiang, Mac},
  title = {Why Studies Disagree About Buying the Dip: A Decomposition of Contribution-Timing Rules},
  version = {0.2.0},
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

3. **Discarded series.** `BVSP.INDX` is dropped by the extreme-ratio rule
   (a vendor artefact compounded by hyperinflation); `IYT.US` is dropped by
   the same rule (a split-adjustment artefact giving a price ratio of
   88,625). `t0_cleaning.csv` records the reason for every drop as
   `extreme_ratio` for both. They are reported in `data/README.md` and
   Appendix C rather than quietly omitted.

4. **Tier-1 coverage limit.** Tier 1 reproduces the theory and the simulation
   but **cannot** reproduce the cross-market evidence: there is only one
   public long-history series in the prescribed convention. The design note
   originally promised "every table from Tier 1 alone"; that promise is
   withdrawn.

5. **The rate-limit claim (corrected in v0.2.0).** v0.1.0 stated that the
   Tier-2 panel held three series because the EODHD API was rate-limited.
   That was false. The author's account attributes the HTTP 429 to the model
   API with a payload carrying a request id and suggesting switching models;
   that payload is not archived in the tree, so it is reported as the author's
   account rather than a verified artifact. The author likewise reports that
   EODHD returned HTTP 200 for the named symbols. The universe was then
   fetched in full — 72 symbols requested, 72 returned with a valid JSON
   history, 54 kept, 18 dropped by cleaning — and the cross-section
   recomputed. The paper's Appendix C and `CHANGELOG.md` record the
   correction; no release document repeats the old account.

## Licence

MIT. See `LICENSE`.
