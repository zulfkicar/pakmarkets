# Sources and methods

PakMarkets combines exchange reports, central bank publications and financial archives. The tables distinguish reported values, corrections and calculated indicators.

## 01   Data sources

Sources include daily quotation sheets, company notices, spreadsheets, statistical bulletins and historical price series. Where available, collection dates and file checksums identify the source material used for each calculation.

| Source | Coverage | Related table |
| --- | --- | --- |
| KHistocks / Business Recorder | Share prices and index levels | [Equities](https://zulfkicar.github.io/pakmarkets/#table/core.psx_daily_quotations) |
| Pakistan Stock Exchange | Lists of stocks in each index, futures reports, calendars and company notices | [Open interest](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_observation) |
| SCS Trade | Daily index levels to compare with KHistocks | [Index levels](https://zulfkicar.github.io/pakmarkets/#table/indices.scs_daily_levels) |
| Pakistan Mercantile Exchange | Contract codes, prices and trading volume | [Commodities](https://zulfkicar.github.io/pakmarkets/#table/core.pmex_source_post_date_eod) |
| State Bank of Pakistan | Interbank rates, auction results and economic statistics | [KIBOR](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_fixing) |

The observation cutoff is 30 September 2026. Coverage varies by series. Published schedules can include later dates. Some original downloads are no longer available, which limits independent reconstruction.

## 02   Record matching

Stock code and trading date identify each quotation in the archive of 723 codes. A code can change hands, so a continuous series of quotes under one symbol may span different companies. Prices are filed under the current code, while index and futures reports use the code printed at the time. A join on `symbol` therefore misses renamed companies. Shell prices appear under WAFI and Dawood Hercules prices under ENGROH.

### Companies missing from the archive

Most companies that left the exchange before 2017 are absent. No code in the archive has its last quotation between 2012 and 2016. In a comparison with PSX daily price files, about 34 of the 53 companies that traded in 2010, stopped before 2017 and were not simply renamed have no prices here. They include Unilever Pakistan, KASB Bank and Lafarge Pakistan Cement. The collection requested the provider's current codes and those still trading in July 2016, so most codes that stopped earlier were never requested. The gap goes back further than 2010: in the PSX pages for 2000, about 290 of 721 traded codes match nothing here, although some are earlier codes of companies that are included. Backtests on this archive have survivorship bias.

The Pakistan Stock Exchange (PSX) membership reports use 27 worksheet names for 17 indices. Each report establishes membership on its own date. Changes between reports remain unknown.

Futures codes can recur across contracts. The first and last request dates give the overall span of a code and cannot separate its contracts. Of 2,852 listed periods, 1,913 last more than a year. For 213 codes covering 10,513 records, the underlying contract remains uncertain.

The Karachi Interbank Offered Rate (KIBOR) series contains 45,126 quotes from 5,372 listed reports on 5,364 dates. On eight dates the source lists the same PDF twice, so 66 quotes are repeats. The report number distinguishes the two listings. Keep report number 1 to count each quote once. The tables retain the scale printed in each report.

[KIBOR report counts](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_document) · [Index membership](https://zulfkicar.github.io/pakmarkets/#table/core.psx_index_constituent_observation) · [Verification code](https://github.com/zulfkicar/pakmarkets/blob/main/verify_methods.py)

## 03   Price and volume checks

The four groups below account for all 3,629,228 daily share quotations. A price outside the reported range rules out some calculations. For example, an inconsistent opening price can invalidate the daily range while leaving a usable closing price.

| Row classification | Rows |
| --- | --- |
| Prices and volume passed the checks | 1,703,519 |
| Open, high, low or close recorded as 0 | 20,968 |
| Prices outside the daily range | 363,035 |
| Valid prices without recorded trading | 1,541,706 |

A quotation passes the full trading check when volume and all four prices are positive and the open and close fall between the low and high. Closing price indicators require only the relevant closes. The checks run in the order shown. Across all four groups, 1,577,434 quotations have zero volume.

**On days without a trade, the price carries forward.** Volume is 0 and PSX usually repeats the last price. The open and close usually hold that price. The provider records the high and low as 0 on most of these days, so PakMarkets fills them with that row's close. The fill covers 1,520,720 rows, or 42% of the table. The close can be used on these days, except for the placeholder prices and the four codes described below. The open is not a new opening trade. On 6,013 filled rows it differs from the close and falls outside the filled high and low. The table above counts these rows as outside the daily range.

Filled days have no range. Calculate average ranges and range-based volatility from rows with a volume above 0. The indicator tables were calculated before the fill, so their range measures are blank on the filled days and on later days whose window includes one. Recalculating them from the filled prices gives different results. The adjusted price table has the same fill in its original and adjusted highs and lows.

In the open, high, low and close, a 0 means that the price is missing. The close is 0 on 12,676 rows, or 0.35% of the table. Six codes account for 9,984 of them. Another 7,322 rows record trading but lack an open, high or low, and 970 rows without a trade lack an open. In the adjusted price table, the original columns hold 0 for a missing price and the adjusted columns are blank.

The average price is usually 0 on days without a trade. It is also 0 on all 69,839 traded rows from 12 May 2023 to 7 March 2024. Another 21,459 traded rows also have an average price of 0.

A gap in the archive alone cannot establish a market closure.

### Opening prices that repeat the previous close

From June 1998 to December 2001 and from 6 May 2005 to 1 November 2013, `open` equals the previous close on more than 99% of traded rows with a price range. The provider's file contains the same values. Do not use `open` in these periods for overnight gaps, intraday returns or Garman-Klass volatility. This also accounts for most of the 363,035 rows counted above as outside the daily range.

### Placeholder prices

On 1 January 2002, 2003 and 2004, 5 August 2008 and 24 September 2008, the archive replaces the last price of some untraded shares with a round number, usually PKR 10. This affects about 980 quotations in 394 codes, and some placeholders persist for weeks or years. Nestlé Pakistan moves from PKR 1,464.41 to 10.00 and then 1,330.00 in August 2008. The default indicators include the resulting false returns. Exclude moves into and out of these prices. The filled high and low carry the same placeholder, so take period highs and lows from rows with a volume above 0.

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

This entry is one reviewed example. The rest of the archive has not been screened in the same way, and at least 12 other closes from December 2008 to April 2009 fall far outside the day's range while the average price lies within it.

One quotation can enter multiple rolling averages. Comparing 43 numerical outputs over 2,194 ORM records gives 94,342 cells. With paired nulls equal and NumPy isclose relative and absolute tolerances both 1e-10, 752 cells change across 41 rows. Exact comparison finds 1,040 changes across 293 rows. The correction was recorded on 5 October 2026. The records do not establish which figures were available to traders in 2024.

[Correction journal](https://zulfkicar.github.io/pakmarkets/#table/corrections.psx_source_corrections) · [Updated calculations](https://zulfkicar.github.io/pakmarkets/#table/corrections.psx_corrected_features) · [Correction code](https://github.com/zulfkicar/pakmarkets/blob/main/src/pakmarkets/source_corrections.py)

## 04   Returns and price adjustments

Provider codes may be retrospectively relabelled. The 615 supported labels map to 605 securities and do not certify continuous identity. Before 11 November 2013, 1,852,400 quotes lack reference prices and 1,611,563 default log changes are populated. The optional conservative sample contains 1,744,303 one-step log changes overall. Quoted closes may have no trade. Return eligibility is a separate check. The indicator tables cover 74 original measures and 11 alternatives based on closing prices. The simple return equals the later close divided by the earlier close, minus one. It remains blank across a break in the series. A moving average over 20 observations requires 20 valid values, which may span more than 20 calendar days.

### Lucky Cement · April 2025

Lucky Cement split each share into five. From 21 to 25 April, the exchange suspended trading. The archive repeated the last close on all five days and recorded zero volume.

The pre-split close of PKR 1,751.45 equals PKR 350.29 per new share. On 28 April the shares closed at PKR 358.88, a gain of 2.45% for the same holding. Comparing the two quoted prices directly gives an apparent loss of 79.51%.

The adjusted series covers 815,000 quotations for 146 stock codes and 1,265 corporate actions. Capital adjustments account for changes such as share splits. Distribution adjustments also account for cash payouts. The share series accounts for changes in units. Volume also reflects consolidations and capital reductions. Capital prices include priced rights. Each admitted event applies to earlier quotes for that provider code through the selected cutoff. Continuity breaks still constrain returns. Archive coverage starts in 1998. Assessed prices start on 11 November 2013 and returns on 12 November. Check retrospective_price_eligible and gross_return_eligible.

**The adjusted price levels are not continuous.** From November 2013, the reference price is at least 1% below the previous close on 912 dates that have no factor. They affect 134 of the 146 codes, and 315 of the drops exceed 5%. The rows on both sides are marked retrospective_price_eligible, and only 40 of the dates carry open_notice_lead. Millat Tractors' 50% bonus on 22 June 2023 appears as a fall in the adjusted close from PKR 259.55 to 179.64. Of the 912 dates, 904 are dividends, bonuses, rights issues or demergers without a factor. Most are cash dividends, which affect only the distribution series. Of these, 179 dates in 75 codes also need a capital factor. Seven dates are quotation errors and one repeats the reset of the previous day.

Use gross_return within one gross_return_segment. It is blank on all 912 dates, so it avoids the false drops but does not give a complete long-run return.

The conservative_action_return column also excludes unresolved screened dates since the last trade. These retrospective factors have incomplete coverage and cannot certify information available at trading time.

### Gaps in calculated series

Four codes switch between two distant price levels: STML from June 2000 to May 2008, AATM mainly from 1998 to 2002, FRSM from 1998 to 2000, and ISL in June and July 2011. In April and May 2005, for example, STML alternated between about PKR 4 and PKR 43. The identity of the security across those jumps remains uncertain. The archive retains the quotations. Some log returns are blank, but the default indicators still contain 933 one-step returns across these jumps. Exclude the four codes over these periods. The stricter indicator series also excludes periods with gaps in reference price history.

Pakistan Mercantile Exchange (PMEX) reports omit volume on 47 rows. Trading status is unknown on those dates, leaving 145 gaps in the rolling share of observations without trading. Most other blanks in the PMEX indicators have a different cause. Returns and rolling measures are blank whenever a contract code has more than one quote on a posting date. One-step returns are available on 141,256 of 646,412 rows.

PMEX fields also change meaning over time. The source reports contain the same values.

- From 1 December 2020, high, low and volume for most products appear to cover only the last hours of each session. This is inferred from the size of the ranges and the session times. True range, average true range, close position and volume indicators are not comparable across that date.
- `close` equals the settlement price until 24 October 2020. From December 2020 it is usually close to the open.
- Settlement prices on untraded contracts are often fixed placeholders. Check `no_trade` before using them.
- Milli tola gold prices change unit by a factor of 1,000 in October 2024.

Daily changes in futures open interest stop on 12 May 2023. From 15 May 2023 the source workbooks begin with an empty sheet, which the calculation treats as a missing report. The [open interest records](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_observation) continue to September 2026.

Share indicators also restart after some public holidays for which no closure notice was found. The return after the holiday is blank, and longer windows start again. The closing price indicators use unadjusted prices.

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

The source inventory contains 1,093 repeats and 79 conflicts. Comparing the released fields except record ID gives 1,100 repeats and 72 conflicts. Seven WTL-SEP pairs match on all released values. The [duplicate records table](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_duplicate_row) identifies both rows in each pair. Counting both can overstate open interest. The 72 conflicts are not conflicting reports. They are different contracts whose codes were cut short, and 1,780 futures records have a shortened code.

Weekly futures reports state quantities in shares before 26 September 2005 and in contracts from that date.

For 61,204 combinations of PMEX contract code and posting date, the reported closing prices differ. The [comparison table](https://zulfkicar.github.io/pakmarkets/#table/extension.pmex_field_agreement) identifies the fields in dispute. The reported prices remain available in the quotation table.

Four indices appear in both KHistocks and SCS Trade. Excluding every repeated index/date key on either side, 29 of 18,362 matches differ by over 1% of the KHistocks close. A direct join gives 34 of 18,432. PakMarkets preserves both histories.

Some index records are wrong in the source and are not flagged:

- KHistocks levels for 7 January, 8 January, 25 March and 14 April 2015 are the 2016 values for the same dates.
- The KHistocks KSE-100 close is 0 on five dates in September 2000.
- Index weights do not add up to about 100% on 60 dates. Between 19 October 2017 and 1 January 2018 the totals reach 465%. On four dates in October 2021 every weight is 0.

The main KIBOR table contains two misprinted bids for 22 December 2006, 1,029.00 and 1,045.00. In six other quotations the bid is above the offer.

### Matching companies across dates

The [security lookup](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_to_durable_mapping) links 615 codes to 605 securities. The remaining 3,758 codes have no confirmed match. The [dated records](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_identifier_validity_assertion) show when each match has support.

### Reliance Insurance bonus issue

Reliance Insurance’s 51% bonus issue had an ex-date of **6 May 2025**. Five PSX quotation sheets dated 8–14 April printed `06-May-3035`. Sixteen subsequent sheets from 16 April through 9 May give `06-May-2025`, including the 6 May quotation sheet (page 23, row 23). All list the same book closure period of 8–15 May 2025.

For action IDs 114733–114737, `ex_date` uses the confirmed date in the [notices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation), [action terms](https://zulfkicar.github.io/pakmarkets/#table/research.actions) and [bonus eligibility](https://zulfkicar.github.io/pakmarkets/#table/core.psx_action_factor_eligibility) tables. The original wording remains in `terms` and `reported_terms`. The five notices describe one event.

### Dates and coverage of company notices

For 114,737 of the 116,130 notices, `announcement_date` is the date of the PSX quotation sheet that printed the notice. PSX repeats a notice on many sheets, so one event can carry many of these dates. Do not use the column to date an announcement.

The sheets cover 55% of trading sessions from 30 May 2014 to 24 July 2026, chosen because a reference price changed on that day. About 2,800 printed notices were lost in extraction, although nearly all of the events appear on other sheets. The absence of a notice does not show that no event took place.

### Ex-dates before August 2016

PSX sheets from 2014 to July 2016 print both the last date with entitlement and the first date without it. For these sheets, `ex_date` holds the last date with entitlement and is usually seven days early. This affects 7,238 of the 7,244 notices with an ex-date before 5 August 2016 in the [notices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation), [action terms](https://zulfkicar.github.io/pakmarkets/#table/research.actions) and [bonus eligibility](https://zulfkicar.github.io/pakmarkets/#table/core.psx_action_factor_eligibility) tables. The open_notice_lead flags before 15 August 2016 fall on the wrong days for the same reason. The adjustment factors that were checked use the correct dates.

Only 728 of the 116,130 notices carry a stock code, and many company names contain stray spaces.

### Publication dates and revisions

The first publication dates of the 1,265 corporate actions are unconfirmed. The 9,897 economic observations may reflect later revisions. Historical backtests require independent evidence of what was public on each date.

### Reproducing the checks

After downloading all tables, install PyArrow, pandas and NumPy and run the [verification script](https://github.com/zulfkicar/pakmarkets/blob/main/verify_methods.py) from the project folder. It checks quotation counts, the Lucky Cement split, the number of cells changed by the ORM corrections, KIBOR report and row counts, PMEX volumes and links between tables. It does not check KIBOR rate values or recalculate the indicators.

```
python verify_methods.py dataset
```

[Download tables and field definitions](https://zulfkicar.github.io/pakmarkets/#files) · [Browse the source repository](https://github.com/zulfkicar/pakmarkets)
