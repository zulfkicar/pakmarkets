# Sources and methods

PakMarkets combines exchange reports, central bank publications and financial archives. The tables distinguish reported values, corrections and calculated indicators.

## 01   Data sources

Sources include daily quotation sheets, company notices, spreadsheets, statistical bulletins and historical price series. Where available, collection dates and file checksums identify the source material used for each calculation.

| Source | Coverage | Related table |
| --- | --- | --- |
| KHistocks / Business Recorder | Original share prices and index levels | [Equities](https://zulfkicar.github.io/pakmarkets/#table/core.psx_daily_quotations) |
| Pakistan Stock Exchange | Lists of stocks in each index, futures reports, calendars and company notices | [Open interest](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_observation) |
| SCS Trade | Daily index levels to compare with KHistocks | [Index levels](https://zulfkicar.github.io/pakmarkets/#table/indices.scs_daily_levels) |
| Pakistan Mercantile Exchange | Contract codes, prices and trading volume | [Commodities](https://zulfkicar.github.io/pakmarkets/#table/core.pmex_source_post_date_eod) |
| State Bank of Pakistan | Interbank rates, auction results and economic statistics | [KIBOR](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_fixing) |

The observation cutoff is 30 September 2026. Coverage varies by series. Published schedules can include later dates. Some original downloads are no longer available, which limits independent reconstruction.

## 02   Record matching

Stock code and trading date identify each quotation in the archive of 723 codes. A code can change hands, so a continuous series of quotes under one symbol may span different companies.

The Pakistan Stock Exchange (PSX) membership reports use 27 worksheet names for 17 indices. Each report establishes membership on its own date. Changes between reports remain unknown.

Futures codes can recur across contracts. The first and last request dates distinguish periods of use. For 213 codes covering 10,513 records, the underlying contract remains uncertain.

The Karachi Interbank Offered Rate (KIBOR) series contains 45,126 quotes from 5,372 reports on 5,364 dates. Matching by date alone would combine separate reports on eight dates. The report number distinguishes them without implying a publication order. The tables retain the scale printed in each report.

[KIBOR report counts](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_document) · [Index membership](https://zulfkicar.github.io/pakmarkets/#table/core.psx_index_constituent_observation) · [Verification code](https://github.com/zulfkicar/pakmarkets/blob/main/verify_methods.py)

## 03   Price and volume checks

The four groups below account for all 3,629,228 daily share quotations. A price outside the reported range rules out some calculations. For example, an inconsistent opening price can invalidate the daily range while leaving a usable closing price.

| Row classification | Rows |
| --- | --- |
| Prices and volume passed the checks | 1,703,519 |
| Missing, zero or negative price | 1,541,625 |
| Prices outside the daily range | 357,024 |
| Quote without recorded trading | 27,060 |

A quotation passes the full trading check when volume and all four prices are positive and the open and close fall between the low and high. Closing price indicators require only the relevant closes. Missing prices remain blank. A gap in the archive alone cannot establish a market closure.

### Orient Rental quotation correction

On 14 May 2024, the archive recorded a closing price of PKR 129.80 for Orient Rental (ORM). The PSX quotation sheet showed PKR 6.90. The corrections table records six differences while preserving the original quotation in the daily series.

| Field | Archive | Reviewed |
| --- | --- | --- |
| Open · PKR | 131.00 | 6.90 |
| High · PKR | 132.00 | 6.90 |
| Low · PKR | 129.12 | 6.90 |
| Close · PKR | 129.80 | 6.90 |
| Volume · shares | 6,048 | 1,500 |
| Reference price · PKR | 129.82 | 6.99 |

One quotation can enter multiple rolling averages. Comparing 43 numerical outputs over 2,194 ORM records gives 94,342 cells. With paired nulls equal and NumPy isclose relative and absolute tolerances both 1e-10, 752 cells change across 41 rows. Exact comparison finds 1,040 changes across 293 rows. The correction was recorded on 5 October 2026. The records do not establish which figures were available to traders in 2024.

[Correction journal](https://zulfkicar.github.io/pakmarkets/#table/corrections.psx_source_corrections) · [Updated calculations](https://zulfkicar.github.io/pakmarkets/#table/corrections.psx_corrected_features) · [Correction code](https://github.com/zulfkicar/pakmarkets/blob/main/src/pakmarkets/source_corrections.py)

## 04   Returns and price adjustments

Provider codes may be retrospectively relabelled. The 615 supported labels map to 605 securities and do not certify continuous identity. Before 11 November 2013, 1,852,400 quotes lack reference prices and 1,611,563 default log changes are populated. The optional conservative sample contains 1,744,303 one-step log changes overall. Quoted closes may have no trade. Return eligibility is a separate check. The indicator tables cover 74 original measures and 11 alternatives based on closing prices. The simple return equals the later close divided by the earlier close, minus one. It remains blank across a break in the series. A moving average over 20 observations requires 20 valid values, which may span more than 20 calendar days.

### Lucky Cement · April 2025

Lucky Cement split each share into five. From 21 to 25 April, the exchange suspended trading. The archive repeated the last close on all five days and recorded zero volume.

The pre-split close of PKR 1,751.45 equals PKR 350.29 per new share. On 28 April the shares closed at PKR 358.88, a gain of 2.45% for the same holding. Comparing the two quoted prices directly gives an apparent loss of 79.51%.

The adjusted series covers 815,000 quotations for 146 stock codes and 1,265 corporate actions. Capital adjustments account for changes such as share splits. Distribution adjustments also account for cash payouts. The share series accounts for changes in units. Volume also reflects consolidations and capital reductions. Capital prices include priced rights. Each admitted event applies to earlier quotes for that provider code through the selected cutoff. Continuity breaks still constrain returns. Archive coverage starts in 1998. Assessed prices start on 11 November 2013 and returns on 12 November. Check retrospective_price_eligible and gross_return_eligible. The conservative_action_return column also excludes unresolved screened dates since the last trade. These retrospective factors have incomplete coverage and cannot certify information available at trading time.

### Gaps in calculated series

In April and May 2005, prices under the code STML alternated between about PKR 4 and PKR 43. The identity of the security across those jumps remains uncertain. The archive retains the quotations, with 16 log returns left blank. The stricter indicator series also excludes periods with gaps in reference price history.

Pakistan Mercantile Exchange (PMEX) reports omit volume on 47 rows. Trading status is unknown on those dates, leaving 145 gaps in the rolling share of observations without trading.

Early observations of broad money (M2) and reserve money are 25 to 35 days apart. The economic series include elapsed days between observations so that users can distinguish a 12-observation window from 12 calendar weeks.

[Adjusted prices](https://zulfkicar.github.io/pakmarkets/#table/prices.adjusted_history) · [Stricter checks](https://zulfkicar.github.io/pakmarkets/#table/extension.psx_features_conservative) · [Calculation code](https://github.com/zulfkicar/pakmarkets/blob/main/src/pakmarkets/feature_engine_v1.py)

## 05   Validation and limitations

The sample below covers 300 values from source files and 304 calculated values. Unresolved entries could not be confirmed. The results describe this sample only.

| Sample | Matched | Unresolved |
| --- | --- | --- |
| Values from source files | 225 / 300 | 75 |
| Calculated values | 232 / 304 | 72 |

Of the 232 matching calculations, 230 agreed exactly and two fell within the numerical tolerance.

### Duplicate and conflicting records

The source inventory contains 1,093 repeats and 79 conflicts. Comparing the released fields except record ID gives 1,100 repeats and 72 conflicts. Seven WTL-SEP pairs match on all released values. The [duplicate records table](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_duplicate_row) identifies both rows in each pair. Counting both can overstate open interest.

For 61,204 combinations of PMEX contract code and posting date, the reported closing prices differ. The [comparison table](https://zulfkicar.github.io/pakmarkets/#table/extension.pmex_field_agreement) identifies the fields in dispute. The reported prices remain available in the quotation table.

Four indices appear in both KHistocks and SCS Trade. Excluding every repeated index/date key on either side, 29 of 18,362 matches differ by over 1% of the KHistocks close. A direct join gives 34 of 18,432. PakMarkets preserves both histories.

### Matching companies across dates

The [security lookup](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_to_durable_mapping) links 615 codes to 605 securities. The remaining 3,758 codes have no confirmed match. The [dated records](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_identifier_validity_assertion) show when each match has support.

### Reliance Insurance bonus issue

Reliance Insurance’s 51% bonus issue had an ex-date of **6 May 2025**. Five PSX quotation sheets dated 8–14 April printed `06-May-3035`. Sixteen subsequent sheets from 16 April through 9 May give `06-May-2025`, including the 6 May quotation sheet (page 23, row 23). All list the same book closure period of 8–15 May 2025.

For action IDs 114733–114737, `ex_date` uses the confirmed date in the [notices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation), [action terms](https://zulfkicar.github.io/pakmarkets/#table/research.actions) and [bonus eligibility](https://zulfkicar.github.io/pakmarkets/#table/core.psx_action_factor_eligibility) tables. The original wording remains in `terms` and `reported_terms`. The five notices describe one event.

### Publication dates and revisions

The first publication dates of the 1,265 corporate actions are unconfirmed. The 9,897 economic observations may reflect later revisions. Historical backtests require independent evidence of what was public on each date.

### Reproducing the checks

After downloading all tables, install PyArrow, pandas and NumPy and run the [verification script](https://github.com/zulfkicar/pakmarkets/blob/main/verify_methods.py) from the project folder. It checks quotation counts, the Lucky Cement split, ORM corrections, KIBOR rates, PMEX volumes and links between tables.

```
python verify_methods.py dataset
```

[Download tables and field definitions](https://zulfkicar.github.io/pakmarkets/#files) · [Browse the source repository](https://github.com/zulfkicar/pakmarkets)
