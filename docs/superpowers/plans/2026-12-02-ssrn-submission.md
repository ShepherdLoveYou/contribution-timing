# SSRN Submission Readiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the working paper submittable to SSRN by replacing the false "EODHD rate limit" account with a real 72-symbol panel, recomputing the evidence, correcting and editing the manuscript, and releasing v0.2.0.

**Architecture:** Keep `results/` as the token-free Tier-1 canonical set and write Tier-2 evidence to `results/tier2/`. The manuscript is built from `results/tier2/` by `scripts/make_paper.py`, which resolves every numeric token from a CSV. A fetch report (`t0_fetch.csv`) becomes the auditable evidence that replaces the false claim. Estimators are frozen; only inputs and prose change.

**Tech Stack:** Python 3.13, numpy, pandas, matplotlib, pytest, ReportLab, requests. No TeX.

**Spec:** `docs/superpowers/specs/2026-12-02-ssrn-submission-design.md`

## Global Constraints

- Monthly primary, `L=10`, `R=2`, `min_obs=60`, price-only primary. Do not change estimators.
- `data/eodhd/` stays git-ignored; never commit prices or tokens.
- `results/` = Tier 1; `results/tier2/` = Tier 2. Tier-1 tests must pass without a token.
- P2 status is whatever the tier-2 `p2_validation.csv` says at the 0.20 threshold.
- No hand-typed empirical number in `paper/main.md`; every number resolves from a CSV.
- No fabricated bibliographic metadata; unverifiable fields are marked `[unverified]`.
- PDF must stay byte-deterministic and embed F1–F4.

## Review Focus

- A 55-row table overflowing a ReportLab frame: use `LongTable`, not `Table`, for full tables.
- Symbol-to-filename mapping (`GSPC.INDX` → `GSPC.json`) in the fetch report.
- A symbol that returns 200 but has too little history: it is dropped by cleaning and counted, never backfilled.
- Tier-2 default path accidentally breaking the Tier-1 byte-comparison test.
- P2 prose drifting from the CSV when the new panel changes the error.

---

### Task 1: Tier output layout and one P2 source

**Files:**
- Create: `src/ct/paths.py`, `tests/test_layout.py`
- Modify: `scripts/run_all.py:73`, `scripts/make_paper.py:33-35,49-65,150-190`

**Interfaces:**
- Produces: `paths.default_out(tier: int) -> Path` — `results/` for tier 1, `results/tier2/` for tier 2; `ValueError` otherwise.
- `make_paper` reads one `p2_validation.csv` from `CT_OUT/tables`, never `p2_validation_tier2.csv`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_layout.py
import pytest
from ct.paths import default_out

def test_tier1_is_results():
    assert default_out(1).parts[-1] == "results"

def test_tier2_is_results_tier2():
    assert default_out(2).parts[-2:] == ("results", "tier2")

def test_bad_tier_raises():
    with pytest.raises(ValueError):
        default_out(3)

def test_make_paper_has_one_p2_source():
    from pathlib import Path
    src = Path("scripts/make_paper.py").read_text(encoding="utf-8")
    assert "p2_validation_tier2" not in src
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_layout.py -q`
Expected: FAIL — `ModuleNotFoundError: ct.paths`

- [ ] **Step 3: Implement `default_out`**

```python
# src/ct/paths.py
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def default_out(tier: int) -> Path:
    if tier == 1:
        return ROOT / "results"
    if tier == 2:
        return ROOT / "results" / "tier2"
    raise ValueError(f"tier must be 1 or 2, got {tier}")
```

In `scripts/run_all.py`, replace the `out = Path(os.environ.get("CT_OUT", str(ROOT / "results")))` line with `default_out(tier)`. In `scripts/make_paper.py`, set `TABLES = ROOT / os.environ.get("CT_OUT", "results") / "tables"`, delete `p2_validation_tier2` from `TABLE_COLS`, and make `p2_lines`/`p2:max_rel` read only `DATA["p2_validation"]`.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_layout.py tests/test_reproduce.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/ct/paths.py tests/test_layout.py scripts/run_all.py scripts/make_paper.py
git commit -m "refactor: split tier-1 and tier-2 output paths"
```

---

### Task 2: Fetch report

**Files:**
- Create: `scripts/verify_panel.py`, `tests/test_verify_panel.py`
- Output: `results/tables/t0_fetch.csv`

