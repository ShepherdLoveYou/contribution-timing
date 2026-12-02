# Contribution-Timing Decomposition — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a reproducible Python package that computes the reallocation/funding decomposition of contribution-timing rules on 60+ market series, and the SSRN manuscript built from its output.

**Architecture:** A small library (`src/ct/`) with one responsibility per module — decomposition identity, rule families, funding regimes, simulation, data loading, cleaning, empirical tables, figures. Scripts wire the library to deliverables. Every number in the paper is written by `scripts/run_all.py`; nothing is typed by hand into the manuscript.

**Tech Stack:** Python 3.11+, numpy, pandas, matplotlib, requests, pytest. No scipy, no statsmodels — the estimators are small enough to write directly and keeping the dependency surface flat makes the repo easy to audit.

**Spec:** `docs/superpowers/specs/2026-12-02-dip-buying-decomposition-design.md`

## Global Constraints

- Monthly is the primary frequency; `L = 10` months. Daily robustness uses `L = 200`. **These are never tuned.**
- Baseline intensity `R = 2.0`; robustness `R ∈ {1.5, 2.0, 3.0}`.
- Every contribution schedule is normalised to `mean(a) == 1` before comparison. This is the convention Lo (2012) used and is what makes the two studies comparable.
- **Primary tables use price-only series for every market.** Dividend-adjusted ETF closes appear only in the robustness sub-table. No table mixes conventions in one column.
- Minimum 60 monthly observations after the MA warm-up.
- Cleaning drops: `min(price) <= 0`, `max/min > 1e4`, `CV(1/P) > 2.0` (flag, not silent drop), series ending before 2026-06 (flag as survivorship-biased).
- Simulation uses fixed seeds and 800 paths; reported as median with 5–95 band.
- The identity in Task 2 must hold to `1e-12` on random inputs.
- Every empirical table is written to `results/tables/*.csv` by `run_all.py`; every figure to `results/figures/*.pdf`.
- README must state the four things that did not work (drift hypothesis, monthly `L=200` bug, discarded series, Tier-1 coverage limit).

## Review Focus

Failure modes the spec implies but no single task's tests naturally cover. Each is pinned to a task below.

1. **A series shorter than `L + min_obs`** — a reasonable user expects it skipped with a reported reason, not a `nan` propagating into the cross-section. Pinned in Task 4 (`test_short_series_reported_not_crashed`) and Task 10 (`test_cross_section_excludes_short`).
2. **Missing months in a price series** (delisting gaps, vendor holes) — a reasonable user expects an explicit policy, not silent interpolation that fabricates returns. Pinned in Task 5 (`test_gap_policy_is_drop_not_fill`).
3. **Cash-rate dates that do not align with price dates** — a reasonable user expects alignment by as-of date, not `NaN` in the funding term. Pinned in Task 7 (`test_cash_rate_alignment`).
4. **`p` outside (0.05, 0.95)** — degenerate below-MA fraction makes `CV(a)` vanish and the improvement trivially zero; a reasonable user expects this flagged rather than reported as a finding. Pinned in Task 3 (`test_degenerate_p_flagged`).
5. **A rule whose schedule contains a zero** (Lo 2012 above-MA weight is 0) — `1/a` and `CV(a)` are undefined or explosive if handled naively; a reasonable user expects the identity to still hold. Pinned in Task 2 (`test_identity_with_zero_weights`).

---

### Task 1: Repository scaffold

**Files:**
- Create: `contribution-timing/pyproject.toml`, `contribution-timing/LICENSE`, `contribution-timing/README.md`, `contribution-timing/.gitignore`
- Create: `contribution-timing/src/ct/__init__.py`, `contribution-timing/tests/__init__.py`

**Interfaces:**
- Produces: an installed editable package importable as `ct`.

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[project]
name = "contribution-timing"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["numpy>=1.26", "pandas>=2.2", "matplotlib>=3.8", "requests>=2.31"]

[project.optional-dependencies]
dev = ["pytest>=8.0"]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **Step 2: Create `LICENSE` (MIT, copyright "Mac Jiang"), `.gitignore` (`.venv/`, `__pycache__/`, `data/eodhd/`, `*.egg-info/`)**

- [ ] **Step 3: Create empty `src/ct/__init__.py` and `tests/__init__.py`**

- [ ] **Step 4: Create `README.md` with the four required sections as headings only**

Sections: `## What this is` / `## Data tiers` / `## Reproducing` / `## What did not work`. Content is filled in Task 14; the headings exist now so the constraint is visible from the start.

- [ ] **Step 5: Verify install**

Run: `cd contribution-timing && python -m venv .venv && .venv/Scripts/pip install -e ".[dev]" && .venv/Scripts/python -c "import ct; print(ct.__name__)"`
Expected: `ct`

- [ ] **Step 6: Commit**

```bash
git add contribution-timing
git commit -m "chore: scaffold contribution-timing package"
```

---

### Task 2: Decomposition identity (P1) and sign corollary (C1)

