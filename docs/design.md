# Why Studies Disagree About Buying the Dip — Design (v2)

**Date**: 2026-12-02
**Status**: awaiting approval
**Target**: SSRN working paper (English) + public replication repository
**Revision note**: v2 incorporates a builder review. Scope narrowed to Lo vs
Dong; funding-constraint term split into three regimes; return convention fixed;
Tier-1 coverage bounded.

---

## 1. Intent and why

Two credible studies on the same rule family reach opposite conclusions:

| Study | Funding convention | Conclusion |
|---|---|---|
| Lo (2012, Feng Chia MSc) | Budget **reallocated** across dates; "all strategies have approximately the same average investment scale" | Contrarian rules beat DCA; win rate ≥ 80% |
| Dong (2026) | Extra capital **withheld** in cash until a drawdown trigger | No rule beats monthly DCA; waiting for 10–20% drawdowns loses 3–17% of terminal wealth |

**The disagreement is structural, and it is about funding, not about signals.**
Reallocating a fixed budget and withholding cash until a trigger are not two
versions of one strategy. They differ by a term that is negative by construction
whenever equity outperforms cash, and in the published parameter ranges that
term dominates the signal gain.

This paper makes the distinction precise, measures both terms on the same
signal and the same budget, and shows which published conclusions follow from
which convention.

### Scope: two studies, not four

AQR (2025) benchmarks against buy-and-hold with Sharpe ratios; Bonini, Shohfi &
Simaan (2023) benchmark cash against an equity ETF. Neither shares a benchmark
with the decomposition below, which is defined against equal-weighted DCA.

**They appear in the literature review as adjacent evidence and are explicitly
excluded from the reconciliation.** Claiming to resolve four studies that use
three different benchmarks would be a category error, and a reader would catch
it. The narrower claim — *that one convention difference explains the
Lo/Dong gap* — is defensible and sufficient.

### Why not "dip-buying doesn't work"

Already published. A second negative result adds little. A framework that says
*when* the gain is positive, *how large*, and *which published result follows
from which funding assumption* is a different object.

---

## 2. Goals

- **G1** — A closed-form decomposition of the terminal-wealth ratio of any
  contribution-timing rule against equal-weighted DCA, separating a
  reallocation gain from a funding cost.
- **G2** — Show that Lo's ≥80% win rate follows from the decomposition under
  GBM with **no free parameters**, and that it is invariant to rule intensity.
  **Reproduce the magnitude, not the exact rule** (see C5).
- **G3** — Measure the three factors across 60+ series in 15+ markets and up to
  77 years; report the full cross-sectional dispersion, including the series
  where the sign is negative.
- **G4** — A pre-specified, single-variable test of whether the sign of the
  signal factor is predictable from the degree of mean reversion.
- **G5** — A repository that regenerates every table and figure.

## 3. Non-goals

- No new trading strategy; no "our rule earns X" claim.
- Not a survey.
- No claim about saving rates, asset allocation, or retirement adequacy.
- Monthly primary frequency; daily is robustness only.

## 4. Anti-goals

- **A1** — Content that is only the algebra. The decomposition is a one-line
  covariance identity; the paper's substance must be in what the factors do
  empirically and in the funding split, never in the identity itself.
- **A2** — Narratives the data does not support. One candidate story (drift)
  has already been tested and **rejected** (Section 7.1); it is reported as a
  failed hypothesis. Any other candidate that fails gets dropped, not softened.
- **A3** — Cherry-picking markets. Every series passing Section 8 goes in,
  including KOSPI (−2.3%) and Nikkei (−0.5%), which contradict a simple
  "dip-buying works" reading.
- **A4** — Presenting the funding-cost result as advice. It is a measurement.
- **A5** — Fishing for a predictor. G4 pre-specifies one variable. If it fails,
  it is reported as a failed prediction; no second variable is tried and
  presented as if it had been the plan.

## 5. Constraints

- **C1** — Independent author, no affiliation, SSRN preprint only.
- **C2** — EODHD licence forbids redistribution. The repo cannot ship the full
  price panel. See Section 10 for the two-tier resolution.
- **C3** — English prose must be publication-grade; needs an editing pass.
- **C4** — No new data purchases.
- **C5** — The Lo (2012) full text may be unobtainable. Therefore G2 targets
  the **magnitude** (≥80% win rate under GBM with mean-normalised schedules),
  not a parameter-by-parameter replication. Claiming an exact replication we
  cannot verify would be worse than claiming a magnitude match we can.

