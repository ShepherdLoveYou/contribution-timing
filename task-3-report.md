# Task 3 report — merge Shiller history into the Tier-2 panel

## Scope

`load_tier2` must keep the S&P 500's 1871-- history while leaving the rest of
the vendor panel untouched, so the cross-section never double-counts the US
market.

## What was implemented

- `src/ct/data.py`: `load_tier2` replaces the vendor `GSPC` panel with Shiller
  whenever Shiller is at least as long (`>=` gives the longer series the tie).
  Everything else in the EODHD dict passes through unchanged.
- `src/ct/cleaning.py` already de-duplicates by `Panel.market`, so `SPY`, `QQQ`,
  `DIA`, `IWM` lose to the merged `GSPC` with reason `duplicate_market`.
- `tests/test_data.py`: `test_tier2_keeps_longer_shiller_history` asserts the
  merged GSPC starts in 1871 and that `SPY` survives alongside it.

## Review finding (fixed in the follow-up commit)

Replacing the vendor panel with Shiller also replaced its `adj_price` with
`None`. `t2b_dividend` skips every panel whose `adj_price` is `None`, so the
SPY-vs-GSPC dividend pair named in `docs/design.md:206` silently disappeared.
The earlier wording ("columns reflect None") described the loss instead of
fixing it. This is now fixed.

### Fix

1. `src/ct/data.py`
   - New helper `_align_adj(shiller, vendor) -> np.ndarray | None`. It builds a
     `date[:7]` month-key lookup from the vendor `adj_price`, maps it onto the
     Shiller dates, and fills `NaN` for months before the vendor series starts.
     Returns `None` when the vendor panel has no `adj_price`.
   - `load_tier2` now attaches that array with `dataclasses.replace`, so the
     frozen `Panel` is never mutated.
2. `src/ct/empirical.py` — `t2b_dividend` tolerates leading `NaN`s:
   - `mask = isfinite(price) & isfinite(adj)`, slice both to the first--last
     valid index, then drop any remaining non-finite rows.
   - Skip the panel if fewer than `cfg.L - 1 + cfg.min_obs` observations
     remain. Both the `price` and `adj` rows use the same overlap window, so
     the pair is compared on identical dates (GSPC: 1950+ overlap, 923
     monthly observations on the local panel).
3. `tests/test_data.py` — `test_tier2_keeps_vendor_adjusted_close_on_shiller_dates`
   checks that the merged GSPC has a non-`None` `adj_price`, a leading `NaN`
   for the month before the vendor series, and finite aligned values after.
4. `tests/test_t2b.py` (new) — builds a GSPC panel with early dates and `NaN`
   adjusted close plus finite later values, and asserts `t2b_dividend` returns
   both `price` and `adj` rows for `GSPC`.

### Verification

- Focused: `tests/test_data.py tests/test_t2b.py tests/test_layout.py` — 14 passed.
- Full suite: 107 passed.
- Real local panel: merged GSPC `adj_price` is finite from 1950-01 to 2026-11
  (923 months); `t2b_dividend` now emits GSPC `price` and `adj` rows alongside
  SPY and N225.

### Concerns

- `results/tables/t2b_dividend.csv` is the Tier-1 artifact and stays empty:
  Shiller alone has no adjusted close, which is correct. The GSPC pair appears
  only in the Tier-2 run (`results/tier2`, git-ignored).
- Aligning on `YYYY-MM` assumes the vendor month-end and Shiller month-start
  labels refer to the same month, which holds for the monthly panels.