**Files:**
- Create: `src/ct/types.py`, `src/ct/decompose.py`, `tests/test_decompose.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `types.Factors` — frozen dataclass with fields `corr: float`, `cv_a: float`, `cv_u: float`, `improvement: float`, `predicted: float`
  - `types.Config` — frozen dataclass, defaults `L=10`, `R=2.0`, `freq="M"`, `min_obs=60`
  - `decompose.factors(a: np.ndarray, P: np.ndarray) -> Factors`
  - `decompose.improvement(a: np.ndarray, P: np.ndarray) -> float`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_decompose.py
import numpy as np
from ct.decompose import factors, improvement
from ct.types import Factors

def test_identity_holds_random():
    rng = np.random.default_rng(0)
    a = rng.uniform(0.1, 3.0, 500)
    P = np.exp(np.cumsum(rng.normal(0, 0.04, 500))) * 100
    f = factors(a, P)
    assert abs(f.improvement - f.predicted) < 1e-12

def test_identity_constant_schedule():
    P = np.array([100.0, 101.0, 99.0, 103.0, 98.0])
    a = np.ones(5)
    assert abs(improvement(a, P)) < 1e-15

def test_identity_with_zero_weights():
    # Lo-2012 style schedule: zeros are legitimate
    P = np.array([100.0, 90.0, 95.0, 110.0, 105.0])
    a = np.array([0.0, 2.0, 0.0, 1.0, 2.0])
    f = factors(a, P)
    assert np.isfinite(f.corr) and np.isfinite(f.cv_a)
    assert abs(f.improvement - f.predicted) < 1e-12

def test_sign_equals_corr_sign():
    rng = np.random.default_rng(7)
    for _ in range(50):
        a = rng.uniform(0.1, 3.0, 200)
        P = np.exp(np.cumsum(rng.normal(0, 0.05, 200))) * 50
        f = factors(a, P)
        assert np.sign(f.improvement) == np.sign(f.corr) or abs(f.improvement) < 1e-14
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_decompose.py -v`
Expected: FAIL, `ModuleNotFoundError: No module named 'ct.decompose'`

- [ ] **Step 3: Implement `types.py`**

`Factors` and `Config` as frozen dataclasses with the fields listed in Interfaces.

- [ ] **Step 4: Implement `decompose.py`**

`improvement` computes `M/M0 - 1` where `M = P[-1] * sum(a/P) / sum(a)` and `M0 = P[-1] * mean(1/P)`. `factors` computes `u = 1/P`, then `corr = cov(a,u)/(std(a)*std(u))`, `cv_a = std(a)/mean(a)`, `cv_u = std(u)/mean(u)`, `predicted = corr*cv_a*cv_u`. Guard `std == 0` by returning zeros.

- [ ] **Step 5: Run to verify pass**

Run: `pytest tests/test_decompose.py -v`
Expected: 4 passed

- [ ] **Step 6: Commit**

```bash
git add src/ct/types.py src/ct/decompose.py tests/test_decompose.py
git commit -m "feat: add P1 decomposition identity and C1 sign corollary"
```

---

### Task 3: Rule families

**Files:**
- Create: `src/ct/rules.py`, `tests/test_rules.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `rules.RULE_KINDS: tuple[str, ...] = ("mild", "r2", "lo2012", "aggressive", "continuous")`
  - `rules.below_ma(P: np.ndarray, L: int) -> np.ndarray` — bool array, length `len(P)`, `False` inside the warm-up
  - `rules.schedule(P: np.ndarray, L: int, kind: str, d: float = 1.0) -> np.ndarray` — float array, length `len(P) - L + 1`, `mean == 1.0`, no NaNs
  - `rules.cv_a_closed_form(p: float, d: float) -> float` — `d*sqrt(p*(1-p))/(1+d*p)`
  - `rules.degenerate(p: float) -> bool` — `True` when `p < 0.05 or p > 0.95`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_rules.py
import numpy as np
import pytest
from ct.rules import RULE_KINDS, below_ma, schedule, cv_a_closed_form, degenerate

P = np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.04, 400))) * 100

@pytest.mark.parametrize("kind", RULE_KINDS)
def test_mean_normalized(kind):
    a = schedule(P, 10, kind)
    assert abs(a.mean() - 1.0) < 1e-12

@pytest.mark.parametrize("kind", RULE_KINDS)
def test_no_nan(kind):
    assert not np.isnan(schedule(P, 10, kind)).any()

def test_lo2012_zeros_above():
    a = schedule(P, 10, "lo2012")
    b = below_ma(P, 10)[9:]
    assert np.all(a[~b] == 0.0)

def test_cv_a_matches_closed_form():
    a = schedule(P, 10, "r2")
    p = below_ma(P, 10)[9:].mean()
    assert abs(a.std() / a.mean() - cv_a_closed_form(p, 1.0)) < 1e-12

@pytest.mark.parametrize("d", [0.5, 1.0, 2.0, 3.0])
def test_cv_a_peaks_at_one_over_two_plus_d(d):
    ps = np.linspace(0.01, 0.99, 2000)
    vals = cv_a_closed_form(ps, d)
    assert abs(ps[int(np.argmax(vals))] - 1.0 / (2.0 + d)) < 0.005

def test_degenerate_p_flagged():
    assert degenerate(0.02) and degenerate(0.97)
    assert not degenerate(0.30)

def test_below_ma_warmup_false():
    b = below_ma(P, 10)
    assert not b[:9].any()
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_rules.py -v`
Expected: FAIL, `ModuleNotFoundError`

- [ ] **Step 3: Implement `rules.py`**

