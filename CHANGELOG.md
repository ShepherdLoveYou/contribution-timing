# Changelog

All notable changes to this repository. Versions are tagged on
`feat/decomposition-paper`.

## Distribution — 2026-12-03

The SSRN submission was abandoned. v0.2.0 is published as an open-access
GitHub release with the manuscript PDF attached; the repository is public and
`CITATION.cff` points to it. The archived SSRN form fields remain in
`docs/submission.md` for provenance only.

The manuscript was rebuilt on Typst (open source, Apache-2.0) instead of
ReportLab. Math is typeset with New Computer Modern, tables use content-aware
column widths with repeating headers and captions, headings no longer sit at
page bottoms, and the reference list uses hanging indents. Display equations
(P1/P2) are centred block math with upright tags. The rebuilt PDF is 15 pages.
Builds are byte-stable through a fixed `SOURCE_DATE_EPOCH`, and CI installs
Typst 0.15.1 before running the reproduction tests.

## v0.2.0 — 2026-12-02

Correction release. The evidence base is replaced and the v0.1.0 account of
why it was thin is withdrawn.

### Corrected

- **v0.1.0 misattributed a model-API error to the data vendor.** The
  manuscript, `README.md` and `docs/replication.md` stated that the Tier-2
  panel held only three series because the EODHD API was rate-limited. That
  was false: the correction remains, but its forensic detail is the author's
  account. The author reports that the HTTP 429 that interrupted the build
  came from the WorkBuddy model API, with a payload carrying a request id and
  suggesting switching models; no such payload is archived in the tree, so
  those details are not independently verifiable. The author likewise reports
  that the EODHD token returned HTTP 200 for the named symbols throughout; the
  committed audit records a valid JSON history for all 72 symbols.
- **Full fetch.** `scripts/fetch_eodhd.py` was run over the complete
  72-symbol universe. `results/tier2/tables/t0_fetch.csv` records 72 symbols
  requested and 72 returning a valid history, with no symbol backfilled.
- **Recomputation.** Cleaning keeps 54 of the 72 series and drops 18: 16 are
  duplicate listings of a market already represented by a longer history and
  2 fail the extreme-ratio screen (`BVSP.INDX`, `IYT.US`). T1–T7, T2b, F4 and
  the P2 comparison were recomputed on the kept panel; the manuscript was
  rebuilt from `results/tier2/` and every claim in the abstract, §1, §5, §6,
  §9 and Appendix C was recalibrated to the measured dispersion. The P2
  maximum relative error on the new panel is 6.6147, above the pre-specified
  0.20 stop condition, so P2 remains a heuristic rather than a validated
  approximation.
- **Documentation.** `README.md`, `data/README.md` and `docs/replication.md`
  now report the measured counts and the corrected account; Appendix C of the
  paper records the misattribution as a failed claim.

### Changed

- `scripts/make_paper.py` and `scripts/make_paper_assets.py` read the single
  `p2_validation.csv` from the `CT_OUT` tree (default `results/tier2`); the
  second P2 CSV is retired. `make_paper_assets.py` skips a table that the
  tree does not contain instead of aborting.
- `docs/submission.md` added with every field the SSRN form asks for.
- `CITATION.cff` and the README citation block bumped to 0.2.0.

## v0.1.0 — 2026-12-02

First public release: the P1 covariance identity and C1 sign corollary, the
five seeded simulation blocks S1–S5, the placebo distribution, Tier-1
reproduction from the shipped Shiller and FRED data, the manuscript build, and
the cross-market tables computed on the three-series Tier-2 snapshot then
available.