**Interfaces:**
- Produces: `verify_panel.build_report(panel_dir: Path, universe: dict[str, tuple[str, str]]) -> pd.DataFrame` with columns `symbol,status,first,last,rows,bytes,error`; `status` is `ok`, `missing`, or `invalid`.
- CLI: `python scripts/verify_panel.py --dir data/eodhd --out results/tables/t0_fetch.csv`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_verify_panel.py
import json
from pathlib import Path
from scripts.verify_panel import build_report

UNIVERSE = {"GSPC.INDX": ("US", "index"), "N225.INDX": ("JP", "index")}

def test_report_marks_ok_missing_invalid(tmp_path):
    (tmp_path / "GSPC.json").write_text(json.dumps({
        "symbol": "GSPC", "market": "US", "kind": "index",
        "dates": ["2020-01-31", "2020-02-29", "2020-03-31"],
        "close": [100.0, 101.0, 102.0]}), encoding="utf-8")
    (tmp_path / "N225.json").write_text("{not json", encoding="utf-8")
    df = build_report(tmp_path, UNIVERSE)
    assert set(df["symbol"]) == {"GSPC.INDX", "N225.INDX"}
    g = df.set_index("symbol")
    assert g.loc["GSPC.INDX", "status"] == "ok"
    assert g.loc["GSPC.INDX", "rows"] == 3
    assert g.loc["N225.INDX", "status"] == "invalid"

def test_report_marks_missing_file(tmp_path):
    df = build_report(tmp_path, UNIVERSE)
    assert (df["status"] == "missing").all()
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_verify_panel.py -q`
Expected: FAIL — no module `scripts.verify_panel`.

- [ ] **Step 3: Implement `build_report` and the CLI**

For each universe symbol, open `panel_dir / f"{symbol.split('.')[0]}.json"`. Missing file → `status="missing"`, `error="file not found"`. Unparseable or missing `dates`/`close` → `invalid` with the exception text. Otherwise `ok`, `first=dates[0]`, `last=dates[-1]`, `rows=len(dates)`, `bytes=path.stat().st_size`. Write the frame with `float_format="%.12g"`, `lineterminator="\n"`.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_verify_panel.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/verify_panel.py tests/test_verify_panel.py
git commit -m "feat: add fetch report for the Tier-2 panel"
```

---

### Task 3: Tier-2 loader with Shiller merge

**Files:**
- Modify: `src/ct/data.py` (append `load_tier2`), `scripts/run_all.py:77`
- Test: `tests/test_data.py`

**Interfaces:**
- Produces: `data.load_tier2(path: str = EODHD_DIR, shiller_path: str = SHILLER_PATH, freq: str = "M") -> dict[str, Panel]`. Loads EODHD, then replaces `GSPC` with the Shiller panel whenever the Shiller history is at least as long.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_data.py (append)
import json
from ct.data import load_tier2

def test_tier2_keeps_longer_shiller_history(tmp_path):
    eod = tmp_path / "eod"; eod.mkdir()
    (eod / "GSPC.json").write_text(json.dumps({
        "symbol": "GSPC", "market": "US", "kind": "index",
        "dates": ["1990-01-31", "1990-02-28"], "close": [300.0, 310.0]}))
    (eod / "SPY.json").write_text(json.dumps({
        "symbol": "SPY", "market": "US", "kind": "etf",
        "dates": ["1993-01-29", "1993-02-26"], "close": [40.0, 41.0]}))
    sh = tmp_path / "sh.csv"
    sh.write_text("Date,SP500\n1871-01-01,4.44\n1871-02-01,4.50\n", encoding="utf-8")
    out = load_tier2(path=str(eod), shiller_path=str(sh))
    assert out["GSPC"].dates[0].startswith("1871")
    assert "SPY" in out
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_data.py::test_tier2_keeps_longer_shiller_history -q`
Expected: FAIL — `ImportError: cannot import name 'load_tier2'`.

- [ ] **Step 3: Implement `load_tier2`**

```python
def load_tier2(path: str = EODHD_DIR, shiller_path: str = SHILLER_PATH,
               freq: str = "M") -> dict[str, Panel]:
    panels = load_eodhd_dir(path, freq=freq)
    shiller = load_shiller(shiller_path)
    current = panels.get("GSPC")
    if current is None or len(shiller.price) >= len(current.price):
        panels["GSPC"] = shiller
    return panels
```

In `run_all.py`, tier 2 uses `data.load_tier2()` instead of `data.load_eodhd_dir(freq="M")`.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_data.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/ct/data.py tests/test_data.py scripts/run_all.py
git commit -m "feat: merge Shiller history into the Tier-2 panel"
```

