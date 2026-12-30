# Sources and methods

A quotation tells you what the source reported on a date. A return measures the change between two trades. For thinly traded shares those dates can be months apart. The following sections explain how PakMarkets V1, revision of 29 December 2026, handles those distinctions.

## Known limits of V1

- The series are retrospective. Older delisted companies are underrepresented. None of the adjusted rows certifies when all its inputs became public.
- Adjusted history covers 454 of 723 quoted codes. No dividend, bonus or rights adjustment precedes 11 November 2013. Later coverage also has gaps. An assessed price can still span an unresolved event.
- Some reference prices are inferred. Early opening prices, placeholder values and reused codes can make price changes misleading. An untraded quote gives no evidence that an investor could have bought or sold at that price.
- Daily quotation sheets used for the notice table end on 24 July 2026. The market archive continues through 30 September. The reset table lacks 64 later reference changes above 0.5%.
- The exchange sometimes revises notice dates. PMEX reporting changes in 2020, and index weights and KIBOR quotations contain source errors described below.

## 01 Data sources

| Source | Records | Start here |
|---|---|---|
| KHistocks and Business Recorder | Daily stock quotations and index levels | [Equities](https://zulfkicar.github.io/pakmarkets/#table/core.psx_daily_quotations) |
| Pakistan Stock Exchange (PSX) | Quotations, company notices, index members, futures and trading calendars | [Company notices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation) |
| SCS Trade | Independent series of index levels | [Index levels](https://zulfkicar.github.io/pakmarkets/#table/indices.scs_daily_levels) |
| Pakistan Mercantile Exchange (PMEX) | Contract prices, trading volume and specifications | [Commodities](https://zulfkicar.github.io/pakmarkets/#table/core.pmex_source_post_date_eod) |
| State Bank of Pakistan | Interest rates, auctions and economic statistics | [KIBOR](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_fixing) |

Share quotations run from 30 June 1998 through 30 September 2026. The economic series reach back to June 1969. Coverage varies by table. A later book closure or maturity can appear on an earlier report. Some original files are no longer available at their publisher addresses.

The [adjustment evidence](https://zulfkicar.github.io/pakmarkets/#table/prices.event_evidence) contains 60,583 references. A reference identifies a document by checksum and gives the page. Exactly 96 PDFs have hosted copies and entries in `documents.csv`. A reference to another sheet does not mean the sheet is included. A page can confirm a quotation or a marker without proving the entire calculation.

## 02 Record matching

### Companies missing from the archive

The price provider groups quotations under a later code in some histories. Shell quotations appear under WAFI. Index and futures files retain their contemporary labels. A code can also be reassigned. No series in the price table has its final quotation between 2012 and 2016. The collection used a later list of codes, so a study of companies that survived can overstate historical results.

The [lookup](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_to_durable_mapping) links 663 codes to 623 securities. Among the 723 quoted codes, 613 have a supported lookup and 65 have no lookup row. AEL, FFLNV and GTECH have adjusted histories despite missing lookup rows. Keep unmatched records visible with a left join. Where identity matters, check the dated constituent record, class and ISIN. An ISIN observed at both ends of a period does not establish every intervening date.

For compatibility, `identity_lookup_supported` in adjusted history records the original V1 mapping. It differs from the revised lookup on 98,023 rows across 15 codes. Use the lookup itself for revised mappings. Do not merge a right, preference share or futures contract into an ordinary share because its name is similar.

### Company notices and dates

The 190,046 [notice rows](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation) include 188,653 from 2,993 daily sheets covering 3,007 sessions from 30 May 2014 through 24 July 2026. Thirteen dates had no file and one returned an empty file. The remaining 1,393 records came from other sources. This is a record of printed material. One payout can be repeated on many days, and 765 rows are labelled `page_text_not_a_notice`.

In this revision 1,342 newly collected PDFs contributed 61,444 notices. Another 12,472 came from sheets already held. Three previously collected sheets had no notices in the earlier release. Counting by dates instead, 61,618 notices cover 1,345 newly represented dates and 12,298 came from dates already represented.

| Field | Meaning |
|---|---|
| `action_id` | One source entry. Use it to join the notice, terms and bonus checks. Existing notice IDs are unchanged. |
| `sheet_date` | Date of this PSX sheet. A repeat has its own date. |
| `first_sheet_date` | Earliest retained appearance of matching terms and closure. Earlier publication elsewhere is possible. |
| `announcement_date` | Date from a payout announcement or a unique match to one. Available on 8,751 rows. |
| `ex_date` | First date without the entitlement where established. Inspect `date_basis` for inferred and corrected dates. |
| `event_id` | A reviewed economic action. Count these IDs when studying factors. |

Early sheets also give a last date **with** entitlement. The revision moved 7,244 ex-dates that previously used the wrong side of this boundary. Where the printed ex-date is a dash, some dates follow the last cum-entitlement date and session calendar. Different sheets still give different ex-dates for 1,012 entries across 189 closures. In a separate comparison of matching terms, at least 139 closures have conflicting dates. The economic adjustment can occur on a different date from the printed ex-date.

Among the first 146 adjusted codes, 66 added events have a most frequently printed ex-date earlier than the adjustment. For the 308 added codes, 71 events have at least one cited notice with a later ex-date. These are different comparisons. Use the notice table for what was printed and the factor table for when the adjustment took effect.

In October 2014 the printed PTC on four Treet rows describes certificates. The footnotes give TCLTC. Use the reviewed identity instead of joining PTC to Pakistan Telecommunication. The seven notices for Fauji Fertilizer Bin Qasim's September 2017 interim payout refer to FFBL. Repeated reports do not generate extra dividends.

For BankIslami's BIPLSC certificates, closures begin one to three days before month end. Notice IDs 117774 and 157675 both give the corrected closure of 29–30 November 2020.

### Reliance Insurance bonus issue

Six April 2025 sheets printed a year of 3035. Twenty later notices support **6 May 2025** for the 51% RICL bonus. The corrected date appears on IDs 114733–114737 and 183217. For the first five, `reported_terms` in `research.actions` retains the misprint. Murree Brewery's printed 1,500% bonus in 2016 is retained as source text and excluded from adjustment factors.

## 03 Price and volume checks

The four groups below cover all daily share quotations. The trading check requires positive prices and volume, with open and close inside the reported range. A closing price can remain useful when another field fails.

| Quotation group | Rows |
|---|---:|
| Prices and trading volume pass | 1,703,519 |
| At least one of open, high, low or close is zero | 20,810 |
| All prices positive but the range is inconsistent | 363,033 |
| Range passes with no trading volume | 1,541,866 |

A total of 1,577,434 rows have no volume. When a share did not trade, a high or low of zero was filled with the quoted close on 1,520,720 rows. The close usually carries forward. The close can also move after an entitlement. A zero close still means the price is unavailable. On a day without a trade there is no average trade price. The average is also zero on all 69,839 traded rows from 12 May 2023 to 7 March 2024.

### Opening prices and references

From June 1998 to December 2001 and from 6 May 2005 to 1 November 2013, opening prices often repeat the previous close or the exchange reference. Avoid using them to measure overnight gaps. From 6 May 2005 through 1 November 2013 the revision infers 605,641 references from positive openings on traded days and 446,198 from unchanged closes on untraded days. The rule excludes suspect sessions and placeholder transitions. There is no reference before 6 May 2005. The reference is also absent from 4 through 8 November 2013.

`reference_basis` distinguishes the two estimates from reported prices. Reporting an estimate as observed can mask a missed payout. A separate price-limit calculation sometimes uses the prior close when a reference is unavailable. Consult the basis on that row.

The [price-limit guide](https://zulfkicar.github.io/pakmarkets/price-limits/) gives the 17 regimes applied to `diagnostic.psx_price_limit_observation_v1`. For each direction, take the larger of the percentage move and the rupee minimum. Round the move down to a whole paisa before adding or subtracting it. Read `reference_basis` on the diagnostic row. The formula can produce a negative lower bound for low-priced shares.

Use [the schedule](https://zulfkicar.github.io/pakmarkets/price-limits/psx-price-limit-schedule-v1.csv) to reproduce the estimates. The first 2002 period is uncertain. In regimes 2 and 4 the V1 downside rates differ from historical sources. Regime 6 represents the 2008 floor with zero daily downside. The guide links the underlying accounts and notices. A calculated exceedance alone cannot establish a breach.

### Placeholder prices and interruptions

Of 41,833 identified placeholder quotations, 6,562 were replaced with a same-day PSX close. Another 35,271 retain their original value and a warning in `price_basis`. No factor or return should be inferred from a placeholder jump.

AATM, FRSM, ISL and STML switch between price levels in parts of the archive. Other suspicious observations remain, especially around the 2008 price floor and sessions with repeated prices. For PIM the quotations through 15 August 2012 appear to belong to an earlier user of the code. No return crosses the gap before 12 January 2016. Later factors can still rescale older prices.

On 25 rows a changed close lies outside the day's range while the PSX close falls inside it. For DOL on 23 February 2009 the archive gives PKR 798.00 against PKR 7.98 at PSX. A separate check flags 1,015 closes across 24 August 2007, 16 April, 9 May and 18 December 2008, and 30 April 2009. These disagree with a PSX close or, when that is unavailable, the following opening price. One row meets both tests. The indicator series break around these prices. The quotation table retains the source values.

### Orient Rental quotation correction

The archive shows a close of PKR 129.80 on 14 May 2024 for ORM. PSX gives PKR 6.90. The [six corrections](https://zulfkicar.github.io/pakmarkets/#table/corrections.psx_source_corrections) are applied in a separate set of indicators. Across 2,194 rows and 43 outputs, 1,255 cells on 103 dates differ by exact comparison. These differences extend through 15 October 2024. The separate calculation preserves the original daily series.

## 04 Returns and price adjustments

### Read a return

`gross_return` measures a holding from its last accepted trade to the next one. Cash payouts are included before tax and transaction costs. On a day without a trade the price may be present while the return is blank. A sale after a suspension can span several actions. Apply them in order. A later split changes the share count and leaves earlier cash unchanged.

A blank return can also signal an unresolved event or a missing reference. For a rights issue the investor must decide whether to subscribe or sell the right. The series leaves the corresponding wealth return blank. Never replace these blanks with zero in a daily performance calculation.

| Series or flag | What it answers |
|---|---|
| `return_status` | How was this return measured, or why was it withheld? |
| `gross_return_segment` | Can these returns be linked across the interval? The return index restarts across breaks. |
| `gross_return_eligible` | Does the return use reported references throughout? |
| `conservative_action_return` | Does an eligible interval also avoid open notice dates? |
| `benchmark_gross_return_eligible` | Do both endpoints meet the price and trading checks? This does not establish that the same company held the code or that every input was public. |

There are 1,601,519 populated gross returns. Of these, 518,080 use an inferred reference, including 105 intervals ending after 1 November 2013. These estimates never qualify as `gross_return_eligible`. The reported-reference subset contains 1,083,439 returns. The more conservative series retains 1,082,865.

Among the 1,083,171 benchmark-eligible returns, 47,597 lack a confirmed identity in the original V1 lookup, 109,378 have shared ISIN history and 259 have an open notice on the row. These groups overlap. A company-level study needs a separate dated identity check.

There are 609 unresolved notice dates, of which 529 have a matching quotation. Some describe a payout already identified on a different day. For example, the DCR distribution took effect on 9 August 2019. Earlier sheets also show 15 August, when the market was closed. The ordinary return on 16 August is preserved, while the conservative return is blank.

### Faulty quotations on days without trades

In the 308 added codes, a reference change that corrects a faulty no-trade quotation starts a new segment. In the first 146 codes, a reviewed correction of this kind can leave the return between trades intact.

On 11 December 2014, both BATA and NESTLE repeated prices from 9 December without a trade. The BATA return on 12 December is blank because it crosses a break. For NESTLE, trades on 10 and 12 December both closed at PKR 8,500. Its return on 12 December is zero. Check the segment and previous trade before comparing the two groups.

### Price factors

For each code the factors apply to quotes before the effective date. A capital factor adjusts for changes in shares and paid subscriptions. A distribution factor also deducts payouts. The share-unit factor is the reciprocal of the volume multiplier, which excludes rights subscriptions. Use a price series consistent with the question. A distribution-adjusted price change can differ from the holding return.

The event calculation starts from the last quoted close, even when the last actual trade was earlier. On 38 events these two closes differ. The starting date in the [examples](https://zulfkicar.github.io/pakmarkets/#table/prices.action_examples) normally refers to the preceding trade. A reference change without accepted terms starts a separate segment. Factors still rescale earlier quotes across segments, so compare levels only after checking the intervening events and the identity.

Of 4,569 events, 180 use the yearly payout column. In 167 cases the amount was selected to fit the reference or quotation. This limits the independence of the comparison. For 70 rights issues the subscription price was assumed to equal par. Inspect `evidence_grade` before using either group. In-kind distributions can use a value equivalent per share. This is an estimate of the asset received.

The calculations agree with the same-day reference within PKR 0.02 for 4,565 events. For UPFL on 2 April 2021, SCL on 11 October 2017 and SARC on 21 October 2016 the quoted close fell by the payout while the reference stayed unchanged. For JKSM on 29 September 2026, the reference changed one session later.

**Two examples of timing.** UPFL's PKR 210.89 dividend belongs in the return on the first subsequent trade, 6 April 2021. Adding it to PKR 13,750 and dividing by PKR 13,521 gives 3.25% after subtracting one. For EWIC the archive repeats the 25 September 2024 prices and volume on 26 September. PSX shows PKR 37.71 after a 10% bonus. The source row is preserved. The next accepted trade on 27 September is measured from 25 September, giving about +0.00241%. The repeated volume still enters source-based activity measures.

### Lucky Cement · April 2025

Lucky Cement split each share into five. The archive carries PKR 1,751.45 with zero volume on 21–25 April. On 28 April the new close was PKR 358.88. Comparing quoted prices gives −79.51%. Comparing the same holding, five new shares for one old share, gives +2.45%.

### Entitlements without a factor

The [reset table](https://zulfkicar.github.io/pakmarkets/#table/core.psx_reset_reconciliation) compares earlier closes with new reference prices. Of 4,781 changes through 24 July 2026, 151 falls lack reviewed terms, including 53 in codes with adjusted prices. Another 64 changes above 0.5% occur after the table ends. A reset can reflect a pricing error, while a payout can leave the reference unchanged. Count the 23 known gaps in payout or rights adjustments below separately.

Before 11 November 2013 there are no dividend, bonus or rights factors. Since that date there are 60 reference falls of at least 1% without a corresponding factor in the covered histories. These include repeated resets, doubtful prices, conversions and buyback references. Even an eligible price can include such a discontinuity.

The 19 known payouts or rights below changed the reference but lack a reliable factor. There are 20 dates because two refer to the same MZNPETF payout. The AMBL rights issue raised the reference from PKR 5.50 to PKR 6.04. No shares traded at that reference before it returned to PKR 5.50 on 7 July 2017. Use the dates to locate gaps.

| Codes | Dates to check |
|---|---|
| ADMM, AHL, CSIL, JVDCPS, LSEFSL | 22 Oct 2018, 6 Sep 2018, 16 Jan 2026, 14 Feb 2018, 6 Nov 2025 respectively |
| PHDL, PIL, POML, UDPL, WYETH | 12 Jul 2024, 2 Nov 2015, 26 Oct 2021, 17 Oct 2025, 18 Mar 2022 respectively |
| FML | 11 Nov 2013, 11 Mar and 22 Oct 2014, 28 May and 13 Nov 2015 |
| MZNPETF | 24 and 29 Jun 2026 |
| AKZO, UBLPETF, AMBL | 16 Apr 2020, 25 Jun 2020 and 5 Jul 2017 respectively |

Four further cases left the reference unchanged. MUGHAL rights on 10 March 2025 and JSCL preference rights on 20 May 2021 are omitted from ordinary returns. Their conservative returns are blank. BNL in November 2018 and PHDL in March 2026 had no nearby trades to establish the payout effect. The three conversions on 6 January 2025 for ENGROH and 3 July 2018 for HIFA and HGFA lack printed terms. AKZO on 4 March 2020 and SCL on 14 April 2026 used buyback prices.

### Share indicators

A closed weekday does not interrupt a rolling measure. A trading session missing for the code does. The four missing market sessions are 13 September 2004 and 4 August, 22 September and 23 September 2008. Repeated official files and closed dates carry separate calendar labels.

On a day without trades, the true range, average true range, stochastic oscillator and directional movement calculations can use a flat range. Parkinson and Garman–Klass volatility require observed trading ranges throughout their windows. The Amihud measure requires at least ten usable traded days in a 20-session window. The stricter series starts on 11 November 2013. The share indicators are based on quoted prices, with breaks at reference changes and identified errors. For investor returns including distributions, use the adjusted history instead.

## 05 Validation and limitations

### Futures and commodities

The 347,306 futures observations run from 10 August 2005 to 30 September 2026. Before 26 September 2005 the weekly reports gave shares, converted at 500 shares per contract. The revision restores 1,784 truncated contract labels. It follows changes through layout switches and ignores empty template tabs. There are 333,385 changes in open interest. A longer reporting gap can still leave the change blank. A report date in annual or monthly coverage can correspond to an empty workbook.

At PMEX, 61,204 groups with the same code and posting date have conflicting closes. Several contracts can share a code. Through 24 October 2020, selected untraded rows in such groups use their own opening price for the one-period log return. This accounts for 266,580 values and does not establish a continuous contract series. Longer windows can remain blank. Later reports appear to cover a different portion of the session. Volume and ranges may not be comparable across the change. There are 47 missing volumes and 24,199 zero-volume records whose trading status is unknown.

The [futures code history](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_displayed_symbol_reuse) preserves labels as printed. Its counts differ for 96 codes when compared with the restored labels in the observation table. Use the latter for contract-level totals.

### Index and rate records

Index reports establish membership on their own dates. When only some free floats are missing, rankings use the reported values. A right may share the parent's printed ISIN. In the 17 ESBL and ESBLR pairs both members remain and the record links identify the correct instrument. Total weights fall outside 95–105% on 60 dates. All weights are zero on 25, 26, 28 and 29 October 2021. KHistocks has five zero KSE-100 closes in September 2000. Four 2015 dates repeat the following year's levels. After excluding repeated keys, 29 of 18,362 matched index levels differ by over 1% between KHistocks and SCS Trade.

The Karachi Interbank Offered Rate (KIBOR) has 45,126 quotes from 5,372 listed reports on 5,364 dates. Eight duplicate listings account for 66 repeated quotes. The 12-month and one-year labels refer to the same term. The source shows bids of 1,029 and 1,045 on 22 December 2006. Six other bids exceed the offer. Keep these warnings in mind when using the spreads.

In government auctions, a zero accepted amount can mean no bids arrived or all bids were rejected. Check `bid_outcome`. Yields stay blank without an award. The comparison of 51 apparently conflicting auctions leaves 9 unresolved. Rounding, wording and settlement dates account for the rest. Changes in cutoff rates use the preceding auction of that term or security with a cutoff. Economic series can include later revisions. Check definition, period, elapsed days and publication date before combining observations.

In the auction tables, 144 coupon schedule rows have no auction ID. Keep them separate from individual auction results. The bulletin series `PK_USD_PKR_FX_AVERAGE_MONTHLY` is a monthly foreign exchange average. Do not join it directly to the daily bank rate series.

Two Treasury bill summaries give the settlement date in place of the auction date. For auctions 495 and 608, use the dates in the auction event table, 30 August 2017 and 29 December 2021 respectively.

### Checks on reported index prices

KHistocks has four rows dated Saturday, 30 October 2010. The calendar treats that day as closed. The August 2022 index coverage table begins on 1 August with an empty report. The first constituent records are dated 2 August.

KHistocks has five rows where the reported high is below the low, including three for KMI30 in 2010. Its close lies outside the reported range on 93 rows, compared with 36 for SCS Trade. Keep the reported values for source comparisons. Exclude invalid ranges before calculating range-based measures.

In the SCS Trade table, the published percentage differs from `100 × change_points / (close − change_points)` by over 0.01 percentage point on 254 rows. Of those, 244 show zero percent. For KMI30 on 17 February 2023, the source percentage is 357.79 while the point change implies about 0.08%. Check both fields before using the reported percentage.

### Reproducing the checks

First follow the [download instructions](https://github.com/zulfkicar/pakmarkets#download-the-data). Run these commands from the matching project folder.

```sh
python verify_methods.py dataset
python verify_series.py dataset
```

The first script checks all table digests, shapes, field lists, classifications, joins, counts and selected calculations. It does not establish the correctness of each source figure. The second verifies the event factors and compares 29 adjusted-history fields and 30 share indicators across the covered histories. The command accepts repeated `--symbol` options for a smaller run.

The [calculation inputs](https://github.com/zulfkicar/pakmarkets/blob/main/src/pakmarkets/calculation_inputs.json) give each event's prior quotation, share multiplier, cash or equivalent, rights quantity and subscription price. They also give dated breaks, accepted reference changes and unresolved notice dates. The input file contains retrospective judgements. Reproducing an output with those inputs does not independently validate a payout or reconstruct what a trader knew.

Existing Python callers should use the public quotation columns and pass one symbol at a time. The earlier boundary arguments have been replaced by reviewed breaks, accepted changes and notice dates. Use [the complete comparison](https://github.com/zulfkicar/pakmarkets/blob/main/verify_series.py) as an example. Match the code, manifest, field guide and dataset from one revision.

[Download files](https://zulfkicar.github.io/pakmarkets/#files) · [Browse the catalogue](https://zulfkicar.github.io/pakmarkets/)