---

## 6. Approaches considered

**A. Decomposition paper** — proposition then validation, 8–12 pages. Rejected:
the algebra is one line and it never answers "so what".

**B. Regime-dependence paper** — inverted U and slow-bear degradation, 15–20
pages. Rejected: overlaps Dong's headline claim and leaves no transferable
mechanism.

**C. Reconciliation paper — SELECTED.** Open with the Lo/Dong disagreement,
build the decomposition as the tool, show the gap is a funding-convention
artifact, then measure the factors across markets and test one pre-specified
predictor. Subsumes A and B but is organised around a puzzle.

**Decision**: C, author, 2026-12-02. Scope narrowed to Lo vs Dong in v2.

---

## 7. Design

### 7.1 What is established, and one thing discarded

For any positive schedule $a_i$ and prices $P_i$, with $u_i=1/P_i$:

$$\frac{M}{M_0}-1=\frac{\mathrm{Cov}(a,u)}{\bar a\bar u}
=\mathrm{Corr}(a,u)\cdot\mathrm{CV}(a)\cdot\mathrm{CV}(u)\tag{P1}$$

Verified to 3.8×10⁻¹⁶ on 74 series. Three factors: **signal quality**
$\mathrm{Corr}(a,1/P)$, **intensity** $\mathrm{CV}(a)$, **asset volatility**
$\mathrm{CV}(1/P)$. For $a\in\{1,1+d\}$ with below-MA fraction $p$:
$\mathrm{CV}(a)=d\sqrt{p(1-p)}/(1+dp)$, maximised at $p^{*}=1/(2+d)$ and vanishing at both ends. For the baseline $d=1$ ($R=2$) that is $p^{*}=1/3$, not $1/2$; the derivative of $p(1-p)/(1+dp)^2$ is zero at $1-2p-dp=0$.

**Corollary (C1)**: since the last two factors are positive by construction,
$\mathrm{sign}(M/M_0-1)=\mathrm{sign}\,\mathrm{Corr}(a,1/P)$. Win rate depends
only on the sign of the signal; intensity scales magnitude only. Confirmed: five
rule families with $\mathrm{CV}(a)$ from 0.108 to 1.273 give an identical 78.8%
win rate at $\sigma=15\%$, with median improvement spanning 0.68%–5.87%.

**Discarded hypothesis.** The initial story was that GBM (no drift) gives
$\mathrm{Corr}>0$ while real markets with positive drift give $\mathrm{Corr}\le0$.
The simulation rejects it: raising $\mu$ from 0 to 10% at $\sigma=15\%$ lowers
Corr 0.154→0.068 but raises $\mathrm{CV}(1/P)$ 0.339→0.865, so the product rises
(1.47%→1.80%). Drift does not explain the gap. **This goes in the paper as a
failed hypothesis, with the numbers.**

### 7.2 The funding term: three regimes, not two

The v1 draft conflated two things and a reviewer caught it: if the benchmark is
"total committed capital", then "withholding always loses" is a tautology
because idle cash carries no equity exposure. The paper therefore separates
three regimes, all with the same total budget $T$:

| Regime | Total invested | Timing | Extra cost vs DCA |
|---|---|---|---|
| **Reallocation** | $\sum a_i=T$ | varies, no idle cash | none — (P1) applies |
| **Deferral** | $\sum a_i=T$ | some capital waits in cash, all eventually invested | $(r_m-r_f)\bar\tau$ |
| **Withholding** | $\sum a_i<T$ | some capital never deployed | $(r_m-r_f)\bar\tau+(r_m-r_f)(1-\pi)\bar s$ |

where $\bar\tau$ is average time-in-cash, $\pi$ the share eventually deployed,
$\bar s$ the average residual holding period.

$$\frac{M}{M_0}-1=\underbrace{\mathrm{Corr}\cdot\mathrm{CV}(a)\cdot\mathrm{CV}(u)}_{\text{reallocation gain}}-\underbrace{\text{funding cost}}\tag{P2}$$

**Lo is a reallocation study. Dong is a withholding study.** That single
difference, not signal quality, is the candidate explanation for the sign gap.