---

### Task 4: F4 case panel

**Files:**
- Modify: `src/ct/empirical.py` (append `case_panel`), `src/ct/figures.py:78`, `scripts/run_all.py:120`
- Test: `tests/test_case_panel.py`

**Interfaces:**
- Produces: `empirical.case_panel(panels, cfg, symbols=("QQQ.US", "KS11.INDX", "N225.INDX")) -> pd.DataFrame` with columns `symbol, improvement, corr, p, years, n`; missing symbols are omitted.
- `figures.f4_case_panel(case: pd.DataFrame, path: str) -> None`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_case_panel.py
import numpy as np
from ct.empirical import case_panel
from ct.types import Config, Panel

def _panel(sym, n=120, drift=0.004):
    rng = np.random.default_rng(1)
    P = 100 * np.exp(np.cumsum(rng.normal(drift, 0.04, n)))
    dates = tuple(f"20{10 + i // 12:02d}-{i % 12 + 1:02d}-01" for i in range(n))
    return Panel(sym, dates, P, None, "US", "etf")

def test_case_panel_uses_requested_symbols_and_omits_missing():
    panels = {"QQQ.US": _panel("QQQ.US"), "KS11.INDX": _panel("KS11.INDX")}
    df = case_panel(panels, Config(), symbols=("QQQ.US", "KS11.INDX", "N225.INDX"))
    assert list(df["symbol"]) == ["QQQ.US", "KS11.INDX"]
    assert np.isfinite(df["improvement"]).all()
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_case_panel.py -q`
Expected: FAIL — no `case_panel`.

- [ ] **Step 3: Implement `case_panel` and update F4**

Reuse `below_ma`, `schedule`, `factors` on `P[cfg.L-1:]` exactly as `_base_rows` does, but without `clean` and without de-duplication. In `figures.f4_case_panel`, bar each row by symbol, colour positive `#2166ac` and negative `#b2182b`, and if the frame is empty draw the text "case panel unavailable". In `run_all.py`, build `case = empirical.case_panel(panels, CFG)` and pass it to F4.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_case_panel.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/ct/empirical.py src/ct/figures.py tests/test_case_panel.py scripts/run_all.py
git commit -m "feat: build F4 from a dedicated case panel"
```

---

### Task 5: No silent table truncation

**Files:**
- Modify: `scripts/make_paper.py:228-240`
- Test: `tests/test_paper.py`

**Interfaces:**
- Produces: `table_rows(name: str, limit: int | None = None) -> tuple[list[list[str]], int]` (rows, total) and `table_note(name: str, shown: int, total: int) -> str`.
- `generated_table` prints every T1 row; T5/T6 may cap at 40 but must print the note "Showing 40 of N rows; full table in results/tables/…csv".

- [ ] **Step 1: Write the failing test**

```python
# tests/test_paper.py (append)
import pandas as pd

def test_truncation_is_disclosed(monkeypatch):
    cols = mp.TABLE_COLS["t5_windows"]
    df = pd.DataFrame({c: range(100) for c in cols})
    monkeypatch.setitem(mp.DATA, "t5_windows", df)
    rows, total = mp.table_rows("t5_windows", limit=40)
    assert len(rows) == 40 and total == 100
    note = mp.table_note("t5_windows", 40, 100)
    assert "40 of 100" in note and "full table" in note

def test_t1_prints_every_row():
    rows, total = mp.table_rows("t1_series")
    assert len(rows) == total

def test_long_table_is_used():
    from reportlab.platypus import LongTable
    assert isinstance(mp.make_table(["a"], [["1"]]), LongTable)
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_paper.py::test_truncation_is_disclosed -q`
Expected: FAIL — no `table_rows`.

- [ ] **Step 3: Implement `table_rows`, `table_note`, and `LongTable`**

Import `LongTable` from `reportlab.platypus`. `table_rows` builds all cells, then applies `limit`. `generated_table` calls `table_rows(name)` for `t1_series` and `table_rows(name, 40)` for `t5_windows`/`t6_placebo`, and appends `table_note(...)`. `make_table` uses `LongTable` so a 55-row table splits across pages instead of overflowing.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_paper.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/make_paper.py tests/test_paper.py
git commit -m "fix: disclose table truncation and allow long tables to paginate"
```

---

### Task 6: Acquire the panel and recompute the evidence

