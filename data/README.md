# PakMarkets V1 data directory

[Open the explorer](https://zulfkicar.github.io/pakmarkets/) · [Ask a question](https://zulfkicar.github.io/pakmarkets/ask/) · [Column definitions](fields.csv) · [Keys](keys.json) · [Sources](../RIGHTS.md)

The full collection contains all 24 tables. The PSX download includes daily quotations, the trading calendar, the price-limit schedule and seven company tables. Coverage describes the date field shown in the table directory. Dates for meetings can extend beyond the last quotation.

## Daily market

| Download | Rows | Fields | Coverage | Key |
|---|---:|---:|---|---|
| [PSX daily market data](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx.parquet)<br>`psx` | 3,614,857 | [111](https://zulfkicar.github.io/pakmarkets/ask/#table/psx) | 1998-06-30 – 2026-09-30 | `symbol, trading_date` |

## Calendar

| Download | Rows | Fields | Coverage | Key |
|---|---:|---:|---|---|
| [Trading calendar](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_sessions.parquet)<br>`psx_sessions` | 6,984 | [1](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_sessions) | 1998-06-30 – 2026-09-30 | `trading_date` |
| [PSX price-limit schedule](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_price_limit_schedule.parquet)<br>`psx_price_limit_schedule` | 17 | [12](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_price_limit_schedule) | 2002-01-02 – 2026-09-30 | `regime_id` |

The schedule shows the full period of coverage here. In [tables.csv](tables.csv), `first` and `last` describe the period start dates. The period that starts on 22 July 2024 runs through 30 September 2026. See the [date join](../METHODS.md#price-limits).

## Companies

| Download | Rows | Fields | Coverage | Key |
|---|---:|---:|---|---|
| [Company announcements and earnings](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_announcements.parquet)<br>`psx_announcements` | 1,252 | [18](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_announcements) | 2026-04-10 – 2026-09-30 | `company_name, announced_at` |
| [Issuers and securities](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_issuer_securities.parquet)<br>`psx_issuer_securities` | 501 | [2](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_issuer_securities) | Issuer map | `company_name, symbol` |
| [Book closures](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_book_closures.parquet)<br>`psx_book_closures` | 330 | [6](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_book_closures) | 2026-07-27 – 2026-09-30 | `company_name, book_closure_start, book_closure_end` |
| [Company meetings](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_meetings.parquet)<br>`psx_meetings` | 259 | [7](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_meetings) | 2026-08-04 – 2026-10-29 | `company_name, meeting_date, meeting_time, location` |
| [Shareholder entitlements](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_entitlements.parquet)<br>`psx_entitlements` | 162 | [10](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_entitlements) | 2026-07-27 – 2026-09-30 | `company_name, book_closure_start, book_closure_end, ex_price_date, entitlement, amount, unit` |
| [Listings](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_listings.parquet)<br>`psx_listings` | 83 | [4](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_listings) | 2018-02-13 – 2026-07-13 | `symbol, listing_date` |
| [Payout announcements](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_payouts.parquet)<br>`psx_payouts` | 587 | [7](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_payouts) | 2024-11-04 – 2026-08-13 | `symbol, announcement_time, company_name` |

## Supplementary data

| Download | Rows | Fields | Coverage | Key |
|---|---:|---:|---|---|
| [Other quotations](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_other_quotes.parquet)<br>`psx_other_quotes` | 5,534 | [10](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_other_quotes) | 1998-06-30 – 2016-09-09 | `symbol, trading_date` |

## Other markets

| Download | Rows | Fields | Coverage | Key |
|---|---:|---:|---|---|
| [Index levels](https://github.com/zulfkicar/pakmarkets/releases/download/V1/index_levels.parquet)<br>`index_levels` | 60,325 | [13](https://zulfkicar.github.io/pakmarkets/ask/#table/index_levels) | 1998-06-30 – 2026-09-30 | `provider, index_code, observation_date` |
| [Index constituents](https://github.com/zulfkicar/pakmarkets/releases/download/V1/index_members.parquet)<br>`index_members` | 2,346,885 | [13](https://zulfkicar.github.io/pakmarkets/ask/#table/index_members) | 2017-10-18 – 2026-09-30 | `record_id` |
| [Index composition](https://github.com/zulfkicar/pakmarkets/releases/download/V1/index_summary.parquet)<br>`index_summary` | 26,674 | [9](https://zulfkicar.github.io/pakmarkets/ask/#table/index_summary) | 2017-10-18 – 2026-09-30 | `index_name, snapshot_date` |
| [Karachi interbank offered rates](https://github.com/zulfkicar/pakmarkets/releases/download/V1/kibor.parquet)<br>`kibor` | 45,052 | [7](https://zulfkicar.github.io/pakmarkets/ask/#table/kibor) | 2005-07-02 – 2026-09-30 | `observation_date, tenor_unit, tenor_quantity` |
| [PMEX contracts](https://github.com/zulfkicar/pakmarkets/releases/download/V1/pmex.parquet)<br>`pmex` | 646,412 | [20](https://zulfkicar.github.io/pakmarkets/ask/#table/pmex) | 2007-12-24 – 2026-09-30 | `quote_id` |
| [PSX futures](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_futures.parquet)<br>`psx_futures` | 347,306 | [16](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_futures) | 2005-08-10 – 2026-09-30 | `record_id` |
| [KSE-30 index futures prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_index_futures.parquet)<br>`psx_index_futures` | 37 | [10](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_index_futures) | 2013-11-04 – 2014-03-28 | `contract_code, trading_date` |
| [PSX debt quotations](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_debt.parquet)<br>`psx_debt` | 17,077 | [13](https://zulfkicar.github.io/pakmarkets/ask/#table/psx_debt) | 2002-08-16 – 2026-09-30 | `symbol, trading_date` |
| [Treasury bill auctions](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_bill_auctions.parquet)<br>`sbp_bill_auctions` | 734 | [9](https://zulfkicar.github.io/pakmarkets/ask/#table/sbp_bill_auctions) | 1998-06-24 – 2026-09-30 | `observation_id` |
| [Treasury bill terms](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_bill_tenors.parquet)<br>`sbp_bill_tenors` | 1,005 | [22](https://zulfkicar.github.io/pakmarkets/ask/#table/sbp_bill_tenors) | 2014-07-09 – 2026-09-30 | `observation_id` |
| [Pakistan investment bonds](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_bonds.parquet)<br>`sbp_bonds` | 127 | [28](https://zulfkicar.github.io/pakmarkets/ask/#table/sbp_bonds) | 2024-07-09 – 2026-09-18 | `observation_id` |
| [Economic indicators](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_macro.parquet)<br>`sbp_macro` | 9,897 | [14](https://zulfkicar.github.io/pakmarkets/ask/#table/sbp_macro) | 1969-06-01 – 2026-09-30 | `series_row_id` |
| [Monthly statistical bulletins](https://github.com/zulfkicar/pakmarkets/releases/download/V1/sbp_macro_releases.parquet)<br>`sbp_macro_releases` | 3,564 | [8](https://zulfkicar.github.io/pakmarkets/ask/#table/sbp_macro_releases) | 2015-07-01 – 2026-05-01 | `series_id, period_start, issue_date` |

## Working with DuckDB

Run [queries.sql](queries.sql) from an extracted full collection to create 24 temporary views and try the sample queries.

For persistent views, install DuckDB for Python, then run the command below from the repository. The database keeps absolute paths to the verified Parquet files. Keep them in place.

```sh
python data/make_tables.py path/to/PakMarkets-V1 markets.duckdb
```

The [file manifest](files.json) gives names, sizes, checksums, keys, sources and column types. The [table directory](tables.csv) adds each date field and date range. The [field dictionary](fields.csv) gives coverage counts across all rows and within a comparison group.