**Honesty requirement**: if the funding term turns out to be small relative to
the reallocation gain in Dong's parameter range, the paper says so and the
reconciliation fails. The term is estimated from the panel, not asserted from
round numbers; the v1 figures ($\bar\tau\approx1$–2y, $r_m-r_f\approx5$–7%)
are hypotheses to be checked, and the T-bill path is historical, not constant.

### 7.3 Simulation

| Block | Grid | Purpose |
|---|---|---|
| S1 Baseline | $\mu\in\{0,3,5,7,10\}\%$ × $\sigma\in\{15,20\}\%$, 800 paths, 35y monthly | factor mapping; the failed drift hypothesis |
| S2 Intensity | 5 rule families | C1 sign invariance |
| S3 Funding | withholding fraction $\phi\in\{0.1,0.2,0.3,0.5\}$ × trigger threshold | net improvement vs $\phi$; break-even $\phi^*$ |
| S4 Horizon | 10y / 20y / 35y | win-rate decay with horizon |
| S5 Process | GBM vs OU (mean-reverting) vs trend | **theoretical basis for G4**: Corr's sign under different processes |

S5 is new in v2. It exists to justify G4's pre-specified predictor rather than
fishing for one.

### 7.4 Empirical design

**Universe.** All series passing Section 8: ~18 national indices (1950–2026) and
~35 US sector ETFs (1998–2026), de-duplicated so that each market contributes
one series to the cross-section. Primary frequency monthly, $L=10$ months (the
monthly analogue of 200 trading days, matching Faber 2007); $R=2$ baseline,
$R\in\{1.5,2,3\}$ robustness. All schedules normalised to mean 1 — the same
normalisation Lo used, which is what makes the two studies comparable.

**Return convention (v2 fix).** The v1 panel mixed conventions: ETFs carried
dividend-adjusted closes, indices carried price-only. That contaminates the
cross-sectional sign dispersion, which is the dependent variable.

- **Primary tables: price-only for every series.** Long histories exist only as
  price indices, and the signal is a price signal; using price throughout keeps
  the cross-section internally consistent.
- **Robustness: dividend-adjusted ETF closes**, with a dedicated sub-table
  quantifying the dividend effect on Corr and on the improvement for markets
  where both conventions exist (SPY vs GSPC, EWJ vs N225).
- **Rule**: no table may mix the two conventions in one column.

**G4 predictor (pre-specified, single variable).** Variance ratio $VR(12)$,
computed on monthly log returns over the same window as the rule evaluation.
Prediction: $\mathrm{Corr}(a,1/P)$ increases with mean reversion, i.e. decreases
in $VR(12)$. One univariate cross-sectional regression, no controls, no
alternative predictors, reported whether or not it is significant. If
insignificant, G4 is reported as a failed prediction and the paper keeps only
the descriptive cross-section.

**Tables.** T1 series-level (all series, sorted, losers visible) · T2 factor
decomposition vs realised (verifies P1 on real data) · T3 rule-family
comparison (magnitude scales, sign does not flip) · T4 **reallocation vs
deferral vs withholding on identical signal and budget** (central table) · T5
sub-period inverted U (rolling 5y, disjoint primary) · T6 placebo (2000 random
trigger draws per series) · T7 G4 predictor.

**Figures.** F1 improvement vs $p$ coloured by Corr sign with the theoretical
$\mathrm{CV}(a)$ curve · F2 win rate vs horizon by rule family (flat lines at
identical height — visual proof of C1) · F3 net improvement vs $\phi$ crossing
zero at $\phi^*$ · F4 three-market case panel (Nasdaq-100 win / KOSPI lose /
Nikkei flat, identical specification).

**Reported even though it hurts.** Improvement is positive in most series
(median ≈ +2%), so the paper cannot claim dip-buying is useless. The claim is:
the gain is real, small, sign-unstable across markets, and dominated by funding
cost whenever capital is withheld rather than reallocated.

---

## 8. Data cleaning rules (decided)

| Rule | Threshold | Action |
|---|---|---|
| Price integrity | $\max/\min>10^4$ or $\min\le0$ | drop (BVSP, IYT) |
| Hyperinflation distortion | $\mathrm{CV}(1/P)>2.0$ | drop or flag (BVSP, MXX) |
| Minimum length | <60 monthly obs after MA warm-up | drop |
| Delisting | ends before 2026-06 | flag as survivorship-biased, report separately |
| Duplicate market | index + ETF on same market | index for cross-section, ETF for robustness; never both |
| MA length by frequency | daily $L=200$, monthly $L=10$ | fixed, never tuned |

