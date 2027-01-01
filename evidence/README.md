# What changed in PakMarkets V1

**30 December 2026 revision** · [Using the dataset](../README.md) · [Methods](../METHODS.md) · [Historical research files](../HISTORICAL.md)

This guide compares the 30 and 29 December editions. The files below identify observations, source pages and decisions. Dates in a report, the day a price changed and the next trade can all differ. Each comparison has its own unit. The counts across sections overlap.

## Which series should I use?

| Question | Start with | What to check |
|---|---|---|
| What did the provider record? | `core.psx_daily_quotations` | Read `price_basis` and `reference_basis`. A reported price can have zero volume. |
| How would the indicators change under documented corrections? | `corrections.psx_corrected_features` | Includes all dates for the 78 affected codes. Use the corresponding original indicators elsewhere. |
| What happened between actual trades, including cash distributions? | `prices.adjusted_history` | Inspect the previous trade date and `return_status`. Require `gross_return_eligible` for reported references. The conservative return also excludes open notices inside the interval. |
| How far back can I test a historical signal? | [Separate research files](../HISTORICAL.md) | Keep later observations, reconstructed memberships and outcomes out of features. None of the samples certifies what was known at the time. |

## Eight earlier exceptions

| Check | Treatment in this revision |
|---|---|
| Index calendar | `include_in_session_series` selects 40,847 of 40,851 levels. Four KHistocks rows dated Saturday 30 October 2010 remain in the source. The ALLSHR capitalisation differs from Friday's. |
| Missing lookup rows | All 723 quoted codes have rows. For 47 of the 65 additions there are [7,478 same-day ISIN matches](dated-isin-matches.csv), including 3,286 with volume. [18 more codes](unresolved-symbols.csv) lack this index evidence. The [research archive](../HISTORICAL.md#historical-instrument-checks) has five separate leads and 544 corroborating prices. One candidate for GHGLR1 conflicts with the [17 GHGLR2 workbook entries](ghgl-rights-conflict.csv). None is a join key. None of the 65 receives a permanent security ID. The constituent summary adds eight pairs and updates 551 existing pairs through 30 September. |
| Adjustment timing | Of 4,570 events, 4,566 agree with the same-day reference to within PKR 0.02. Check `matching_reference_date` and `price_confirmation` for the [four zero-volume cases](no-trade-quotations.csv). SARC, SCL and UPFL use the close and next reference. JKSM also needs the 29 September 2026 XD quotation. SARC's precise legal date remains uncertain. |
| Missing resets | All 64 later reference falls match existing actions. Of 4,845 comparisons, 4,844 exceed 0.5% in integer paisa. RMPL on 26 August 2022 is exactly 0.5%. Its event remains. |
| Legacy security flags | `identity_lookup_supported` retains the older decision. `current_lookup_supported` reflects revised support on 98,023 rows across 15 tickers and leaves 14,446 rows unknown. Neither identifies an issuer through every code change. |
| Futures | `contract_code_as_printed` preserves earlier strings, including 1,784 affected observations. The 347,306 original record IDs now reconcile to 2,812 histories by restored code and report block. The optional archive includes the 2,852 printed histories. Grouping changes the totals for 96 codes. |
| August 2022 index coverage | 23 reports, 22 populated dates. `first_report_date` is 1 August and `first_member_date` is 2 August. The optional archive has 1,001 estimates for 1 August without weights. |
| Treasury bills | Use `event_auction_date` and review `auction_date_status` for bills [495 and 608](bill-dates.csv). The summaries show issue dates. [Bill 546](auction-546.csv) has a verified 7 August 2019 auction date. Its PKR 34.2192476 million proceeds conflict remains. Nine numerical conflicts still stay out of indicators. |

## Recovered price references

The [direct matches](november-direct.csv) and [historical symbols](november-alternate.csv) preserve field ten, the rounded price, source URL, line number and file digest. Together they supply 1,517 references for 4–8 November 2013, including all 1,496 traded observations and 21 inactive ones. The exchange prices agree at paisa precision and volumes match. The 178 alternate rows have [50 dated code pairs](ticker-review.csv) and [551 later comparisons](ticker-checks.csv). These are retrospective identity checks.

Fourteen rows receive different calculated price limits, including one inactive observation. FABL and PICT no longer exceed the calculated bounds. This evidence does not establish a complete earlier dividend history. The strict return and indicator screens still start on 11 November 2013.

## Using the correction journal

The journal contains 681 field changes on 138 symbol-date pairs. Apply every field for a selected code to a copy of its quotation history before calculating indicators. The example below assumes a matching checkout and installation in `dataset`. Run it from the project root.

```python
from pathlib import Path
import pandas as pd
from src.pakmarkets.source_corrections import apply_public_corrections

tables = Path("dataset/tables")
prices = pd.read_parquet(
    tables / "core.psx_daily_quotations.parquet",
    filters=[("symbol", "=", "BML")],
)
journal = pd.read_csv(
    tables / "corrections.psx_source_corrections.csv",
    dtype={"symbol": str},
)
fixed = apply_public_corrections(prices, journal.loc[journal.symbol == "BML"])
print(fixed.loc[fixed.trading_date == "2021-10-29",
                ["symbol", "trading_date", "close", "volume", "price_basis"]])
```

For BML the provider recorded PKR 2.48 and zero volume. Under the contemporary ticker SMBL, the [closing report](https://dps.psx.com.pk/download/closing_rates/2021-10-29.pdf#page=12) and [daily quotation](https://dps.psx.com.pk/download/quote/2021-10-29.pdf#page=20) support PKR 2.40 and 68,500 units. The original frame is unchanged. The function checks the source key, original value and [complete set of edits](../src/pakmarkets/correction_groups.csv) at each selected observation. It rejects partial groups, altered methods, negative replacements and repeat application. Use the original V1 quotation table for adjusted returns. The adjusted-return function rejects rows labelled as corrected trades, corrected inactive rates or derived inactive references. Retain the basis columns when moving data between calculations.

- **48 traded observations.** [45 corrections using closing summaries](trade-corrections.csv) and [three using closing reports](additional-trade-corrections.csv) include 14 previously missing trades for 856,188 units. See the [closing files](closing-file-checks.csv), [report pages](closing-report-checks.csv) and [additional publication](additional-publications.csv).
- **90 inactive observations.** [68 carried rates](nontrading-carries.csv) and [22 other marks](other-inactive-rates.csv) retain zero volume. The 270 flat open, high and low fields are synthetic. The journal labels 88 derived references separately and clears 15 carried averages. See [additional stale quotes](extra-stale-quotes.csv).
- **Effects on calculations.** [By ticker](corrected-indicators.csv), 145,284 of 19,568,784 outputs differ across 23,067 symbol-date pairs. A correction can change later rolling calculations. See [86 comparisons with corrected inputs](corrected-comparisons.csv). Do not splice the correction journal directly into an investor return index. The optional archive reports 48 price ratios and withholds POML because a distribution intervenes.

## Changes between trades

[Every changed return](return-changes.csv) has a previous trade, an ending date and both editions' results. Of 379 intervals, 376 gain a conservative return and three lose one. These changes leave **1,083,238 conservative intervals**, a net increase of 373.

- In [December 2014](december-intervals.csv), 25 trade intervals are restored and six controls stay unchanged. [152 readings](december-sources.csv) distinguish trades from prices carried on zero volume. BATA's return from 10 to 12 December is 3,325.50 / 3,326 − 1. The 11th has no trade return.
- The [notice decisions](notice-decisions.csv) cover 609 dates. Of these, 358 repeated a booked event, including [53 changed schedules](replacement-schedules.csv). This restores 350 conservative returns without a second credit. The [notice pages](notice-pages.csv) link the evidence. One further date is the fund payment below. The remaining 250 dates exclude 224 otherwise eligible returns, including 45 where the open notice falls only inside the interval.
- The [UBLPETF evidence](ubl-2020.csv) includes [fund accounts](https://dps.psx.com.pk/download/attachment/153445-1.pdf#page=7) for PKR 0.0655 per unit on 24 June 2020. The ex-session is 25 June. The preceding 57 quotations receive the factor once. The 23–25 June holding return is (11.23 + 0.0655) / 11.44 − 1, about −1.2631%.
- The defaults withdraw NCPL on 27 March 2020, SRVI on 26 October 2021 and BML on 1 November 2021. NCPL relied on faulty prices. The other two intervals crossed previously missing trades.

## The 151 original reference falls

[The complete review](reviewed-falls.csv) preserves the original comparison alongside its disposition. **132 have a specific explanation.** These include 53 delayed single events, four [multiple entitlements](multiple-entitlements.csv), 29 stale quotations, 16 corrected trades, 22 repeated rates, four buybacks, two fund conversions, one right opening and the UBLPETF payment. A match to a reference price alone does not justify an investor return. See [delayed matches](delayed-matches.csv), [long gaps](long-gap-calculations.csv), [dated notices](long-gap-notices.csv), [extended sources](extended-sources.csv) and [supporting publications](supplementary-sources.csv).

**16 comparisons require qualifications.** Eight have partial payout evidence. Five [Feroze1888 payments](holder-specific-distributions.csv) depend on which shareholder received the money. Three [Treet certificate cases](certificate-comparisons.csv) depend on how shares delivered on redemption are valued. Two additional Treet years are controls. The [preference and certificate records](preference-and-certificates.csv) document the terms. A price fit does not establish a valuation rule or a holder's conversion decision.

### Three price differences

For these three remaining cases, the [issuer and clearing documents](payment-and-rights-sources.csv), [contemporaneous notices](remaining-payout-sources.csv), [index workbooks](three-cases-index.csv) and [price registers](three-cases-register.csv) answer different questions. The [two issuer cash amounts](verified-cash-comparisons.csv) are distinct from the changes in exchange marks. Neither has a new price factor.

**ADMM · 22 October 2018.** [Artistic Denim](https://dps.psx.com.pk/download/document/153566.pdf#page=48) confirms that it paid PKR 2.50 for the 2018 financial year. The amount times 84 million shares gives the reported PKR 210 million. Subtracting the payout from 66.00 gives 63.50. The exchange prints 63.60 on 17–19 October without a trade. The actual closes were PKR 66.00 on 16 October and 64.50 on 22 October. Using the confirmed payment gives (64.50 + 2.50) / 66.00 − 1, or +1.5152% before costs and tax. That separate cash calculation does not settle the PKR 0.10 discrepancy.

**MSOTPS · 20 November 2025.** Pages 26 and 27 of the [8 October report](https://dps.psx.com.pk/download/quote/2025-10-08.pdf#page=26) use a currency amount and a percentage for 1.82. [Masood Textile's subsequent accounts](https://masoodtextile.com/docs/interim/Half%20Year%20-%20Dec%202025.pdf#page=16) give PKR 1.8183 per preference share and PKR 50.003 million paid, consistent with 27.5 million shares. The price calculation gives 9.76 − 1.8183 = 7.9417. The exchange shows 9.58 for 24 inactive sessions before the provider's reference changes. One register archive dated 5 November contains a member dated 6 November. The dated constituent workbooks confirm the marks independently. All 2,650 provider rows have zero volume. There is no trade return to estimate.

**JSBLR1 · 10 July 2023.** [The clearing notice](https://dps.psx.com.pk/download/attachment/211597-1.pdf#page=3) identifies the right as PK0088203069. On 7 July the KSE All Shares workbook records 9,000 units at PKR 4.39. The [closing file](https://dps.psx.com.pk/download/mkt_summary/2023-07-07.Z) omits the right. It is the sole positive-volume omission among 542 constituents. The [bank-sector and market totals](rights-volume.csv) both differ by exactly 9,000. July 10 reconciles. The 6 July register shows the same 5.39 mark and 4.39 lower limit for JSBL and the right. The [7 July archive](https://dps.psx.com.pk/download/symbol_price/2023-07-07.zip) shows a 0.01 mark for the right. The [10 July closing report](https://dps.psx.com.pk/download/closing_rates/2023-07-10.pdf#page=2) confirms the 0.01 reference and 0.22 close. The archive date does not establish publication time. [Settlement was scheduled for 11 July](https://dps.psx.com.pk/download/attachment/211459-1.pdf). The evidence does not establish settlement, cancellation or the reason for the reference change.

## Verify a matching installation

Run `python verify_methods.py dataset` for table and field checks, `python verify_revision.py dataset` for these exceptions, `python verify_series.py dataset` for the default series and `python verify_corrections.py dataset` for the corrected copy. To verify the research archive, append `--historical path/to/pakmarkets-V1-historical-research.zip` to the revision check. See [sources and attribution](../RIGHTS.md) for the distinction between the compilation and the source publications.
