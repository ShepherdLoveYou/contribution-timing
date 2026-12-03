# Data

## Tier 1 — shipped with the repository

| File | Source | Licence | Coverage |
|---|---|---|---|
| `shiller_sp500_monthly.csv` | Robert Shiller's `ie_data` series, mirrored by the `datasets/s-and-p-500` project | Public / academic use | 1871-01 → present, monthly |
| `dtb3.csv` | FRED series `DTB3`, 3-month Treasury bill secondary market rate | Public (US government data) | 1954-01 → present, daily |

`shiller_sp500_monthly.csv` carries more columns than the analysis uses
(dividend, earnings, CPI, long interest rate, PE10). They are kept so the
provenance is inspectable; `ct.data.load_shiller` reads `Date` and `SP500`
only.

**Price-only.** Both files are price/index levels, not total-return series.
Every primary table in the paper is computed on price-only data, for the reason
given in the design: long histories exist only as price indices, and mixing
conventions inside one cross-section would contaminate the sign dispersion that
is the dependent variable.

## Tier 2 — fetched by the user

`data/eodhd/` is git-ignored. It is populated by

```bash
EODHD_TOKEN=xxxx python scripts/fetch_eodhd.py
```

The vendor licence does not permit redistributing the prices, so the panel
cannot ship with the repository. `ct.data.load_eodhd_dir()` reads whatever
`fetch_eodhd.py` wrote; the file format is documented in that script's
docstring.

The panel composition is auditable from the committed CSVs even though the
prices are not shipped. The universe lists 72 symbols and all 72 returned a
valid history; cleaning keeps 54 and drops 18. `results/tier2/tables/t0_fetch.csv`
records each symbol's status, first and last date, row count and byte size;
`results/tier2/tables/t0_cleaning.csv` records every keep and drop with its
reason. No series was backfilled, interpolated or fabricated. The `status`
field in `t0_fetch.csv` records whether a fetch produced a readable JSON
history (`ok`), not the HTTP status code returned by the vendor.

## Known data problems

These are the reason `ct.cleaning` exists. They are recorded here so a reader
does not have to rediscover them; the authoritative list, including every
duplicate drop, is `results/tier2/tables/t0_cleaning.csv`.

| Series | Problem | Disposition |
|---|---|---|
| `BVSP.INDX` (Brazil) | `min(price)` returned as 0.00 and `max/min` above 10⁹ — vendor artefact compounded by hyperinflation | Dropped by the `extreme_ratio` rule |
| `IYT.US` (transport ETF) | `min` 7.80, `max` 691,436, ratio 88,625 — split adjustment error | Dropped by the `extreme_ratio` rule |
| `MXX.INDX` (Mexico) | ratio 1,533 across a currency redenomination | Kept, with `hyperinflation_flag` visible in T1 |
| 16 duplicate listings (`SPY.US`, `QQQ.US`, `DIA.US`, `IWM.US`, `DJI.INDX`, `IXIC.INDX`, `EWJ.US`, `EWU.US`, …) | A shorter history of a market already represented by a longer series | Dropped by the `duplicate_market` rule |

## The cash rate before 1954

`DTB3` starts in 1954. `ct.data.cash_rate` returns 0.0 for earlier dates rather
than extrapolating, which would overstate the funding cost. The funding table
(T4) is therefore restricted to the post-1954 window, and the paper says so in
the limitations section.