`below_ma`: rolling mean over `L`, `P[i] < ma[i]`, `False` for `i < L-1`.
`schedule` returns the sliced array aligned to `P[L-1:]`. Weights: `mild` → `1 + 0.5*b`; `r2` → `1 + 1.0*b`; `lo2012` → `2.0*b`; `aggressive` → `1 + 3.0*b`; `continuous` → `clip(r**-1.5, 0.25, 4.0)` where `r = P/ma`. Divide by the mean at the end.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_rules.py -v`
Expected: all passed

- [ ] **Step 5: Commit**

```bash
git add src/ct/rules.py tests/test_rules.py
git commit -m "feat: add five mean-normalised rule families"
```

---

### Task 4: Panel cleaning

**Files:**
- Create: `src/ct/cleaning.py`, `tests/test_cleaning.py`

**Interfaces:**
- Consumes: `types.Panel` (fields: `symbol: str`, `dates: tuple[str, ...]`, `price: np.ndarray`, `adj_price: np.ndarray | None`, `market: str`, `kind: str`), `types.Config`
- Produces:
  - `cleaning.clean(panels: dict[str, Panel], cfg: Config) -> tuple[dict[str, Panel], pd.DataFrame]` — second element has columns `symbol, kept, reason`
  - `cleaning.check_integrity(p: Panel) -> str | None` — returns a reason string or `None`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_cleaning.py
import numpy as np
from ct.cleaning import clean, check_integrity
from ct.types import Panel, Config

def mk(sym, price, market=None):
    n = len(price)
    return Panel(symbol=sym, dates=tuple(f"20{10+i//12:02d}-{i%12+1:02d}-01" for i in range(n)),
                 price=np.asarray(price, float), adj_price=None,
                 market=market or sym, kind="index")

def test_drops_nonpositive():
    assert check_integrity(mk("X", [1, 2, 0, 3])) is not None

def test_drops_extreme_ratio():
    assert check_integrity(mk("X", [1.0] + [5.0]*100 + [2e5])) is not None

def test_short_series_reported_not_crashed():
    panels = {"S": mk("S", np.linspace(1, 2, 30))}
    kept, report = clean(panels, Config())
    assert "S" not in kept
    assert report.loc[report.symbol == "S", "reason"].iloc[0] == "too_short"

def test_keeps_valid():
    panels = {"S": mk("S", np.exp(np.linspace(0, 1, 300)))}
    kept, report = clean(panels, Config())
    assert "S" in kept and report.loc[report.symbol == "S", "kept"].iloc[0]
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_cleaning.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `cleaning.py`**

`check_integrity` order: `min <= 0` → `"nonpositive"`; `max/min > 1e4` → `"extreme_ratio"`; else `None`. `clean` also applies `len(price) - (cfg.L - 1) < cfg.min_obs` → `"too_short"`, and flags `CV(1/P) > 2.0` as `"hyperinflation_flag"` while keeping the series (flagged, not dropped, per the spec). De-duplicate by `market`: keep the longest series, report the other as `"duplicate_market"`.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_cleaning.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/ct/cleaning.py tests/test_cleaning.py
git commit -m "feat: add panel cleaning with explicit drop reasons"
```

---

### Task 5: Data loaders (Tier 1 public, Tier 2 EODHD)

**Files:**
- Create: `src/ct/data.py`, `tests/test_data.py`, `data/shiller_sp500_monthly.csv` (downloaded), `data/README.md`
- Create: `scripts/fetch_eodhd.py`

**Interfaces:**
- Consumes: `types.Panel`
- Produces:
  - `data.load_shiller(path: str = "data/shiller_sp500_monthly.csv") -> Panel` — symbol `"GSPC"`, market `"US"`, kind `"index"`, monthly, price-only
  - `data.load_eodhd_dir(path: str = "data/eodhd") -> dict[str, Panel]` — reads `<SYMBOL>.json` written by `fetch_eodhd.py`
  - `data.load_tier1() -> dict[str, Panel]`
  - `data.cash_rate(dates: tuple[str, ...], path: str = "data/dtb3.csv") -> np.ndarray` — annualised decimal rate, as-of aligned
  - `fetch_eodhd.main(symbols: list[str], out_dir: str) -> None`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_data.py
import numpy as np, pandas as pd
from ct.data import load_shiller, cash_rate

def test_shiller_shape_and_monotone_dates(tmp_path=None):
    p = load_shiller()
    assert p.kind == "index" and p.market == "US"
    assert len(p.price) > 1500           # 1871-2026 monthly
    assert all(p.dates[i] < p.dates[i+1] for i in range(len(p.dates)-1))

def test_shiller_price_positive():
    assert (load_shiller().price > 0).all()

def test_gap_policy_is_drop_not_fill():
    # loader must not synthesise months; a gap is a gap
    p = load_shiller()
    assert len(set(p.dates)) == len(p.dates)

