# Replication guide

This document takes you from a clean clone to `paper/main.pdf` and a passing
test suite. All commands assume Python 3.11 or later. On Windows use
`.venv/Scripts/...`; on macOS and Linux use `.venv/bin/...`.

Expected runtime on a 2026 laptop: install under a minute, `run_all.py` about
15 seconds for Tier 1, `make_paper_assets.py` about a second, `make_paper.py`
about 5 seconds, the full test suite about 40 seconds. Tier-2 fetching time
depends on the vendor API (roughly a minute for the 72-symbol universe at six
concurrent workers).

## 1. Clone and install

```bash
git clone https://github.com/ShepherdLoveYou/contribution-timing.git
cd contribution-timing
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"
.venv/Scripts/python -c "import ct; print(ct.__name__)"     # -> ct
```

The `dev` extra installs `pytest` and `pypdf`. Building the PDF additionally
requires [Typst](https://typst.app/) 0.15+ on `PATH`; the numerical pipeline
does not use it.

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
fetch is recorded rather than asserted: `results/tier2/tables/t0_fetch.csv`
lists all 72 universe symbols with status, first and last date, row count and
byte size, and `t0_cleaning.csv` lists every kept and dropped series with the
reason. Of the 72 symbols, 72 returned a valid history, 54 are kept and 18 are
dropped (16 duplicate market listings, 2 extreme-ratio failures). Those CSVs
are committed, so the manuscript's panel can be audited without a token.

## 4. Build the manuscript

The manuscript is a **Tier-2 artifact**. `make_paper.py` and
`make_paper_assets.py` read `results/tier2/` by default; the Tier-1 tree holds
a one-row panel and cannot support the cross-section the text reports. From a
clean clone, after step 3 (or with the committed Tier-2 CSVs already in
place):

```bash
python scripts/make_paper_assets.py   # paper/tables/*.tex fragments
python scripts/make_paper.py          # paper/main.pdf
```

Every numeric token in `paper/main.md` is resolved from a CSV row, so there
are no hand-typed empirical numbers in the paper. `make_paper.py` renders
`paper/main.typ` (generated, gitignored) and compiles it with Typst. The build
is deterministic: `SOURCE_DATE_EPOCH` is fixed and Typst embeds no build
timestamp. Set `CT_OUT` to point at a different results tree. There is no
`pdflatex` step; Typst is the only typesetter. The `.tex` fragments from
`make_paper_assets.py` are kept as an optional submission aid, not as the
source of the released PDF. A table that a tree does not contain is skipped
with a message rather than aborting the fragment build.

Typst uses New Computer Modern for text and math, A4 pages, justified
paragraphs, a repeating table header on every page, table captions above and
figure captions below, and hanging indents in the reference list.

## 5. Verify

```bash
.venv/Scripts/pytest -q                 # 144 passed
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
- **P2 is a heuristic, not a validated approximation.** On the released
  Tier-2 panel the maximum relative error against exact simulation is 6.6147
  (the Tier-1 tree reports 3.4576), above the pre-specified 0.20 threshold.
  The manuscript demotes P2 in the theory, reconciliation and limitations
  sections and uses the exact discrete identity for every reported funding
  number. This is a stop condition in the design note, not a defect to be
  tuned away.

The failed drift hypothesis, the monthly `L=200` bug, the discarded series, the
Tier-1 coverage limit and the v0.1.0 rate-limit misattribution are documented in
`README.md`, `CHANGELOG.md` and Appendix C of the paper.
