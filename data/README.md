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

## Known data problems

These are the reason `ct.cleaning` exists. They are recorded here so a reader
does not have to rediscover them.

| Series | Problem | Disposition |
|---|---|---|
| `BVSP.INDX` (Brazil) | `min(price)` returned as 0.00 and `max/min` above 10⁹ — vendor artefact compounded by hyperinflation | Dropped by the `nonpositive` and `extreme_ratio` rules |
| `IYT.US` (transport ETF) | `min` 7.80, `max` 691,436, ratio 88,625 — split adjustment error | Dropped by `extreme_ratio` |
| `MXX.INDX` (Mexico) | ratio 1,533 across a currency redenomination | Flagged; excluded from the cross-section where the de-dup rule keeps a longer series |
| `RTL.US` (retail property) | Delisted 2023-09, so its history ends mid-sample | Kept only in the survivorship note, never in the cross-section |
| `FTSE.INDX`, `SPTSX.INDX` | Vendor returns no usable series | Not in the universe; `EWU.US` and `GSPTSE.INDX` cover the same markets |

## The cash rate before 1954

`DTB3` starts in 1954. `ct.data.cash_rate` returns 0.0 for earlier dates rather
than extrapolating, which would overstate the funding cost. The funding table
(T4) is therefore restricted to the post-1954 window, and the paper says so in
the limitations section.