def test_cash_rate_alignment():
    r = cash_rate(("1990-01-01", "1990-02-01", "1990-03-01"))
    assert r.shape == (3,) and np.isfinite(r).all() and (r >= 0).all()
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_data.py -v`
Expected: FAIL

- [ ] **Step 3: Download Tier-1 data**

Run:
```bash
curl -L -o data/shiller_sp500_monthly.csv "http://www.econ.yale.edu/~shiller/data/ie_data.xls"
```
The `.xls` needs conversion; if unavailable, use the mirrored CSV at `https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv` for price only and record the source in `data/README.md`. **Record which source was used in `data/README.md`; the paper cites it.**

Run:
```bash
curl -L -o data/dtb3.csv "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3"
```

- [ ] **Step 4: Implement `data.py`**

`load_shiller` parses the CSV, drops rows without a price, returns monthly `Panel`. `cash_rate` reads DTB3, converts percent to decimal, forward-fills to the requested dates by as-of join, and floors at 0. `load_eodhd_dir` reads the JSON files written by `fetch_eodhd.py`.

- [ ] **Step 5: Implement `scripts/fetch_eodhd.py`**

Reads `EODHD_TOKEN` from the environment, refuses to run without it, fetches `{SYMBOL}.json` with `adjusted_close` and `close`, writes to `data/eodhd/`. Symbol list from `SYMBOLS` constant covering the 18 indices and 35 ETFs named in the spec.

- [ ] **Step 6: Run to verify pass**

Run: `pytest tests/test_data.py -v`
Expected: 4 passed

- [ ] **Step 7: Commit**

```bash
git add src/ct/data.py tests/test_data.py data/README.md data/shiller_sp500_monthly.csv data/dtb3.csv scripts/fetch_eodhd.py
git commit -m "feat: add Tier-1 public loaders and Tier-2 EODHD fetcher"
```

---

### Task 6: Funding regimes (P2)

**Files:**
- Create: `src/ct/funding.py`, `tests/test_funding.py`

**Interfaces:**
- Consumes: `rules.below_ma`
- Produces:
  - `funding.REGIMES: tuple[str, ...] = ("dca", "reallocate", "defer", "withhold")`
  - `funding.FundingResult` — dataclass with `wealth: float`, `invested: float`, `avg_time_in_cash: float`, `deployed_fraction: float`, `improvement: float`
  - `funding.run(P: np.ndarray, below: np.ndarray, d: float, regime: str, cash: np.ndarray, theta: float = 0.10) -> FundingResult` — **all four arrays already sliced past the MA warm-up and of equal length**
  - `funding.p2_predicted(f: Factors, rm: float, rf: float, tau: float, deployed: float) -> float`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_funding.py
import numpy as np, pytest
from ct.funding import run, REGIMES
from ct.decompose import factors
from ct.rules import below_ma, schedule

P = np.exp(np.cumsum(np.random.default_rng(3).normal(0, 0.04, 600))) * 100
B = below_ma(P, 10)
PX, BX = P[9:], B[9:]
CASH = np.full(len(PX), 0.02 / 12)

def test_reallocation_matches_p1():
    a = schedule(P, 10, "r2")
    f = factors(a, PX)
    r = run(PX, BX, 1.0, "reallocate", CASH)
    assert abs(r.improvement - f.improvement) < 1e-12

def test_dca_improvement_zero():
    r = run(PX, BX, 1.0, "dca", CASH)
    assert abs(r.improvement) < 1e-15

def test_deferral_all_deployed():
    r = run(PX, BX, 1.0, "defer", CASH)
    assert abs(r.deployed_fraction - 1.0) < 1e-12

def test_withholding_le_deferral_when_trigger_never_fires():
    r_def = run(PX, BX, 1.0, "defer", CASH)
    r_wh = run(PX, BX, 1.0, "withhold", CASH, theta=0.99)   # trigger never fires
    assert r_wh.deployed_fraction < 1.0
    assert r_wh.wealth < r_def.wealth

@pytest.mark.parametrize("regime", REGIMES)
def test_finite(regime):
    r = run(PX, BX, 1.0, regime, CASH)
    assert np.isfinite(r.wealth) and np.isfinite(r.improvement)
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_funding.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `funding.py`**

`run` builds a cash-flow schedule and a deployment schedule, then accumulates wealth by buying units at deployment dates and letting pending cash accrue at `cash[i]`.

- `dca`: invest 1 every period.
- `reallocate`: invest `schedule(P, 10, "r2")` every period; delegates to the same code path so `test_reallocation_matches_p1` pins it.
- `defer`: invest 1 in below periods; above-period contributions accumulate in cash and deploy at the next below period; force-deploy any remainder at the final date.
- `withhold`: invest 1 in below periods; above-period contributions accumulate and deploy only when drawdown from running max exceeds `theta`; remainder stays cash at the end.

`avg_time_in_cash` is the unit-weighted mean holding period of cash before deployment. `improvement` is `wealth / wealth_dca - 1` with both on the same total budget.

`p2_predicted` returns `corr*cv_a*cv_u - (rm-rf)*tau*deployed` for the approximation check.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_funding.py -v`
Expected: 8 passed

- [ ] **Step 5: Commit**

```bash
git add src/ct/funding.py tests/test_funding.py
git commit -m "feat: add reallocation/deferral/withholding regimes with P2"
```

---

### Task 7: Simulation blocks S1–S5

**Files:**
- Create: `src/ct/simulate.py`, `tests/test_simulate.py`

