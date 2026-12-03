# contribution-timing

[![tests](https://img.shields.io/github/actions/workflow/status/ShepherdLoveYou/contribution-timing/verify.yml?branch=feat/decomposition-paper&label=tests)](https://github.com/ShepherdLoveYou/contribution-timing/actions/workflows/verify.yml)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
[![license](https://img.shields.io/github/license/ShepherdLoveYou/contribution-timing)](LICENSE)
[![version](https://img.shields.io/github/v/tag/ShepherdLoveYou/contribution-timing?label=paper)](https://github.com/ShepherdLoveYou/contribution-timing/tags)

> **One signal. Two funding conventions. Opposite conclusions.**
> A reproducible decomposition of why Lo (2012) and Dong (2026) disagree —
> with every number in the paper resolved from a committed CSV.

| **54** | **0.0384** | **6.6147** | **144** |
|:---:|:---:|:---:|:---:|
| series in the panel | median gain | P2 relative error | passing tests |

A reproducible decomposition of contribution-timing rules against
equal-weighted dollar-cost averaging, with the code and generated evidence for
the open-access paper *Why Studies Disagree About Buying the Dip*, released on
GitHub. Its central claim is that Lo (2012) and Dong (2026) answer different questions
because they assume different funding conventions: reallocating a fixed budget
versus withholding cash until a drawdown trigger. A covariance identity
separates the terminal-wealth gain into a reallocation term and a funding term,
and this repository lets a reader reproduce every reported number from the
committed CSVs.

## Paper

- **Open-access PDF (v0.2.0):** [contribution-timing-v0.2.0.pdf](https://github.com/ShepherdLoveYou/contribution-timing/releases/download/v0.2.0/contribution-timing-v0.2.0.pdf)
- **Source manuscript:** [`paper/main.md`](paper/main.md) — every number is a token resolved from a committed CSV.
- **Cite:** see [Citation](#citation); `CITATION.cff` is machine-readable.

The SSRN submission was abandoned; GitHub is the publication venue.

## Contents

- [Paper](#paper)
- [What this is](#what-this-is)
- [What the paper finds](#what-the-paper-finds)
- [Install](#install)
- [Data tiers](#data-tiers)
- [Evidence map](#evidence-map) — [tables](#tables) · [figures](#figures)
- [Code map](#code-map)
- [Reproducing](#reproducing)
- [Verification](#verification)
- [Citation](#citation)
- [What did not work](#what-did-not-work)
- [Licence](#licence)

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

## What the paper finds

The reconciliation is about *funding*, not about the signal. Both Lo (2012) and
Dong (2026) buy more when prices are low. They disagree because they do different
things with the money not spent today.

| | Lo (2012) | Dong (2026) |
|---|---|---|
| Funding convention | A fixed budget is **reallocated** across dates | Extra capital is **withheld** in cash until a trigger |
| Benchmark | Equal-weighted DCA on the same total budget | Equal-weighted DCA on the same total budget |
| Published verdict | Contrarian rules win on roughly four fifths of paths | No rule beats monthly DCA |

```mermaid
flowchart LR
    S["Same signal:<br/>buy more below the moving average"]
    S -->|"spend it later<br/>in the same budget"| L["Reallocate<br/>(Lo 2012)"]
    S -->|"hold it in cash<br/>until a trigger"| D["Withhold<br/>(Dong 2026)"]
    L --> P1["P1: gain = Corr × CV × CV<br/>sign follows the signal"]
    D --> FP["gain − funding term<br/>idle capital loses to equity"]
    P1 --> W["Contrarian rules win"]
    FP --> LOSE["No rule beats DCA"]
```

The fork is not in the signal — it is in what happens to the unspent dollar.

**P1 — the covariance identity.** For any contribution schedule a_i against
prices P_i, writing u_i = 1/P_i for units bought per dollar, the terminal
wealth ratio against equal-weighted DCA decomposes exactly:

```
M/M0 − 1 = Corr(a,u) × CV(a) × CV(u)
           └────┬────┘  └─┬─┘  └─┬─┘
        signal direction   │      └── price dispersion (u = 1/P)
                           └───────── rule intensity (a)
```

The sign of the product is the sign of the signal. In the real panel, the
realised improvement and the factor product agree to **5.6e-16** (`t2_factors.csv`)
— machine precision, not a fitted approximation. This identity is the reason
the two studies can be compared at all: both are normalised to mean contribution
one, so neither gains an advantage from spending more.

**C1 — intensity does not move the win rate.** Because the sign of P1 is the
sign of Corr(a,u), scaling a rule's intensity changes CV(a) and hence the
*size* of the gain, but not its sign. The five seeded Monte Carlo blocks (S1–S5)
show the win rate essentially flat across intensities. The pre-registered drift
hypothesis — that positive drift would erode the gain — failed: as drift rises
0 → 0.1, Corr falls 0.1457 → 0.0693 but CV(1/P) rises 0.3511 → 0.8307, so the
product does not fall. See `results/tables/s1_drift.csv`.

**P2 — the closed-form funding approximation is rejected.** The pre-specified
stop condition of 0.20 relative error is breached by a wide margin: the maximum
is **6.6147** (`results/tier2/tables/p2_validation.csv`). The paper therefore
demotes the closed-form P2 expression to a heuristic and uses the exact discrete
identity for every reported funding number. This is a real negative result, not
a caveat.

**The cross-section is small and sign-unstable.** Across the 54-series Tier-2
panel, the median reallocation improvement is **0.0384**, with **50 positive**
and **4 negative** series; the best is OIH at **0.1452** and the worst is KOSPI
at **−0.0227** (`t1_series.csv`). Under the withholding regime the median
funding effect is **−0.0037**, which at the median more than offsets the
reallocation gain (`t4_funding.csv`). The dividend-adjusted robustness check
reverses the sign for exactly one of 70 paired series (EEM), and changing the
rule family to `continuous` flips the sign for 4 of 54 series — including KOSPI
(`t2b_dividend.csv`, `t3_families.csv`). These are measured facts, not
qualifications.

The conclusion is conditional, not promotional: *when capital is reallocated,
the gain follows the signal; when capital is withheld, the funding term dominates
in the ranges studied.* The paper does not claim a new strategy or a new negative
result — it states which published conclusion follows from which assumption.

## Install

```bash
git clone https://github.com/ShepherdLoveYou/contribution-timing.git
cd contribution-timing
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"      # Windows
# source .venv/bin/activate && pip install -e ".[dev]"   # macOS / Linux
```

Requires Python 3.11 or later. Dependencies are numpy, pandas, matplotlib and
requests; `pytest` and `pypdf` are in the `dev` extra. Building the PDF also
requires [Typst](https://typst.app/) 0.15 or later on `PATH` (open source,
Apache-2.0); no TeX distribution is needed.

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

## Evidence map

Every number in the paper comes from one of the CSVs below. The prefix tells
you which block it belongs to: **T** = empirical table, **F** = figure,
**S** = seeded simulation, **t0** = input audit.

### Tables

| File | What it holds | Paper section |
|---|---|---|
| `t0_fetch.csv` | One row per universe symbol: status, first/last date, row count, byte size | §5 data audit |
| `t0_cleaning.csv` | Every symbol's keep/drop decision with the recorded reason | §5 data audit |
| `t1_series.csv` | The 54-series cross-section: years, p, corr, CV(a), CV(u), improvement, flag | §6, Table T1 |
| `t2_factors.csv` | Realised improvement vs the P1 factor product and its residual | §3.1, Table T2 |
| `t2b_dividend.csv` | Price-only vs dividend-adjusted pairs for the 70 symbols with both | §6, Table T2b |
| `t3_families.csv` | All 54 series under the five rule families (mild, r2, lo2012, aggressive, continuous) | §6, Table T3 |
| `t4_funding.csv` | Reallocate / defer / withhold regimes, the exact-vs-approximate P2 comparison | §4, Table T4 |
| `t5_windows.csv` | Alternative moving-average windows and their improvements | §6, Table T5 |
| `t6_placebo.csv` | Random-trigger placebo distribution | §6, Table T6 |
| `t7_predictor.csv` | Corr(a,u) measured before the trigger, as a predictor of the gain | §6, Table T7 |
| `p2_validation.csv` | Exact simulation vs closed-form P2, with relative errors | §4, P2 stop condition |
| `s1.csv` … `s5.csv` | The five seeded Monte Carlo blocks S1–S5 | §3, C1 corollary |
| `s1_drift.csv` | The failed drift hypothesis: Corr and CV(1/P) across drift 0 → 0.1 | Appendix C |

The audit tables (`t0_*`) live in both `results/tables/` and `results/tier2/tables/`
as byte-identical copies; a test fails if they drift apart.

### Figures

| File | Shows |
|---|---|
| `f1.pdf` / `f1.png` | The P1 decomposition on the flagship series |
| `f2.pdf` / `f2.png` | Win rate against contribution intensity (C1) |
| `f3.pdf` / `f3.png` | The three funding regimes and the P2 failure |
| `f4.pdf` / `f4.png` | The dedicated case panel (QQQ, KS11, N225) outside the cross-section |

Each figure is written as both PDF and PNG by a single call to `ct.figures._save`,
so the two formats cannot disagree. The PDFs are embedded in `paper/main.pdf`.

## Code map

```
contribution-timing/
├── src/ct/                  # the library — frozen estimators live here
│   ├── decompose.py         # P1 identity and C1 sign corollary
│   ├── rules.py             # five mean-normalised contribution schedules
│   ├── funding.py           # reallocate / defer / withhold; exact vs P2
│   ├── simulate.py          # seeded blocks S1–S5
│   ├── placebo.py           # random-trigger distribution
│   ├── data.py              # Tier-1/Tier-2 loaders; Shiller merge
│   ├── cleaning.py          # de-duplication and extreme-ratio screen
│   ├── empirical.py         # tables T1–T7, F4 case panel
│   ├── figures.py           # figures F1–F4 (PDF + PNG)
│   ├── paths.py             # default output tree per tier
│   └── types.py             # Panel, Config, frozen dataclasses
├── scripts/
│   ├── fetch_eodhd.py       # 72-symbol fetch, 6 workers, retry on 429/5xx
│   ├── verify_panel.py      # builds t0_fetch.csv from the fetched JSON
│   ├── run_all.py           # one command: all tables, figures, manifest
│   ├── make_paper.py        # CSV tokens → Typst source → paper/main.pdf
│   └── make_paper_assets.py # CSVs → paper/tables/*.tex (LaTeX fragments)
├── tests/                   # one file per module, plus claim/reproduction gates
├── paper/main.md            # manuscript; every number is a {{token}}
├── results/                 # Tier-1 output (public-data reproducible)
├── results/tier2/           # Tier-2 output (committed evidence + figures)
├── data/                    # public sources only; EODHD panel is gitignored
└── docs/                    # design, spec, plan, replication, submission fields
```

The call chain for a full rebuild is
`fetch_eodhd.py → verify_panel.py → run_all.py → make_paper.py`. Estimator code
in `src/ct/` is frozen: the v0.2.0 correction changed inputs and prose, not
the mathematics.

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
walkthrough: `docs/replication.md`; archived submission fields: `docs/submission.md`.

## Verification

The suite has 144 tests in four layers. They run without a token — Tier-1
reproduction and the committed Tier-2 CSVs are enough.

| Layer | Representative tests | What it guards |
|---|---|---|
| Unit | `test_rules.py`, `test_decompose.py`, `test_funding.py`, `test_simulate.py` | Frozen estimators: P1 residual at machine precision, C1 win-rate invariance, seeded reproducibility |
| Reproduction | `test_reproduce.py`, `test_layout.py` | A fresh Tier-1 run is byte-identical to the committed tables; Tier-1 and Tier-2 trees stay separate |
| Manuscript claims | `test_manuscript_claims.py`, `test_paper.py` | Every empirical sentence in `paper/main.md` resolves from a CSV; falsified claims are blocked by name; the PDF builds with no unresolved `{{` token |
| Release | `test_release_docs.py`, `test_tier2_evidence.py`, `test_verify_panel.py` | submission metadata fields, CITATION version, the 72/72 fetch audit, and a single P2 source per tree |

The manuscript-claim layer is the one that matters most. Whole-branch review
caught two v0.1.0 robustness claims that had survived the data correction:
"the sign does not flip" and "the sign pattern is unchanged" were both false in
the 54-series panel, and were fixed before the final v0.2.0 tag. Today
`tests/test_manuscript_claims.py` derives its expected numbers from
the CSVs at test time, so a data change that breaks a prose claim fails the
suite rather than reaching a referee.

`.github/workflows/verify.yml` runs the claim layer and then the full suite on
every push and pull request, on Ubuntu with Python 3.11. `.gitattributes` forces
LF on text artifacts: without it, a Windows checkout with `core.autocrlf=auto`
would turn the byte-for-byte reproduction test into a false failure on CI.

To run the same gates locally:

```bash
python -m pytest -q                                   # all 144
python -m pytest -q tests/test_manuscript_claims.py tests/test_paper.py \
                     tests/test_release_docs.py tests/test_tier2_evidence.py
```

## Citation

```bibtex
@software{jiang2026contributiontiming,
  author = {Jiang, Jing},
  organization = {Alpha Crisis Lab},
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
