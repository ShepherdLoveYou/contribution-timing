# Archived submission package

**Status: archived, not submitted.** The SSRN submission was abandoned on
2026-12-03; the paper is open access on GitHub. These fields are kept for
provenance. The author fills the correspondence address; nothing else here
needs editing.

## Title

Why Studies Disagree About Buying the Dip: A Decomposition of
Contribution-Timing Rules

## Author block

Mac Jiang · Independent researcher · 2026-12-02

Correspondence email:

## Abstract (plain text)

Two studies of the same contribution-timing idea reach opposite conclusions.
One finds that buying below a moving average reliably beats equal-weighted
dollar-cost averaging; the other finds that waiting for a drawdown reliably
loses. I show that the two studies answer different questions because they
assume different funding conventions. A covariance identity separates the
terminal-wealth gain into a reallocation term, which is positive when the
signal is informative, and a funding term, which is non-positive whenever
equity out-earns cash and capital is idle. The sign of the first term is
invariant to contribution intensity; the size of the second is not. In a
Tier-2 panel of 54 series drawn from a commercial vendor under the author's
licence, the reallocation gain is real but small and sign-unstable: the median
improvement is 0.0384 and 4 series are negative, while at the median the
funding term under withholding more than offsets the gain. The paper closes
with the assumptions under which each published conclusion is correct.

The three figures in that paragraph (54, 0.0384, 4) are rounded measured values
from `results/tier2/tables/t1_series.csv`. The PDF renders them from CSV tokens;
this plain-text upload copy is typed and must be rechecked against that CSV if
the panel is regenerated.

## JEL classification

JEL codes: G11, G12, D14.

- G11 — Portfolio Choice; Investment Decisions
- G12 — Asset Pricing; Trading Volume; Bond Interest Rates
- D14 — Household Saving; Personal Finance

## Keywords

dollar-cost averaging; contribution timing; funding convention; decomposition

## Category suggestion

Primary: Financial Economics Network (FEN) → Capital Markets: Asset Pricing &
Valuation.

Cross-list: Household Finance; Behavioral & Experimental Finance.

## Data availability

Tier 1 is shipped with the repository: Robert Shiller's monthly S&P 500 series
(1871–present) and the FRED `DTB3` three-month Treasury bill rate, both public
and both price/index levels rather than total-return series. Tier 2 is the
EODHD daily price panel; the vendor licence forbids redistribution, so the
prices are not shipped. The evidence for the Tier-2 panel is committed instead:
`results/tier2/tables/t0_fetch.csv` records the status, first and last date,
row count and byte size of all 72 requested symbols; `t0_cleaning.csv` records
which series were kept (54) and which were dropped (18: 16 duplicate market
listings, 2 extreme-ratio failures); T1–T7 and the P2 validation table carry
every number reported in the paper. A reader can rebuild the manuscript from
those CSVs without a vendor token. No price was fabricated, interpolated or
backfilled.

## Rebuild commands

```bash
git clone https://github.com/ShepherdLoveYou/contribution-timing.git
cd contribution-timing
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"        # Windows; use .venv/bin on macOS/Linux

CT_TIER=1 .venv/Scripts/python scripts/run_all.py       # public-data Tier 1
.venv/Scripts/python scripts/make_paper_assets.py       # LaTeX fragments (Tier 2 tree)
.venv/Scripts/python scripts/make_paper.py              # paper/main.pdf (Tier 2 tree)
.venv/Scripts/python -m pytest tests/ -q
```

The manuscript is a Tier-2 artifact and reads `results/tier2/tables` by
default. Rebuilding the Tier-2 evidence from the vendor requires the author's
token:

```bash
export EODHD_TOKEN=your_token_here
.venv/Scripts/python scripts/fetch_eodhd.py
CT_TIER=2 .venv/Scripts/python scripts/run_all.py
```

## Version

v0.2.0, released 2026-12-02. See `CHANGELOG.md` for the correction from
v0.1.0 and `CITATION.cff` for the machine-readable citation.