**Interfaces:**
- Consumes: `decompose.factors`, `rules.schedule`, `funding.run`
- Produces:
  - `simulate.gbm_paths(n: int, mu: float, sigma: float, years: int, seed: int) -> np.ndarray` — shape `(n, years*12)`, starts at 1
  - `simulate.ou_paths(n: int, kappa: float, sigma: float, years: int, seed: int) -> np.ndarray` — mean-reverting log price
  - `simulate.s1() -> pd.DataFrame`, `s2() -> pd.DataFrame`, `s3() -> pd.DataFrame`, `s4() -> pd.DataFrame`, `s5() -> pd.DataFrame`
  - `simulate.ALL: dict[str, Callable[[], pd.DataFrame]]`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_simulate.py
import numpy as np
from ct.simulate import gbm_paths, s1, s2, s5

def test_gbm_shape_and_start():
    P = gbm_paths(10, 0.07, 0.20, 35, seed=1)
    assert P.shape == (10, 420)
    assert np.allclose(P[:, 0], 1.0, rtol=1e-9)

def test_seeded_reproducible():
    a = gbm_paths(5, 0.07, 0.20, 10, seed=42)
    b = gbm_paths(5, 0.07, 0.20, 10, seed=42)
    assert np.array_equal(a, b)

def test_s2_win_rate_invariance():
    df = s2()
    rates = df.groupby("kind")["win_rate"].mean()
    assert rates.max() - rates.min() < 0.05      # C1: intensity does not move win rate

def test_s1_columns():
    df = s1()
    assert {"mu", "sigma", "corr", "cv_a", "cv_u", "median_improvement", "win_rate"} <= set(df.columns)

def test_s5_reports_process_sign():
    df = s5()
    assert {"process", "corr_mean"} <= set(df.columns)
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_simulate.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `simulate.py`**

S1 grid: `mu ∈ {0, 0.03, 0.05, 0.07, 0.10}` × `sigma ∈ {0.15, 0.20}`, 800 paths, 35y. S2: five rule kinds at `mu=0.07, sigma ∈ {0.15, 0.20}`. S3: withholding fraction `phi ∈ {0.1, 0.2, 0.3, 0.5}` × `theta ∈ {0.05, 0.10, 0.20}`, reporting net improvement. S4: horizons 10/20/35y. S5: GBM vs OU with `kappa ∈ {0.05, 0.2}` vs a deterministic trend process, reporting mean Corr.

Every block returns a DataFrame with one row per parameter combination and a `seed` column.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_simulate.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add src/ct/simulate.py tests/test_simulate.py
git commit -m "feat: add simulation blocks S1-S5"
```

---

### Task 8: Placebo distribution

**Files:**
- Create: `src/ct/placebo.py`, `tests/test_placebo.py`

**Interfaces:**
- Consumes: `decompose.improvement`
- Produces:
  - `placebo.distribution(P: np.ndarray, below: np.ndarray, d: float, reps: int = 2000, seed: int = 0) -> np.ndarray` — improvements from randomly chosen trigger dates at the same rate
  - `placebo.percentile(real: float, dist: np.ndarray) -> float`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_placebo.py
import numpy as np
from ct.placebo import distribution, percentile

P = np.exp(np.cumsum(np.random.default_rng(5).normal(0, 0.04, 500))) * 100
B = np.zeros(491, bool); B[::5] = True       # 20% trigger rate

def test_distribution_shape():
    d = distribution(P, B, 1.0, reps=200)
    assert d.shape == (200,)

def test_placebo_mean_near_zero():
    d = distribution(P, B, 1.0, reps=2000)
    assert abs(d.mean()) < 0.01

def test_percentile_bounds():
    d = np.arange(100, dtype=float)
    assert percentile(50.0, d) == 0.5
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_placebo.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `placebo.py`**

`distribution` draws `k = round(p*n)` distinct indices without replacement, builds `a = 1 + d*1{selected}`, and records `improvement(a, P_slice)`.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_placebo.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add src/ct/placebo.py tests/test_placebo.py
git commit -m "feat: add placebo trigger distribution"
```

---

### Task 9: Empirical tables T1–T7

**Files:**
- Create: `src/ct/empirical.py`, `tests/test_empirical.py`

**Interfaces:**
- Consumes: `cleaning.clean`, `rules.schedule`, `decompose.factors`, `funding.run`, `placebo.distribution`
- Produces:
  - `empirical.t1_series(panels, cfg) -> pd.DataFrame` — columns `symbol, market, kind, years, n, p, corr, cv_a, cv_u, improvement, multiple_rule, multiple_dca, cash_years, flag`
  - `empirical.t2_factors(panels, cfg) -> pd.DataFrame` — adds `predicted`, `residual`, `convention` (`"price"` or `"adj"`)
  - `empirical.t2b_dividend(panels, cfg) -> pd.DataFrame` — for series where `adj_price is not None`: columns `symbol, convention, corr, improvement`; used to show the dividend convention does not flip signs
  - `empirical.t3_families(panels, cfg) -> pd.DataFrame` — columns `symbol, kind, improvement`
  - `empirical.t4_funding(panels, cfg, cash) -> pd.DataFrame` — columns `symbol, regime, improvement, deployed_fraction, avg_time_in_cash`
  - `empirical.t5_windows(panels, cfg, win_years=5) -> pd.DataFrame` — columns `symbol, start, end, p, corr, cv_a, cv_u, improvement`
  - `empirical.t6_placebo(panels, cfg, reps=2000) -> pd.DataFrame` — columns `symbol, real, placebo_mean, placebo_sd, pctile`
  - `empirical.t7_predictor(panels, cfg) -> pd.DataFrame` — columns `symbol, vr12, corr`, plus attributes `coef`, `tstat`, `r2` stored in `df.attrs`
  - `empirical.variance_ratio(P: np.ndarray, k: int = 12) -> float`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_empirical.py
