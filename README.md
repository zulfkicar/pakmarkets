# PakMarkets V1

The 146 adjusted histories use 1,265 reviewed actions. Each action applies to earlier quotes for the same provider code. Of 1,230 additional dates checked, 887 supplied new factors and 343 were withheld, including one superseded schedule. Use the eligibility fields when selecting prices and returns. The optional conservative_action_return excludes intervals crossing unresolved notice dates.

For an earlier V1 download, keep the old checksums and download into a fresh directory. Use matching code, tables and field guide. Identify the snapshot by the SHA-256 of SHA256SUMS.txt when citing results.

[Catalogue](https://zulfkicar.github.io/pakmarkets/) · [Downloads](https://github.com/zulfkicar/pakmarkets/releases/tag/V1) · [Field guide](https://github.com/zulfkicar/pakmarkets/releases/download/V1/field-guide.zip) · [Methods](METHODS.md)

PakMarkets contains historical prices, company announcements, interest rates and economic series for Pakistan. Daily share quotations cover **723 stock codes from 30 June 1998 to 30 September 2026**. The earliest economic series begins in June 1969. Each table has its own reporting period.

The release contains 75 tables and 34,892,538 rows. The field guide defines all 809 columns.

| Collection | Tables | Selected datasets |
|---|---:|---|
| Market data | 16 | [Share prices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_daily_quotations), [index constituents](https://zulfkicar.github.io/pakmarkets/#table/core.psx_index_constituent_observation), [futures](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_observation), [commodities](https://zulfkicar.github.io/pakmarkets/#table/core.pmex_source_post_date_eod), [KIBOR](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_fixing), [government auctions](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_government_auction_observation), [economic indicators](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_macro_observation_snapshot) |
| Calculated indicators | 18 | [Adjusted prices](https://zulfkicar.github.io/pakmarkets/#table/prices.adjusted_history), [share returns and volatility](https://zulfkicar.github.io/pakmarkets/#table/strict.psx_raw_feature_v1), [KIBOR spreads](https://zulfkicar.github.io/pakmarkets/#table/strict.sbp_kibor_curve_feature_v1) |
| Reference data | 41 | [Trading calendar](https://zulfkicar.github.io/pakmarkets/#table/core.psx_session_calendar), [security identifiers](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_to_durable_mapping), [adjustment sources](https://zulfkicar.github.io/pakmarkets/#table/prices.event_evidence) |

## Download the data

For a single table, select **Download** on its catalogue page. Files are available in CSV, Parquet or JSON Lines, depending on the table. Larger CSV files use gzip compression.

For all 75 tables, [download the project ZIP](https://github.com/zulfkicar/pakmarkets/archive/refs/tags/V1.zip) and extract it. Run the following command from the project folder with Python 3.11 or later. Allow 3 GB of free space for the 935 MB download and extracted files.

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
| Equities | `symbol`, `trading_date` | Codes can change or be reused. Only 615 of the 4,373 codes in the security lookup have confirmed matches. |
| KIBOR | `observation_date`, `report_number` | Eight dates have two reports. For a rate, also match `tenor_quantity` and `tenor_unit`. |
| Commodity prices | `quote_id` | A contract can have several quotes on one posting date. |
| Economic observations | `series_row_id` | Check `definition_id` for changes in units or frequency. |
| Futures and index members | `record_id` | Each market has separate numbering. Duplicate reports link both `record_id` and `other_record_id`. |
| Government auctions | `event_id`, `observation_id` | The first identifies the auction and the second identifies one result. |
| Corporate actions | `action_id`, `group_id`, `event_id` | Use the first for individual notices, the second for similar reports and the third for a reviewed adjustment. |

## Coverage and verification

The [Reliance Insurance notices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation) with action IDs 114733–114737 use **6 May 2025** as the ex-date for the 51% bonus issue. The original wording retains the misprinted year 3035. The [methods guide](METHODS.md#reliance-insurance-bonus-issue) lists the supporting PSX reports.

A quotation can repeat the last close during a trading suspension. The [methods guide](METHODS.md) illustrates this with Lucky Cement’s five-for-one split. It also documents corrections, missing values and conflicting reports. Historical figures may include later revisions. For backtests, establish when each figure became public before using it.

After downloading all tables, run the following checks from the project folder.

```sh
python -m pip install pyarrow pandas numpy
python verify_methods.py dataset
python -m unittest discover -s tests -t tests
```

The verification script reads the published tables. The [calculation modules](src/pakmarkets) document the underlying logic. Rebuilding every indicator from scratch requires additional source records.

## Citation and licences

Muhammad Zulfiqar Ali. *PakMarkets V1*. Cite the table and original provider, and describe any changes you make.

[Sources and attribution](RIGHTS.md) · [Data licence](LICENSE-DATA.md) · [Software licence](LICENSE) · [Font licence](docs/FONT-LICENSE.md)
