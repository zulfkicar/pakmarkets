# PakMarkets V1

PakMarkets contains historical prices, company announcements, interest rates and economic series for Pakistan. Daily share quotations cover **723 stock codes from 30 June 1998 to 30 September 2026**. The earliest economic series begins in June 1969. Each table has its own reporting period.

[Catalogue](https://zulfkicar.github.io/pakmarkets/) · [Downloads](https://github.com/zulfkicar/pakmarkets/releases/tag/V1) · [Field guide](https://github.com/zulfkicar/pakmarkets/releases/download/V1/field-guide.zip) · [Methods](METHODS.md)

The release contains 75 tables and 34,892,538 rows. The field guide lists all 809 columns, although 44 definitions only repeat the column name.

| Collection | Tables | Selected datasets |
|---|---:|---|
| Market data | 16 | [Share prices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_daily_quotations), [index constituents](https://zulfkicar.github.io/pakmarkets/#table/core.psx_index_constituent_observation), [futures](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_observation), [commodities](https://zulfkicar.github.io/pakmarkets/#table/core.pmex_source_post_date_eod), [KIBOR](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_fixing), [government auctions](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_government_auction_observation), [economic indicators](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_macro_observation_snapshot) |
| Calculated indicators | 18 | [Adjusted prices](https://zulfkicar.github.io/pakmarkets/#table/prices.adjusted_history), [share returns and volatility](https://zulfkicar.github.io/pakmarkets/#table/strict.psx_raw_feature_v1), [KIBOR spreads](https://zulfkicar.github.io/pakmarkets/#table/strict.sbp_kibor_curve_feature_v1) |
| Reference data | 41 | [Trading calendar](https://zulfkicar.github.io/pakmarkets/#table/core.psx_session_calendar), [security identifiers](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_to_durable_mapping), [adjustment sources](https://zulfkicar.github.io/pakmarkets/#table/prices.event_evidence) |

## Known limits of V1

Read these before using the data in research. The [methods guide](METHODS.md) gives the details.

- **Adjusted prices are not continuous.** On 912 dates across 134 of the 146 codes, the exchange's reference price fell by 1% or more and no adjustment was applied. These rows are still marked `retrospective_price_eligible`. For returns, use `gross_return` within one `gross_return_segment`. Do not calculate them from adjusted prices.
- **Days without a trade repeat the last price.** These rows have a volume of 0 and make up 43% of the daily share prices. A high or low recorded as 0 is filled with that row's close. Leave these days out of range measures. Any other price of 0 means that none is available. This includes the average price on 45% of rows.
- **`open` is not always an opening price.** It repeats the previous close from June 1998 to December 2001 and from 6 May 2005 to 1 November 2013.
- **Most companies that left the exchange before 2017 are absent.** Older backtests will tend to look better than they should.
- **Company notice dates need care.** `announcement_date` is the date of the PSX sheet and changes each time a notice is reprinted. Ex-dates printed before August 2016 are usually a week early. The notices come from only 55% of trading sessions.
- **Default share indicators contain false returns.** The causes include placeholder prices on five dates between 2002 and 2008 and four codes that switch between two price levels.
- **Daily changes in futures open interest stop on 12 May 2023.** The contract counts continue to September 2026.
- **Commodity highs, lows and volumes are not comparable across December 2020.** After that date they appear to cover only the last hours of each session.

## Download the data

For a single table, select **Download** on its catalogue page. Files are available in CSV, Parquet or JSON Lines, depending on the table. Larger CSV files use gzip compression.

For all 75 tables, [download the project ZIP](https://github.com/zulfkicar/pakmarkets/archive/refs/tags/V1.zip) and extract it. Run the following command from the project folder with Python 3.11 or later. Allow 3 GB of free space for the 938 MB download and extracted files.

```sh
python download.py --output dataset
```

The script verifies checksums and unpacks the tables and field guide. Rerunning it skips verified tables. To download only the KIBOR rates, use the table ID.

```sh
python download.py --output dataset --table core.sbp_kibor_fixing
```

The [96 supporting PDFs](https://zulfkicar.github.io/pakmarkets/#table/prices.event_evidence) are separate downloads. The field guide includes `documents.csv` with publisher addresses, GitHub links and checksums. For offline browsing, open `docs/index.html` from the project ZIP.

## Joining tables

| Records | Join columns | Notes |
|---|---|---|
| Equities | `symbol`, `trading_date` | Codes can change or be reused. Share prices use the current code, while index and futures tables use the code printed at the time. Shell prices, for example, are under `WAFI`. Only 615 of the 4,373 codes in the security lookup have confirmed matches. |
| KIBOR | `observation_date`, `report_number` | Eight dates list the same report twice. Keep report number 1 to avoid counting it twice. For a rate, also match `tenor_quantity` and `tenor_unit`. |
| Commodity prices | `quote_id` | A contract can have several quotes on one posting date. |
| Economic observations | `series_row_id` | Check `definition_id` for changes in units or frequency. |
| Futures and index members | `record_id` | Each market has separate numbering. Duplicate reports link both `record_id` and `other_record_id`. |
| Government auctions | `event_id`, `observation_id` | The first identifies the auction and the second identifies one result. |
| Corporate actions | `action_id`, `group_id`, `event_id` | Use the first for individual notices, the second for similar reports and the third for a reviewed adjustment. |

## Coverage and verification

The 146 adjusted histories use 1,265 reviewed actions. Each action applies to earlier quotes for the same provider code. Of 1,230 additional dates checked, 887 supplied new factors and 343 were withheld, including one superseded schedule. The eligibility fields show which prices were assessed. They do not show that every action was found. The optional conservative_action_return excludes intervals crossing unresolved notice dates.

V1 was updated on 26 December 2026. In the [daily share prices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_daily_quotations) and [adjusted prices](https://zulfkicar.github.io/pakmarkets/#table/prices.adjusted_history), the high or low was 0 on 1,520,720 and 203,601 rows without a trade. Those zeros now hold the close. In the adjusted table, the adjusted highs and lows were blank on the same rows and now hold the adjusted close. No other data value changed.

For an earlier V1 download, keep the old checksums and download into a fresh directory. Use matching code, tables and field guide. Identify the snapshot by the SHA-256 of SHA256SUMS.txt when citing results.

The [Reliance Insurance notices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation) with action IDs 114733–114737 use **6 May 2025** as the ex-date for the 51% bonus issue. The original wording retains the misprinted year 3035. The [methods guide](METHODS.md#reliance-insurance-bonus-issue) lists the supporting PSX reports.

A quotation can repeat the last close during a trading suspension. The [methods guide](METHODS.md) illustrates this with Lucky Cement’s five-for-one split. It also documents corrections, missing values and conflicting reports. Historical figures may include later revisions. For backtests, establish when each figure became public before using it.

After downloading all tables, run the following checks from the project folder.

```sh
python -m pip install pyarrow pandas numpy pytest
python verify_methods.py dataset
python -m pytest -q tests
```

The verification script checks counts, links and selected examples in the published tables. It does not check KIBOR rate values or recalculate the indicators. The [calculation modules](src/pakmarkets) document the underlying logic. Rebuilding every indicator from scratch requires additional source records.

## Citation and licences

Muhammad Zulfiqar Ali. *PakMarkets V1*. Cite the table and original provider, and describe any changes you make.

[Sources and attribution](RIGHTS.md) · [Data licence](LICENSE-DATA.md) · [Software licence](LICENSE) · [Font licence](docs/FONT-LICENSE.md)
