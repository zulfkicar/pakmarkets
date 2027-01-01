# PakMarkets V1 data tables

[Download all 28 Parquet files](https://github.com/zulfkicar/pakmarkets/releases/download/V1/pakmarkets-V1-data.zip) · [Browse examples](https://zulfkicar.github.io/pakmarkets/#data) · [Column definitions](fields.csv) · [Full archive](https://zulfkicar.github.io/pakmarkets/#home)

Start with **[daily prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_daily.parquet)** for the broadest coverage, **[traded shares](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_trades.parquet)** for complete price bars or **[returns between trades](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_returns.parquet)** for holding returns. The 30 December 2026 revision covers observations through 30 September 2026. The 28 tables are views of the same V1 records. Their rows overlap.

Each file contains dates, identifiers, measurements and the labels needed to interpret them, such as units and maturities. There are no Boolean columns, numeric switches or review statuses. A missing value stays blank. Zero trading volume and a zero return both have economic meanings. The [full 75 tables](https://github.com/zulfkicar/pakmarkets/blob/V1/README.md) retain source fields, flags and evidence. [Earlier research samples](https://github.com/zulfkicar/pakmarkets/blob/V1/HISTORICAL.md) are a separate download.

## Read one file

Download the file above or run the following from the [V1 project](https://github.com/zulfkicar/pakmarkets/archive/refs/tags/V1.zip) with Python 3.11 or newer. Repeat `--table` for multiple files. Omit it to download all 28. The installer verifies file sizes and SHA-256 checksums.

```sh
python download.py --data-only --table psx_daily --output market-data
```

Read a stock with pandas and PyArrow. Keep the symbol as text, including numeric-looking codes like `786`.

```python
import pandas as pd

prices = pd.read_parquet("market-data/psx_daily.parquet", filters=[("symbol", "=", "HBL")])
print(prices.sort_values("trading_date").tail())
```

## Choosing a series

- **Prices.** Daily prices use the reviewed corrections. Known placeholder prices, zero price sentinels and inverted ranges are blank. The volume column keeps zeroes. A no-trade quotation can carry a close and a flat range. Many early openings repeat the previous close. For a positive-volume sample with both opening and closing prices inside the range, use `psx_trades`. This narrower sample excludes 348,251 positive-volume rows and can change a backtest.
- **Reference prices and limits.** The reference table contains only reported positive values. The 88 inactive references reconstructed in the journal stay out. The limits are estimates. The [17-regime schedule](https://zulfkicar.github.io/pakmarkets/price-limits/) explains the calculation, including early rules that require inferred inputs.
- **Adjusted history.** Use `adjustment_segment` within a code to avoid joining across unresolved boundaries. Code reuse and survivorship affect historical coverage. Full-history price factors can depend on later events. The adjusted and return tables follow the reviewed V1 calculation on original quotation inputs. Avoid deriving returns by dividing adjacent adjusted closes or combining a corrected price with an original factor.
- **Returns.** Of 1,083,462 trade intervals that passed the reported-reference screen, 224 cross unresolved notices. The 1,083,238 remaining intervals exclude these events over the entire period after the previous trade through the current trade. The end date is on or after 11 November 2013. In 268 cases the previous trade predates that screen. A gross return of 0.01 means 1% before tax and costs. These records do not certify when every input was knowable.
- **Example.** UBLPETF traded at PKR 11.44 on 23 June 2020 and PKR 11.23 on 25 June. Including the reviewed PKR 0.0655 distribution gives `(11.23 + 0.0655) / 11.44 - 1`, about −1.2631%. See the [evidence](https://github.com/zulfkicar/pakmarkets/blob/V1/evidence/README.md).
- **Reports.** Join by the keys below. Do not assume a unique contract per date or that every posting date was a trading session. For bond results choose one reporting level. Summing security reports and term summaries counts the same auction twice. Government yields use fractions and `pkr_m` denotes PKR millions. KIBOR stays on the printed scale.

## Files

### Stocks

| Table and download | Rows | Key | Coverage |
|---|---:|---|---|
| [Daily share prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_daily.parquet) · `psx_daily` | 3,629,228 | `symbol`, `trading_date` | Daily prices and volume for 723 codes, including dates without trades. The 681 reviewed edits apply across this file and the separate reference prices. Missing prices and known placeholders are blank. A flat range may reflect a carried close. Averages require a positive price and volume. |
| [Traded shares with complete prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_trades.parquet) · `psx_trades` | 1,703,557 | `symbol`, `trading_date` | Daily open, high, low, close and positive volume for 696 codes. Both the open and the close must lie inside a positive range. This excludes real trades with incomplete or inconsistent prices, especially in early reports. |
| [Reported reference prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_references.parquet) · `psx_references` | 1,778,040 | `symbol`, `trading_date` | Positive references from the provider and PSX closing summaries, including 1,517 recovered for 4–8 November 2013. Excludes inferences from openings, previous closes and inactive rates. |
| [Adjusted share prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_adjusted.parquet) · `psx_adjusted` | 1,362,831 | `symbol`, `trading_date` | Screened prices for 454 codes from 11 November 2013. Choose share, capital or distribution adjustment and compare levels within one adjustment segment. These prices follow the original V1 return calculation. Use the returns table to measure holding gains. |
| [Returns between trades](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_returns.parquet) · `psx_returns` | 1,083,238 | `symbol`, `trading_date` | Gross holding returns as fractions, including reviewed entitlements. Each interval uses the full V1 conservative return. It passes the reported-reference screen and crosses no unresolved notice. Both dates matter. A gap can span several months. |
| [Share indicators](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_indicators.parquet) · `psx_indicators` | 3,629,228 | `symbol`, `trading_date` | Thirty indicators plus weekday and month. The 78 corrected codes use their full recalculated histories. Calculations use the V1 inputs before display blanks are applied. Short histories, invalid ranges and undefined ratios leave gaps. |
| [Corporate action factors](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_actions.parquet) · `psx_actions` | 4,570 | `event_id` | One row per reviewed event with its effective date, type and price and volume multipliers. Decimal factors are stored as double-precision numbers. Use the full archive for the original decimal strings and supporting documents. |
| [Estimated price limits](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_estimated_limits.parquet) · `psx_estimated_limits` | 1,682,913 | `symbol`, `trading_date` | Modelled bands with a matching reported reference and a positive lower bound. The reference must lie inside the band. Minimum moves in this subset are PKR 1 each way and the tick is PKR 0.01. See the separate guide for all 17 regimes and the earlier estimates. |
| [Trading dates](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_sessions.parquet) · `psx_sessions` | 6,984 | `trading_date` | Session dates from the V1 calendar, including seven dates traded despite a listed holiday and four sessions missing from the quotation archive. A session need not contain a quotation for any particular stock. |
| [Dated listings with stock codes](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_listings.parquet) · `psx_listings` | 83 | `symbol`, `listing_date` | Listings with both a code and an exact day. Many older entries have no symbol. The full register includes all 501 records, including debt issues. |
| [Payout announcements](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_payouts.parquet) · `psx_payouts` | 587 | `symbol`, `announcement_time`, `company_name` | Payout terms as printed, with company, sector and closure dates. Announcement times are instants stored in UTC. Convert to Asia/Karachi to read the local time. Several notices can concern one payment. |

### Indices

| Table and download | Rows | Key | Coverage |
|---|---:|---|---|
| [KHistocks index levels](https://github.com/zulfkicar/pakmarkets/releases/download/V1/index_levels_khistocks.parquet) · `index_levels_khistocks` | 40,819 | `index_code`, `observation_date` | One positive close per index and date after excluding four off-session rows. Identical repeats collapse. Conflicting dates are omitted. High and low are blank if the close falls outside the range. Turnover is in the source units. |
| [SCS Trade index levels](https://github.com/zulfkicar/pakmarkets/releases/download/V1/index_levels_scs.parquet) · `index_levels_scs` | 19,506 | `index_code`, `observation_date` | A second provider for four indices. Identical repeats collapse and conflicting dates are omitted. Positive closes are retained. Ranges that exclude the close are blank. Use the levels to compute changes over your chosen interval. |
| [Index constituents](https://github.com/zulfkicar/pakmarkets/releases/download/V1/index_members.parquet) · `index_members` | 2,346,885 | `record_id` | Reported membership, shares, weights and market values. Link by record ID. One ISIN can appear under multiple codes. Four malformed identifiers, zero prices and weights outside 0–100% are blank. A report date need not be a trading session. |
| [Index concentration](https://github.com/zulfkicar/pakmarkets/releases/download/V1/index_summary.parquet) · `index_summary` | 26,674 | `index_name`, `snapshot_date` | Observed snapshots whose reported weights sum to 95–105%. Includes breadth, concentration, the largest weights and total free float value. Empty and conflicting reports are omitted. |

### Futures

| Table and download | Rows | Key | Coverage |
|---|---:|---|---|
| [Futures open interest](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_futures.parquet) · `psx_futures` | 347,306 | `record_id` | Restored contract codes, open interest and free float by report date. Different rows can share a code and date. Use record ID to join the indicators. The 2,812 codes can recur over time. |
| [Futures indicators](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_futures_indicators.parquet) · `psx_futures_indicators` | 347,306 | `record_id` | Changes, logarithms, volume per contract and contract rank by record ID. Changes use the previous available report. Two reports dated on closed days repeat a previous session. |

### Commodities

| Table and download | Rows | Key | Coverage |
|---|---:|---|---|
| [PMEX quotations](https://github.com/zulfkicar/pakmarkets/releases/download/V1/pmex_daily.parquet) · `pmex_daily` | 646,412 | `quote_id` | Use quote ID because contracts for different delivery months can share a code and posting date. All-zero inactive price blocks are blank. Other reported values, including unusual lows, remain. Reporting conventions change in late 2020. |
| [PMEX indicators](https://github.com/zulfkicar/pakmarkets/releases/download/V1/pmex_indicators.parquet) · `pmex_indicators` | 646,412 | `quote_id` | Returns, volatility, range, volume and settlement measures by quote ID. A repeated code can refer to distinct expiries. On some early inactive rows the one-period return uses the opening price as the prior settlement. |

### Interest rates

| Table and download | Rows | Key | Coverage |
|---|---:|---|---|
| [KIBOR by term](https://github.com/zulfkicar/pakmarkets/releases/download/V1/kibor.parquet) · `kibor` | 45,052 | `observation_date`, `tenor_unit`, `tenor_quantity` | Bid, offer, midpoint and spread in the scale printed by the provider. One copy per term and date. Eight crossed quotations are excluded and 66 repeated rows are omitted. The full archive retains those source values. |
| [KIBOR term spreads](https://github.com/zulfkicar/pakmarkets/releases/download/V1/kibor_spreads.parquet) · `kibor_spreads` | 5,364 | `observation_date` | Differences between midpoints on the same report date. One year counts as 12 months. A spread is blank if a required quote was excluded. The 12-month minus one-month spread is missing on two dates. |

### Government debt

| Table and download | Rows | Key | Coverage |
|---|---:|---|---|
| [Treasury bill auctions](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_bill_auctions.parquet) · `sbp_bill_auctions` | 734 | `observation_id` | Auction proceeds and weighted average yields by term. Uses verified event dates. Each observation is a summary, so its proceeds should never be added to the detailed results. |
| [Treasury bill results by term](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_bill_tenors.parquet) · `sbp_bill_tenors` | 1,005 | `observation_id` | Amounts, prices and yields for each maturity on a dated auction. A combined target repeats across tenors. Use target scope before adding figures. A rejected bid or the absence of bids can leave a yield blank. |
| [Investment bonds by security](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_bond_securities.parquet) · `sbp_bond_securities` | 127 | `observation_id` | Dated results by security, including issue, settlement and maturity dates, coupon, prices and accepted amounts. This report overlaps the bond term summary. The two sources can disagree. |
| [Investment bonds by term](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_bond_tenors.parquet) · `sbp_bond_tenors` | 127 | `observation_id` | Reported term totals for bond events with established auction dates. Keep these separate from security-level figures. Of 127 paired records, 18 differ on weighted yield and one on accepted face value. |

### Economy

| Table and download | Rows | Key | Coverage |
|---|---:|---|---|
| [Economic observations](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_macro.parquet) · `sbp_macro` | 9,897 | `series_row_id` | Reported values by series and period. Keep definition ID when joining across changes in units or frequency. Multiply by ten raised to the scale exponent for base units. Historical values may have been revised. |
| [Economic indicators](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_macro_indicators.parquet) · `sbp_macro_indicators` | 9,897 | `series_row_id` | Changes, growth ratios, trailing standard deviations and standardised values. Join to observations by series row ID. Earlier observations may use different measurement definitions. |
| [Monthly bulletin observations](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_macro_releases.parquet) · `sbp_macro_releases` | 3,564 | `series_id`, `period_start`, `issue_date` | Monthly values and the previous published value for each period, keyed by issue date. The issue date identifies the bulletin. It does not establish when every underlying figure was first available. |

## Verification and reproduction

The [file list](files.json) records the SHA-256, source table IDs, key, row count and types for each file. The ZIP also includes a local checksum list. Use the [release checksum list](https://github.com/zulfkicar/pakmarkets/releases/download/V1/SHA256SUMS.txt) to verify the ZIP itself.

To rebuild the tables, use an empty output directory and the matching source checkout. The builder verifies the source bytes before it runs the [queries](https://github.com/zulfkicar/pakmarkets/blob/V1/data/queries.sql) locally. The queries refer to the [source table IDs](https://github.com/zulfkicar/pakmarkets/blob/V1/data/sources.json). The builder checks the keys and column types. File encodings can differ between systems. For a byte-identical copy use the published downloads.

```sh
python download.py --output dataset
python -m pip install duckdb==2.0.1
python data/make_tables.py dataset rebuilt
```

## Attribution

Cite Muhammad Zulfiqar Ali, *PakMarkets V1*, revision of 30 December 2026, the Parquet file, its checksum and the original provider. State the observation dates and any modifications. Data providers include KHistocks / Business Recorder, PSX, SCS Trade, PMEX and the State Bank of Pakistan. The [data licence](https://github.com/zulfkicar/pakmarkets/blob/V1/LICENSE-DATA.md) covers the author's contributions to the extent of those rights. [Provider rights](https://github.com/zulfkicar/pakmarkets/blob/V1/RIGHTS.md) continue to apply. See [methods and limitations](https://github.com/zulfkicar/pakmarkets/blob/V1/METHODS.md).
