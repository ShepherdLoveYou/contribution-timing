# SSRN Submission Readiness — Design (v1)

Author: Mac Jiang · Date: 2026-12-02 · Status: awaiting author approval
Supersedes nothing. Builds on `docs/design.md` (the research design) and
`docs/plan.md` (the v0.1.0 implementation plan).

## 1. Intent and why

The repository currently ships a working paper at v0.1.0 that is reproducible
and internally honest, but not yet submittable. The author's goal is a paper
that can be uploaded to SSRN and read by a referee without an obvious
self-inflicted defect. SSRN, not a peer-reviewed journal, is the target; the
research design's constraint C1 ("SSRN preprint only") still holds.

Three defects stand between v0.1.0 and that goal. One is a factual error of
ours, one is its consequence, and one is ordinary manuscript incompleteness.

### 1.1 The factual error (must be corrected, not worked around)

v0.1.0 states in `paper/main.md` §5, `README.md` and `docs/replication.md`
that the Tier-2 panel is limited to three series because the EODHD API was
rate-limited. That statement is false. The 429 that interrupted the build was
a WorkBuddy model-API frequency limit (its payload carried a request id and
suggested switching models); it was misattributed to EODHD and then written
into the paper as a data limitation.

Direct verification on 2026-12-02: the token returns HTTP 200 for
`GSPC.INDX`, `SPY.US`, `KS11.INDX`, `N225.INDX`, `EWY.US` and `XLF.US`, with
current daily bars. `scripts/fetch_eodhd.py` already defines a 72-symbol
universe and supports concurrent fetch with retry. The data was always
available; the panel was never fetched.

This is a correction, not a refresh. The paper currently contains a false
statement about why its evidence is thin. Leaving it in would be worse than
the thin evidence itself.

### 1.2 The consequence

The cross-section in §6 rests on three series (GSPC, SPY, N225) while the
research design (G3) asks for 60+ series in 15+ markets. KOSPI and Nikkei are
described in the manuscript as "pre-registered counterexamples" that could not
be estimated; both are in the universe and both are fetchable. The empirical
section therefore understates what the pipeline can do and misdescribes why.

### 1.3 The incompleteness

- References: nine entries, several with missing first names, venues, years or
  identifiers (`Hayley (2012)` has no initial; `Marshall and Baldwin (1994)`
  has no venue; `Dong (2026)` has no outlet; `Shiller` has no year).
- In-text citation forms are inconsistent (`Baldwin (1994)` vs the full
  three-author form for the same reference family).