The monthly $L=200$ error found in recon (which zeroed SPY's below-MA fraction)
is prevented by the last rule plus a unit test asserting $0.05<p<0.95$ for SPY
monthly.

---

## 9. Paper structure

1. Introduction — the Lo/Dong gap as the puzzle; why the other two studies are
   not comparable
2. Related literature — Lo, Dong, Zakamulin, Marshall & Baldwin, Hayley
3. Decomposition — P1, C1, P2 and the three funding regimes
4. Simulation — reproducing Lo's magnitude; factor mapping; the failed drift
   hypothesis; process dependence (S5)
5. Data and return conventions
6. Empirical results — T1–T7
7. Reconciling Lo and Dong
8. Limitations — single vendor, survivorship, price-only primary, no
   transaction costs beyond a sensitivity paragraph
9. Conclusion
- Appendix A proofs · B robustness (daily, alt $L$, alt $R$) · C the failed
  hypothesis and the failed predictor (if applicable)

JEL: G11, G12, G41, C58.

---

## 10. Replication repository

**Name**: `contribution-timing` (public, MIT, author's GitHub).

**Tier structure (v2, bounded):**

- **Tier 1 — no paid data.** Shiller monthly S&P 500 (1871–) plus a small set of
  freely downloadable series. Reproduces: P1/C1/P2 verification, S1–S5, F1–F3,
  and the S&P 500 row of T1. **Does not** reproduce the cross-market tables.
- **Tier 2 — full universe.** `scripts/fetch_eodhd.py` reads `EODHD_TOKEN` from
  the environment. Reproduces T1–T7 exactly.

The paper states, in the data section and again at each cross-market table,
which tier is required. v1 promised "every table from Tier 1 alone", which the
cross-market evidence cannot deliver; that promise is withdrawn.

```
contribution-timing/
├── README.md          # tiers, how to run, citation, what failed
├── LICENSE  pyproject.toml
├── src/ct/
│   ├── decompose.py   # P1, C1, P2 + exact-simulation cross-check
│   ├── rules.py       # families, mean-normalised
│   ├── funding.py     # three regimes, historical T-bill path
│   ├── simulate.py    # S1–S5, seeded
│   ├── data.py        # Tier1 Shiller/Yahoo, Tier2 EODHD
│   ├── cleaning.py    # Section 8 as code
│   └── placebo.py
├── scripts/{fetch_eodhd,run_all,make_paper_assets}.py
├── tests/             # identity, sign invariance, cleaning, reproducibility
├── data/              # Tier-1 snapshots only
├── results/{tables,figures}
└── paper/main.tex
```

**Non-negotiable tests**: P1 to 1e-12 on random inputs; C1 sign invariance
across families; `run_all.py` reproduces committed `results/`; cleaning drops
BVSP and IYT; SPY monthly $p\in(0.05,0.95)$.

**README states what did not work**: the drift hypothesis, the monthly $L=200$
bug, the discarded series, and the Tier-1 coverage limit.

---

## 11. Sequence

1. Freeze panel; unit-test cleaning; fix return convention.
2. `decompose.py` with P1/C1 verified; derive and validate P2.
3. S1–S5; lock simulation numbers.
4. T1–T7; lock empirical numbers.
5. Draft manuscript (English).
6. Editing pass.
7. Repository polish, README, citation block.
8. Author review → SSRN upload.

**Stop conditions**: if P2's approximation error exceeds 20% of the funding
term, demote it to a heuristic and say so. If the T5 inverted U does not appear
after cleaning, drop the claim rather than sub-sample until it does. If G4 is
insignificant, report the failure.

---

## 12. Left to the builder

- Proof strategy for P2: exact discrete cash-flow identity preferred over a
  constant-return approximation if it closes.
- T5 window grid: disjoint primary (cleaner inference), overlapping as
  robustness.
- Transaction costs: one paragraph plus a sensitivity row, not a subsection —
  the rule trades at most monthly and the effect is second-order to funding.
- SSRN formatting: LaTeX article, 11pt, single column.