**Files:**
- Output: `results/tables/t0_fetch.csv`, `results/tier2/tables/*.csv`, `results/tier2/figures/*`
- Test: `tests/test_tier2_evidence.py`

**Interfaces:**
- Consumes: Tasks 1–4.
- Produces: the tier-2 evidence the manuscript reads.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_tier2_evidence.py
import pandas as pd

def test_fetch_report_has_60_ok_rows():
    df = pd.read_csv("results/tables/t0_fetch.csv")
    assert (df["status"] == "ok").sum() >= 60

def test_tier2_cross_section_at_least_40():
    df = pd.read_csv("results/tier2/tables/t1_series.csv")
    assert len(df) >= 40
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_tier2_evidence.py -q`
Expected: FAIL — file not found.

- [ ] **Step 3: Fetch, report, recompute**

```bash
EODHD_TOKEN=<author token> .venv/Scripts/python.exe scripts/fetch_eodhd.py
.venv/Scripts/python.exe scripts/verify_panel.py --dir data/eodhd --out results/tables/t0_fetch.csv
CT_TIER=2 CT_OUT=results/tier2 .venv/Scripts/python.exe scripts/run_all.py
```

Record in `progress.md`: symbols requested, HTTP 200 count, series kept, P2 max relative error. Do not edit the manuscript yet.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_tier2_evidence.py -q`
Expected: PASS, or a documented miss if fewer than 60 symbols returned usable history. A miss is reported, not fixed by backfilling.

- [ ] **Step 5: Commit**

```bash
git add results/tables/t0_fetch.csv results/tier2
git commit -m "data: fetch the full Tier-2 panel and recompute the evidence"
```

---

### Task 7: Correct and recalibrate the manuscript

**Files:**
- Modify: `paper/main.md` (§Abstract, §1, §5, §6, §9, Appendix C, References)
- Test: `tests/test_manuscript_claims.py`, `tests/test_paper.py`

**Interfaces:**
- Consumes: `results/tier2/tables/t1_series.csv`, `results/tier2/tables/p2_validation.csv`.
- Produces: prose whose claims match the measured panel; `test_paper.py` no longer hard-codes 3.4576/6.6147.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_manuscript_claims.py
import re
from pathlib import Path
import pandas as pd

MD = Path("paper/main.md").read_text(encoding="utf-8")

def test_false_rate_limit_sentence_gone():
    assert "before the API rate limit reset" not in MD
    assert "Neither series is present" not in MD

def test_kospi_and_nikkei_are_estimated_or_explained():
    assert "KOSPI" in MD and "Nikkei" in MD
    assert "pre-registered counterexample" not in MD

def test_every_reference_has_a_year():
    block = MD.split("## References", 1)[1].split("## Appendix A", 1)[0]
    entries = [l for l in block.splitlines() if l.strip()]
    assert len(entries) >= 9
    assert all(re.search(r"\b(19|20)\d{2}\b", l) for l in entries)

def test_abstract_reports_measured_count():
    n = len(pd.read_csv("results/tier2/tables/t1_series.csv"))
    abstract = MD.split("## Abstract", 1)[1].split("## 1. Introduction", 1)[0]
    assert str(n) in abstract
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_manuscript_claims.py -q`
Expected: FAIL on the rate-limit and Nikkei assertions.

- [ ] **Step 3: Rewrite the affected passages**

- §5: state symbols requested, HTTP 200 count, series kept, market composition, date range. Delete the rate-limit paragraph. Keep price-only and the tier split.
- §6: rewrite the cross-section paragraph against the measured `n`, median, min, max, negative count. Name KOSPI and Nikkei only with their measured values or an explicit cleaning reason.
- Abstract/§1/§9: replace any sample-size-dependent claim with the measured one; the abstract must contain the integer `n` from `t1_series.csv`.
- Appendix C: replace "coverage limit" with the true account of the fetch error and correction.
- References: complete every entry (author, year, title, venue/identifier); mark unverifiable fields `[unverified]`.
- Title block: add JEL codes `G11, G12, D14` and four keywords.
- One editing pass over §2, §3, §4, §7 and §8 for tense consistency, paragraph openings and claim calibration. The pass may not add numbers or claims.
- In `tests/test_paper.py`, replace the hard-coded P2 numbers with a read of `results/tier2/tables/p2_validation.csv` and assert `heuristic` appears exactly when `rel_error.abs().max() >= 0.20`.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_manuscript_claims.py tests/test_paper.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add paper/main.md tests/test_manuscript_claims.py tests/test_paper.py
git commit -m "docs: correct the data account and recalibrate the manuscript"
```