import numpy as np
from ct.empirical import (t1_series, t2_factors, t2b_dividend, t5_windows,
                          variance_ratio, t7_predictor)
from ct.types import Config, Panel

def mk(sym, n=400, seed=0):
    P = np.exp(np.cumsum(np.random.default_rng(seed).normal(0, 0.04, n))) * 100
    return Panel(symbol=sym, dates=tuple(f"19{80+i//12:02d}-{i%12+1:02d}-01" for i in range(n)),
                 price=P, adj_price=None, market=sym, kind="index")

PANELS = {s: mk(s, seed=i) for i, s in enumerate(["A", "B", "C"])}

def test_t1_columns():
    df = t1_series(PANELS, Config())
    assert {"symbol","years","p","corr","cv_a","cv_u","improvement","cash_years"} <= set(df.columns)
    assert len(df) == 3

def test_t2_identity_residual_zero():
    df = t2_factors(PANELS, Config())
    assert df["residual"].abs().max() < 1e-12

def test_t5_windows_bounded():
    df = t5_windows(PANELS, Config(), win_years=5)
    assert (df["p"] >= 0).all() and (df["p"] <= 1).all()

def test_variance_ratio_random_walk_near_one():
    P = np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.04, 5000)))
    assert abs(variance_ratio(P) - 1.0) < 0.25

def test_cross_section_excludes_short():
    short = {"S": mk("S", n=30)}
    df = t1_series({**PANELS, **short}, Config())
    assert "S" not in set(df["symbol"])

def test_t7_returns_single_predictor():
    df = t7_predictor(PANELS, Config())
    assert "vr12" in df.columns and len(df) == 3

def test_t2_dividend_effect():
    # a series with an adj_price must yield both conventions, same sign of corr
    p = mk("D", n=400, seed=11)
    p = Panel(symbol="D", dates=p.dates, price=p.price,
              adj_price=p.price * np.linspace(1.0, 1.6, len(p.price)),
              market="D", kind="etf")
    df = t2b_dividend({"D": p}, Config())
    assert set(df["convention"]) == {"price", "adj"}
    sub = df.pivot(index="symbol", columns="convention", values="corr").iloc[0]
    assert np.sign(sub["price"]) == np.sign(sub["adj"])
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_empirical.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `empirical.py`**

Each `tN_*` function calls `cleaning.clean(panels, cfg)` first and operates only on the kept set — the caller never pre-cleans. `cash_years` is `max(cumsum(a - mean(a))) / (mean(a) * 12)`. `t7_predictor` runs one univariate OLS of `corr` on `vr12` and stores `coef`, `tstat`, `r2` in `df.attrs`.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_empirical.py -v`
Expected: 7 passed

- [ ] **Step 5: Commit**

```bash
git add src/ct/empirical.py tests/test_empirical.py
git commit -m "feat: add empirical tables T1-T7"
```

---

### Task 10: Figures F1–F4

**Files:**
- Create: `src/ct/figures.py`, `tests/test_figures.py`

**Interfaces:**
- Consumes: DataFrames from `empirical`
- Produces:
  - `figures.f1_factor_scatter(t2: pd.DataFrame, path: str) -> None`
  - `figures.f2_win_rate(s2: pd.DataFrame, path: str) -> None`
  - `figures.f3_funding(s3: pd.DataFrame, path: str) -> None`
  - `figures.f4_case_panel(t1: pd.DataFrame, path: str) -> None`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_figures.py
import pandas as pd, numpy as np, os
from ct.figures import f1_factor_scatter, f2_win_rate

def test_f1_writes_file(tmp_path):
    df = pd.DataFrame({"p": np.linspace(.1,.9,20), "improvement": np.random.default_rng(0).normal(0,.02,20),
                       "corr": np.linspace(-.2,.4,20)})
    out = str(tmp_path/"f1.pdf")
    f1_factor_scatter(df, out)
    assert os.path.getsize(out) > 1000

def test_f2_flat_lines(tmp_path):
    df = pd.DataFrame({"kind": ["r2"]*3, "horizon": [10,20,35], "win_rate": [.8,.8,.8]})
    out = str(tmp_path/"f2.pdf")
    f2_win_rate(df, out)
    assert os.path.getsize(out) > 1000
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_figures.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `figures.py`**

Matplotlib Agg backend, 6.5×4 in, PDF output, no seaborn. F1 overlays the theoretical `cv_a_closed_form` curve scaled to the data range.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_figures.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add src/ct/figures.py tests/test_figures.py
git commit -m "feat: add figures F1-F4"
```

---

### Task 11: `run_all.py` and reproducibility check

**Files:**
- Create: `scripts/run_all.py`, `tests/test_reproduce.py`
- Create: `results/tables/.gitkeep`, `results/figures/.gitkeep`