- No JEL codes, keywords, or author contact block on the title page.
- Constraint C3 of the research design ("English prose must be
  publication-grade; needs an editing pass") is still open.
- No submission metadata file for the SSRN form.

## 2. Goals

- **G1** — Fetch and verify the full 72-symbol Tier-2 universe, record the
  actual API responses, and report how many series survive cleaning.
- **G2** — Recompute T1–T7, F1–F4 and the P2 validation on the real panel;
  every number in the manuscript resolves from a regenerated CSV.
- **G3** — Remove every false or stale claim about data availability from the
  manuscript, README, `data/README.md` and `docs/replication.md`; replace it
  with the measured outcome.
- **G4** — Bring the manuscript to SSRN-submittable form: complete and
  verified references, consistent citation style, title-page metadata (JEL,
  keywords, author block), one English editing pass, deterministic PDF with
  all figures embedded.
- **G5** — Produce `docs/submission.md` containing every field the SSRN form
  asks for, and a `CHANGELOG.md` entry that states the correction plainly.
- **G6** — Release as v0.2.0 with a clean tree, passing tests, pushed tag, and
  a public repository whose README matches the shipped evidence.

## 3. Non-goals

- No new theory, no optimal-intensity section, no second predictor.
- No change to the pre-specified empirical design (monthly primary, L=10,
  R=2 baseline, VR(12) single predictor, price-only primary).
- No daily-frequency primary analysis; daily remains robustness only.
- No transaction-cost model beyond the existing paragraph and sensitivity
  discussion.
- No journal-specific formatting (SSRN accepts a PDF; 11pt single-column is
  a style target, not a hard requirement, and no TeX is installed).
- No new data purchases. EODHD is already licensed.
- No attempt to force KOSPI negative or Nikkei flat. They are reported as
  measured.

## 4. Anti-goals

- **A1** — Keeping the rate-limit sentence because it is convenient. It is
  false and must go, even if the real panel turns out to be smaller than 72.
- **A2** — Reporting only the series that make the story clean. Every series
  that passes cleaning enters T1, including losers and delisted names.
- **A3** — Hand-typing any empirical number into the manuscript. Prose numbers
  must resolve from a CSV row, as in v0.1.0.
- **A4** — Presenting P2 as validated if the new panel still fails the 0.20
  stop condition. The status is whatever `p2_validation.csv` says.
- **A5** — Fabricating bibliographic metadata. If a field cannot be verified,
  the entry says so or is dropped; no invented DOIs, pages or volume numbers.
- **A6** — Claiming "60+ series" in the abstract if fewer survive cleaning.
  The abstract states the measured count.

## 5. Constraints

- **C1** — Single author, no affiliation, SSRN preprint.
- **C2** — EODHD licence forbids redistribution. `data/eodhd/` stays
  git-ignored; the repository ships the fetcher, not the prices.
- **C3** — No TeX installation. PDF is built by `scripts/make_paper.py`
  (ReportLab, invariant mode) and must remain byte-deterministic.
- **C4** — No new data purchases.
- **C5** — The paper's existing claims are calibrated to three series. Any
  sentence whose strength depends on the sample size must be revisited after
  the refetch; this includes the abstract, §5, §6 and §9.
- **C6** — The false claim is in the published v0.1.0 history. The correction
  is recorded in `CHANGELOG.md`; history is not rewritten.

## 6. Approaches considered

**A. Minimal compliance.** Complete references, add JEL/keywords, fix the
rate-limit sentence, ship. Rejected: the cross-section would still be three
series, so the paper would still carry a self-declared empirical defect. The
correction would be cosmetic.

**B. Full submission readiness (selected).** Fetch the 72-symbol panel,
recompute the evidence, rewrite §5–§6 and the abstract against the measured
panel, correct all data-availability claims, complete and verify references,
add SSRN front matter, edit the prose once, regenerate and verify the PDF,
release v0.2.0. This is the smallest set that makes "submittable" true rather
than nominal.

**C. B plus a referee audit.** Add `docs/referee-audit.md` listing the four
objections a referee is most likely to raise (P2 status, price-only,
single-vendor, no transaction costs) with the in-text response to each.
Deferred, not rejected: B already strengthens Limitations, and an audit
document is more useful once the measured panel is known. Can be added later
without rework.

## 7. Design

### 7.1 Fetch and verify the panel

- Run `EODHD_TOKEN=... python scripts/fetch_eodhd.py` over the full 72-symbol
  `UNIVERSE`, writing to the git-ignored `data/eodhd/`. The token is supplied
  at build time and never committed; the author's token is already verified to
  return HTTP 200.
- The fetcher already handles concurrency (6 workers), retry on 429/5xx, and
  per-symbol failures. A failed symbol is recorded, not silently skipped.
- Add a `--report` output (or a small `scripts/verify_panel.py`) that writes
  `results/tables/t0_fetch.csv`: symbol, HTTP status, first date, last date,
  row count, bytes, error. This is the evidence that replaces the false
  sentence.
- **Preflight gate before any manuscript edit.** After fetching, compute for
  each symbol the number of post-warm-up monthly observations. If fewer than
  60 symbols have at least `Config.min_obs` usable months, the paper reports
  the measured count and does not claim 60+. The gate is recorded in
  `t0_fetch.csv` and in `run_manifest.json`; it is not a reason to fabricate
  or backfill.
- Run `ct.cleaning.clean` and record the kept/dropped split with reasons in
  `t0_cleaning.csv` (already exists). The paper reports both counts.

### 7.2 Recompute the evidence

- **Output layout.** `results/` stays the Tier-1 canonical set, committed and
  byte-reproducible without a token. Tier-2 outputs go to `results/tier2/`
  (tables, figures, manifest) and are committed as evidence; they are not
  expected to regenerate in a clean clone. `scripts/run_all.py` and
  `scripts/make_paper.py` take `CT_OUT`; the release PDF is built from
  `results/tier2/`. `tests/test_reproduce.py` continues to check Tier 1 only.
- `CT_TIER=2 CT_OUT=results/tier2 python scripts/run_all.py` regenerates
  T1–T7, F1–F4, `p2_validation.csv` and `run_manifest.json` under that
  directory. The legacy `p2_validation_tier2.csv` is retired in favour of the
  directory split; `make_paper.py` reads one P2 file, not two hard-coded ones.
- No code change to the estimators unless a genuine defect surfaces. The
  design is frozen; only inputs change.
- The P2 stop condition is re-evaluated mechanically. If max relative error is
  still ≥ 0.20, P2 stays a heuristic and the same three passages are updated
  with the new numbers. If it falls below 0.20, the paper says so; the
  decision rule does not change mid-stream.

### 7.3 Manuscript revision

- **S&P 500 series.** The Tier-2 panel is built by merging the shipped Shiller
  GSPC series into the fetched panel before de-duplication, so the longer
  history wins the US key. This keeps the flagship 1871– series, keeps the
  tier table's "S&P 500 row reproducible in both tiers" statement true, and
  avoids silently replacing a 155-year series with a 76-year one.
- **F4 case panel.** De-duplication keeps one series per market key, so
  QQQ/SPY never enter the T1 cross-section. F4 is therefore built from a
  separate three-symbol case panel (`QQQ.US`, `KS11.INDX`, `N225.INDX`)
  evaluated outside the cross-section, as the research design already
  specifies. The case panel does not change T1–T7.
- **No silent truncation.** `make_paper.py` currently prints only `head(40)`
  of each table. T1, T5 and T6 are printed in full in an appendix (small font,
  continuing pages) or, if that is unreadable, as a compact summary plus an
  explicit "full table in `results/tier2/tables/…csv`" line. A table may never
  show fewer rows than its own `nrows` claim without saying so.
- §5 Data: replace the rate-limit paragraph with the measured panel
  description — symbols requested, symbols returned, series kept, market
  composition, date range. Market composition is stated exactly (national
  markets, regional aggregates, US sector exposures) rather than rounded up to
  "15+ markets".
- §6 Results: rewrite against the real cross-section. KOSPI and Nikkei become
  estimates; if either fails cleaning, the paper says why. The v0.1.0 sentence
  claiming Nikkei is absent from the cache is removed — it was false.
- Abstract, §1 and §9: re-calibrate every claim that depended on sample size.
  The claim "the gain is real, small and sign-unstable" must be re-checked
  against the measured dispersion, not carried over.
- Appendix C: keep the failed drift hypothesis and the monthly L=200 bug;
  replace the "coverage limit" entry with the true account of the fetch error
  and its correction.

### 7.4 References and front matter

- Verify all nine references against public sources. Fill in first names,
  years, venues and identifiers. Where a field cannot be verified, mark it
  `[unverified]` rather than invent it.
- Unify in-text citations to author-year with the full author list on first
  mention; no bare surnames that differ from the reference entry.
- Title page: title, author, "Independent researcher", date, JEL codes,
  keywords, and a correspondence line. JEL codes proposed: **G11** (portfolio
  choice), **G12** (asset pricing), **D14** (household saving). The author
  confirms or replaces them; the PDF does not carry an email address unless
  the author supplies one, and `docs/submission.md` leaves that field for the
  author to fill.

### 7.5 English editing pass

- One pass over every section for tense consistency, claim calibration,
  paragraph openings, and repeated sentence templates.
- Target: publication-grade prose at 4,000–5,000 words, not a longer paper.
  Length is not a goal; readability is.
- The pass may not add empirical claims or numbers.

### 7.6 SSRN package and release

- `docs/submission.md`: title, abstract (plain text), JEL codes, keywords,
  author block, category suggestion, data-availability statement, and the
  exact commands that regenerate the PDF.
- `CHANGELOG.md`: v0.2.0 entry stating that v0.1.0 misattributed a model-API
  429 to EODHD, that the full panel was subsequently fetched, and that the
  cross-section was recomputed.
- Version bump to 0.2.0 in `CITATION.cff` and README citation block; new tag
  `v0.2.0`; push commits and tag; `git status --short` clean.
- README data-tier table updated to the measured counts.

## 8. Verification (mechanical)

1. `pytest tests/ -q` exits 0; new tests cover the fetch report, the
   no-false-claim invariant, the tier-directory split, and reference
   completeness.
2. `results/tables/t0_fetch.csv` exists with one row per universe symbol and
   at least 60 rows with HTTP 200.
3. `results/tier2/tables/t1_series.csv` has at least 40 rows after cleaning
   (design target 60+; if fewer, the abstract states the measured count and
   this criterion is reported as missed, not silently relaxed).
4. `grep -riE 'rate.?limit|429'` over `paper/`, `README.md`, `data/README.md`
   and `docs/replication.md` returns only the corrected account (the
   `CHANGELOG.md` correction and any code comment about HTTP retry are
   allowed).
5. `paper/main.pdf` builds deterministically from `results/tier2/`, embeds
   F1–F4, has no `{{` tokens, prints T1/T5/T6 without silent row loss, and its
   P2 status matches the tier-2 `p2_validation.csv`.
6. Every reference entry has author, year, title and venue/identifier, or an
   explicit `[unverified]` marker; zero entries with a missing year.
7. `docs/submission.md` contains every SSRN field; `CHANGELOG.md` contains the
   correction.
8. Public repo pushed at tag `v0.2.0`; clean clone installs, passes Tier-1
   tests, and rebuilds the committed PDF from the committed tier-2 CSVs.

## 9. Decisions taken after the builder check

These were open in v1 of this document and are settled here as builder calls.
The author may override any of them before approval.

- **Tier layout** — `results/` is Tier 1; `results/tier2/` is Tier 2 evidence.
  This resolves the conflict between `test_reproduce.py` (byte-compares Tier 1)
  and the manuscript (needs Tier 2). It also retires the two hard-coded P2
  CSVs in favour of one per tier.
- **Shiller merge** — the shipped GSPC series joins the Tier-2 panel before
  de-duplication, so the 1871– history wins the US key. Without this, Tier 2
  would silently shorten the flagship series from 155 to 76 years.
- **F4 case panel** — built from QQQ/KS11/N225 outside the cross-section.
  De-duplication is a cross-section rule, not a case-study rule; the research
  design already names these three for F4.
- **Table printing** — no `head(40)`. Full tables in an appendix, or a summary
  with an explicit pointer to the CSV. Silent truncation is an A2 violation.
- **Market wording** — state the exact composition (national markets, regional
  aggregates, US sectors); do not round up to "15+ markets".
- **Correction disclosure** — the default is a public `CHANGELOG.md` entry
  naming the misattribution. This is the author's reputational call, flagged
  in the approval message.

## 10. Left to the builder

- Exact wording of the corrected §5 paragraph and the Appendix C entry.
- Whether to keep or drop a symbol that returns 200 but fails cleaning for a
  borderline reason; the cleaning rules decide, the builder reports.
- JEL codes if the author does not override the proposed G11/G12/D14.
- The precise English edits, subject to the calibration rule in §7.5.
- Whether `t0_fetch.csv` is produced by the fetcher or a separate verifier;
  either is acceptable if it is committed and referenced by the paper.