---

### Task 8: SSRN package and repository corrections

**Files:**
- Create: `docs/submission.md`, `CHANGELOG.md`
- Modify: `README.md`, `data/README.md`, `docs/replication.md`, `CITATION.cff`
- Test: `tests/test_release_docs.py`

**Interfaces:**
- Produces: every SSRN form field in one file; a public correction entry; documentation that no longer repeats the false claim.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_release_docs.py
from pathlib import Path

def test_submission_has_required_fields():
    t = Path("docs/submission.md").read_text(encoding="utf-8")
    for field in ("Title", "Abstract", "JEL", "G11", "Keywords", "Data availability"):
        assert field in t, field

def test_changelog_records_the_correction():
    t = Path("CHANGELOG.md").read_text(encoding="utf-8")
    assert "v0.2.0" in t and "EODHD" in t
    assert "429" in t or "misattribut" in t

def test_docs_drop_the_false_claim():
    for p in ("README.md", "data/README.md", "docs/replication.md"):
        assert "before the API rate limit reset" not in Path(p).read_text(encoding="utf-8")
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_release_docs.py -q`
Expected: FAIL — files missing.

- [ ] **Step 3: Write the documents**

- `docs/submission.md`: title, plain-text abstract, JEL `G11, G12, D14`, keywords, author block, category suggestion, data-availability statement, exact rebuild commands, and an empty `Correspondence email:` field for the author.
- `CHANGELOG.md`: v0.2.0 entry naming the v0.1.0 misattribution, the full fetch, and the recomputation.
- README/data README/replication: replace the rate-limit account with the measured counts; update the tier table and the citation version to 0.2.0.
- `CITATION.cff`: version 0.2.0, date-released 2026-12-02.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe -m pytest tests/test_release_docs.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/submission.md CHANGELOG.md README.md data/README.md docs/replication.md CITATION.cff tests/test_release_docs.py
git commit -m "docs: add SSRN package and record the data correction"
```

---

### Task 9: Final PDF, full verification, release v0.2.0

**Files:**
- Modify: `tests/test_paper.py` (tier-2 build test), `paper/main.pdf`, `results/tier2/run_manifest.json`
- Tag: `v0.2.0`

**Interfaces:**
- Consumes: Tasks 6–8.
- Produces: the released PDF and tag.

- [ ] **Step 1: Write the failing build test**

```python
# tests/test_paper.py (append)
import os, subprocess, sys
from pypdf import PdfReader

def test_pdf_builds_from_tier2(tmp_path):
    env = {**os.environ, "CT_OUT": "results/tier2", "CT_PAPER_OUT": str(tmp_path / "main.pdf")}
    subprocess.run([sys.executable, "scripts/make_paper.py"], check=True, env=env, timeout=600)
    p = tmp_path / "main.pdf"
    assert p.stat().st_size > 40_000
    r = PdfReader(p)
    assert sum(len(pg.images) for pg in r.pages) >= 4
    assert "{{" not in "".join(pg.extract_text() or "" for pg in r.pages)
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe -m pytest tests/test_paper.py::test_pdf_builds_from_tier2 -q`
Expected: FAIL if the PDF still reads Tier 1 or misses figures.

- [ ] **Step 3: Build and verify**

```bash
CT_OUT=results/tier2 .venv/Scripts/python.exe scripts/make_paper.py
.venv/Scripts/python.exe -m pytest tests/ -q
```

Then check: PDF > 40 KB, four images, no `{{`, P2 status matches the tier-2 CSV, T1 row count matches the PDF's stated `nrows`.

- [ ] **Step 4: Release**

```bash
git add paper/main.pdf results/tier2/run_manifest.json tests/test_paper.py
git commit -m "release: build v0.2.0 manuscript from the full panel"
git tag -a v0.2.0 -m "SSRN submission release"
git push origin feat/decomposition-paper
git push origin v0.2.0
```

- [ ] **Step 5: Clean-clone verification**

```bash
git clone https://github.com/ShepherdLoveYou/contribution-timing.git /tmp/ct-v02
cd /tmp/ct-v02 && git checkout v0.2.0
uv venv .venv --python 3.13 && uv pip install --python .venv/Scripts/python.exe -e ".[dev]"
.venv/Scripts/python.exe -m pytest tests/ -q
```

Expected: all Tier-1 tests pass; the committed tier-2 evidence is present; `paper/main.pdf` is committed.