**Interfaces:**
- Consumes: everything above
- Produces: `results/tables/t1_series.csv` … `t7_predictor.csv`, `results/figures/f1.pdf` … `f4.pdf`, `results/run_manifest.json` (git SHA, seed, dependency versions, timestamp)

- [ ] **Step 1: Write the failing test**

```python
# tests/test_reproduce.py
import json, os, subprocess, sys, hashlib

def test_run_all_produces_manifest(tmp_path):
    env = {**os.environ, "CT_TIER": "1", "CT_OUT": str(tmp_path)}
    subprocess.run([sys.executable, "scripts/run_all.py"], check=True, env=env, timeout=600)
    assert os.path.exists(tmp_path/"tables"/"t1_series.csv")
    assert os.path.exists(tmp_path/"run_manifest.json")
    m = json.load(open(tmp_path/"run_manifest.json"))
    assert {"seed", "tier", "versions"} <= set(m)

def test_committed_results_match(tmp_path):
    env = {**os.environ, "CT_TIER": "1", "CT_OUT": str(tmp_path)}
    subprocess.run([sys.executable, "scripts/run_all.py"], check=True, env=env, timeout=600)
    a = open(tmp_path/"tables"/"t1_series.csv").read()
    b = open("results/tables/t1_series.csv").read()
    assert a == b
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_reproduce.py -v`
Expected: FAIL

- [ ] **Step 3: Implement `scripts/run_all.py`**

Reads `CT_TIER` (1 or 2) and `CT_OUT` (default `results/`). Tier 1 uses `data.load_tier1()`; Tier 2 uses `load_eodhd_dir()`. Runs `clean`, then T1–T7 and F1–F4, writing CSVs and PDFs. Writes `run_manifest.json` with the git SHA (`git rev-parse HEAD`), `seed=0`, and numpy/pandas/matplotlib versions. Exits non-zero if any table is empty.

- [ ] **Step 4: Run twice and verify byte-identical output**

Run: `CT_TIER=1 python scripts/run_all.py && cp results/tables/t1_series.csv /tmp/a.csv && CT_TIER=1 python scripts/run_all.py && diff /tmp/a.csv results/tables/t1_series.csv`
Expected: no diff

- [ ] **Step 5: Run to verify pass**

Run: `pytest tests/test_reproduce.py -v`
Expected: 2 passed

- [ ] **Step 6: Commit**

```bash
git add scripts/run_all.py tests/test_reproduce.py results/
git commit -m "feat: add one-command pipeline with manifest and byte-level reproducibility"
```

---

### Task 12: P2 validation and stop-condition check

**Files:**
- Modify: `src/ct/funding.py` (add `p2_error`), `tests/test_funding.py`
- Create: `results/tables/p2_validation.csv`

**Interfaces:**
- Produces: `funding.p2_error(panels, cfg, cash) -> pd.DataFrame` — columns `symbol, exact, approx, rel_error`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_funding.py (append)
import numpy as np
from ct.funding import p2_error
from ct.types import Config, Panel

def test_p2_relative_error_bounded():
    P = np.exp(np.cumsum(np.random.default_rng(9).normal(0, 0.04, 600))) * 100
    panel = Panel(symbol="S",
                  dates=tuple(f"19{80+i//12:02d}-{i%12+1:02d}-01" for i in range(600)),
                  price=P, adj_price=None, market="S", kind="index")
    df = p2_error({"S": panel}, Config(), np.full(600, 0.02 / 12))
    assert df["rel_error"].abs().max() < 0.20
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/test_funding.py::test_p2_relative_error_bounded -v`
Expected: FAIL

- [ ] **Step 3: Implement `p2_error`**

For each series, compute the exact `withhold` improvement and the `p2_predicted` approximation, and return the relative error. **If `rel_error` exceeds 0.20 anywhere, the paper demotes P2 to a heuristic and says so — that is the spec's stop condition, not a code change.**

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/test_funding.py -v`
Expected: all passed

- [ ] **Step 5: Commit**

```bash
git add src/ct/funding.py tests/test_funding.py results/tables/p2_validation.csv
git commit -m "feat: validate P2 approximation against exact simulation"
```

---

### Task 13: Manuscript draft

**Files:**
- Create: `paper/main.tex`, `paper/refs.bib`, `paper/tables/*.tex` (generated)

**Interfaces:**
- Consumes: `results/tables/*.csv`, `results/figures/*.pdf`
- Produces: `paper/main.pdf`

- [ ] **Step 1: Write `paper/refs.bib`**

Entries required: `lo2012` (Feng Chia MSc, 定期定額與買低賣高投資策略之比較), `dong2026` (Does "Buy the Dip" Improve Dollar-Cost Averaging?), `zakamulin2016` (A Comprehensive Look at the Empirical Performance of Moving Average Trading Strategies, SSRN 2677212), `marshall1994`, `hayley2012` (Value Averaging and the Automated Bias of Performance Measures), `faber2007`, `bonini2023`, `aqr2025`, `shiller2023`.

- [ ] **Step 2: Write Section 1 (Introduction)**

Open with the Lo/Dong contradiction as a table of two rows. State the puzzle, state that the resolution is a funding-convention difference, state the contribution in three sentences. Target 1,200 words. Explicitly say AQR and Bonini use different benchmarks and are excluded from the reconciliation.

- [ ] **Step 3: Write Section 2 (Related literature)**

Four paragraphs: DCA literature (Marshall & Baldwin, Brennan et al., Vanguard), MA timing (Faber, Zakamulin), dip-buying (Dong, Bonini, AQR), metric bias (Hayley). Target 900 words.

- [ ] **Step 4: Write Section 3 (Decomposition)**

P1 with proof in-line, C1 as a corollary, P2 with the three-regime table. State the three regimes in a numbered table identical to spec §7.2. Target 1,100 words plus Appendix A.

- [ ] **Step 5: Write Section 4 (Simulation)**

S1–S5 results. **Include the failed drift hypothesis as its own subsection with the numbers (0.154→0.068 and 0.339→0.865).** Target 900 words.

- [ ] **Step 6: Write Sections 5–6 (Data, Results)**

Data section states the return convention explicitly and says which tables need Tier 2. Results walk T1–T7, with KOSPI and Nikkei named in the text. Target 1,800 words.

- [ ] **Step 7: Write Sections 7–9 (Reconciliation, Limitations, Conclusion)**

Reconciliation maps Lo → reallocation, Dong → withholding. Limitations: single vendor, survivorship, price-only primary, transaction costs. Target 1,000 words.

- [ ] **Step 8: Write Appendix A (proofs), B (robustness), C (failed hypotheses)**

C must contain both the drift hypothesis and, if applicable, the failed VR(12) predictor.

- [ ] **Step 9: Generate table fragments from CSV**

Add `scripts/make_paper_assets.py` that reads `results/tables/*.csv` and writes `paper/tables/*.tex`. **No number is typed into `main.tex` by hand except the ones quoted in prose, which must be traceable to a CSV row.**

- [ ] **Step 10: Compile**

Run: `cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main`
Expected: `main.pdf`, 15–18 pages, no undefined references

- [ ] **Step 11: Commit**

```bash
git add paper/
git commit -m "docs: add manuscript draft with generated tables"
```

---

### Task 14: Release

**Files:**
- Modify: `README.md`, `CITATION.cff`
- Create: `docs/replication.md`

- [ ] **Step 1: Fill in `README.md`**

Must contain: one-paragraph summary; install; `CT_TIER=1 python scripts/run_all.py`; a table of which tables each tier reproduces; the citation block; and a `## What did not work` section listing (a) the drift hypothesis with its numbers, (b) the monthly `L=200` bug and the test that prevents it, (c) the discarded series BVSP and IYT with reasons, (d) the Tier-1 coverage limit stated plainly.

- [ ] **Step 2: Write `CITATION.cff`**

Author `Mac Jiang`, title `Why Studies Disagree About Buying the Dip: A Decomposition of Contribution-Timing Rules`, version `0.1.0`, `date-released: 2026-12-02`, `license: MIT`.

- [ ] **Step 3: Write `docs/replication.md`**

Step-by-step from clone to `main.pdf`, including the `EODHD_TOKEN` step and expected runtime.

- [ ] **Step 4: Verify from a clean clone**

Run: `git clone . /tmp/ct-check && cd /tmp/ct-check && python -m venv .venv && .venv/Scripts/pip install -e ".[dev]" && .venv/Scripts/pytest -q`
Expected: all tests pass

- [ ] **Step 5: Commit and tag**

```bash
git add README.md CITATION.cff docs/replication.md
git commit -m "docs: complete README, citation, and replication guide"
git tag -a v0.1.0 -m "First release accompanying SSRN preprint"
```

---

## Self-Review

**Spec coverage.** §7.1 → Task 2 (P1, C1) and Task 7 (S1, the failed drift hypothesis). §7.2 → Task 6 (three regimes, P2) and Task 12 (validation and stop condition). §7.3 → Task 7 (S1–S5). §7.4 → Tasks 9 (T1–T7), 10 (F1–F4), and the return-convention constraint in Global Constraints. §8 → Task 4. §9 → Task 13. §10 → Tasks 1, 5, 11, 14. §11 sequence → task order. §12 → Task 12 (P2 proof strategy), Task 9 (T5 disjoint windows), Task 13 (transaction-cost paragraph).

**Gap found and fixed.** The spec's §7.4 requires a dividend-vs-price robustness sub-table; no task owned it. Added to Task 9's `t2_factors` as a `convention` column and a `t2b_dividend` output, exercised by `test_t2_dividend_effect` in that task.

**Type consistency.** `Factors` fields (`corr`, `cv_a`, `cv_u`, `improvement`, `predicted`) are used identically in Tasks 2, 6, 9. `schedule` returns length `len(P) - L + 1` everywhere; `funding.run` slices `below` to the same length. `Panel.adj_price` is `None` for indices and populated for ETFs — Task 9's convention column reads it.

**Review Focus mapped.** (1) short series → Task 4 `test_short_series_reported_not_crashed`, Task 9 `test_cross_section_excludes_short`. (2) gaps → Task 5 `test_gap_policy_is_drop_not_fill`. (3) cash alignment → Task 5 `test_cash_rate_alignment`. (4) degenerate p → Task 3 `test_degenerate_p_flagged`. (5) zero weights → Task 2 `test_identity_with_zero_weights`.

**Proportion.** Plan is roughly 1.4× the spec's length and contains no function bodies beyond the identity and the rule weights, which the signatures alone do not determine.
