# PakMarkets V1

PakMarkets brings together share prices, company notices, index members, futures, commodities, interest rates and economic statistics for Pakistan. Daily quotations cover **723 stock codes** from 30 June 1998 to 30 September 2026. **454 codes have adjusted prices**, including 308 added in this revision.

[Browse the catalogue](https://zulfkicar.github.io/pakmarkets/) · [Download V1](https://github.com/zulfkicar/pakmarkets/releases/tag/V1) · [Field guide](https://github.com/zulfkicar/pakmarkets/releases/download/V1/field-guide.zip) · [Sources and methods](METHODS.md)

**V1 revision of 29 December 2026.** The release contains 75 tables, 37,038,237 rows and 825 columns. We added 73,916 notices and 3,304 adjustment events, corrected prices on days without trades and recalculated indicators. Futures changes now run through September 2026. The [release notes](https://github.com/zulfkicar/pakmarkets/releases/tag/V1) list the changes.

If you already have V1, keep your old files and checksums. Download the matching code and data into a **new folder**. The V1 name stays the same across revisions.

Of the 73,916 added notices, 61,444 came from 1,342 newly collected PDFs and 12,472 from sheets already held. Three of the older PDFs had no rows in the first release. In total, 1,345 sheet dates appear for the first time.

## Choose a table

| Collection | Tables | Where to start |
|---|---:|---|
| Market data | 16 | [Share quotations](https://zulfkicar.github.io/pakmarkets/#table/core.psx_daily_quotations), [index members](https://zulfkicar.github.io/pakmarkets/#table/core.psx_index_constituent_observation), [futures](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_observation), [commodities](https://zulfkicar.github.io/pakmarkets/#table/core.pmex_source_post_date_eod), [KIBOR](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_fixing), [auctions](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_government_auction_observation) |
| Calculated indicators | 18 | [Adjusted prices](https://zulfkicar.github.io/pakmarkets/#table/prices.adjusted_history), [share indicators](https://zulfkicar.github.io/pakmarkets/#table/strict.psx_raw_feature_v1), [KIBOR spreads](https://zulfkicar.github.io/pakmarkets/#table/strict.sbp_kibor_curve_feature_v1) |
| Reference data | 41 | [Calendar](https://zulfkicar.github.io/pakmarkets/#table/core.psx_session_calendar), [company notices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation), [security lookup](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_to_durable_mapping), [adjustment evidence](https://zulfkicar.github.io/pakmarkets/#table/prices.event_evidence) |

For a historical price chart, use the appropriate adjusted close in `prices.adjusted_history`. Check `adjustment_segment` and the underlying company first. A price series can cross a gap in identity or an unresolved change in units.

For returns between trades, start with `gross_return` and inspect `return_status`. The table contains 1,601,519 returns, including 518,080 based on inferred reference prices. Filter on `gross_return_eligible` for the 1,083,439 returns based on reported references. Use `conservative_action_return` to leave out intervals with an unresolved notice. Check the time between trades. It can be weeks or months.

**PSX price limits.** [Look up the 17 reconstructed regimes](https://zulfkicar.github.io/pakmarkets/price-limits/), [get the CSV](https://zulfkicar.github.io/pakmarkets/price-limits/psx-price-limit-schedule-v1.csv) or [save the two-page PDF](https://zulfkicar.github.io/pakmarkets/price-limits/psx-price-limit-guide-v1.pdf). The guide documents the V1 calculation, differences from historical downside rates and the 2008 floor approximation.

## Known limits of V1

- **A day without a trade can have a price.** When the close carries forward, a zero high or low is filled from that close. The resulting flat range describes a convention. No one necessarily traded at that price. A blank trade-to-trade return should stay blank.
- **Historical coverage is incomplete.** Many companies that left the market before 2017 are absent. A backtest of the surviving codes can overstate performance. No eligibility flag certifies what was public on a given day.
- **Adjustments have gaps.** There are no dividend, bonus or rights factors before 11 November 2013. Some later entitlements also lack factors. Purchasing rights requires an assumption about participation. Avoid calculating investor returns from changes in adjusted price levels.
- **Some reported prices are unreliable.** Early opening prices often repeat the previous close. Check `price_basis` and `reference_basis` before using them. Some older quotations use placeholders or appear under reused codes.
- **Notice dates have different meanings.** A sheet can repeat an earlier notice. Use `announcement_date` only where established. Coverage of the daily notice sheets ends on 24 July 2026.
- **Market conventions change.** The meaning of several commodity fields appears to change in late 2020. The [methods guide](METHODS.md) covers this and remaining index, interest-rate and futures limitations.

## Download the data

For one table, choose **Download** on its catalogue page. To install everything, [get the matching project ZIP](https://github.com/zulfkicar/pakmarkets/archive/refs/tags/V1.zip), extract it and open a terminal in the folder containing `download.py`. Use Python 3.11 or newer. Allow 4 GB of free space for the 1.44 GB download, 1.76 GB of installed files and temporary copies.

```sh
python download.py --output dataset
```

The downloader checks the file sizes and SHA-256 checksums. It unpacks compressed tables and the guide. Run the same command again after an interruption. A conflicting file stops installation. To select just the KIBOR fixing table, use its ID.

```sh
python download.py --output rates --table core.sbp_kibor_fixing
```

The 96 [supporting PDFs](https://zulfkicar.github.io/pakmarkets/#table/prices.event_evidence) are separate downloads. The guide includes `documents.csv` with original addresses, hosted links and checksums. To browse offline, open `docs/index.html` from the project ZIP.

## Joining tables

| Records | Join columns | Check before combining |
|---|---|---|
| Share prices and indicators | `symbol`, `trading_date` | Sort by date within each code. Some series use later names. Shell quotations are under WAFI. |
| Notices and reviewed terms | `action_id` | Several notices can describe the same payout. Use `event_id` for one reviewed adjustment and `group_id` for similar reports. |
| KIBOR | `observation_date`, `report_number`, `tenor_quantity`, `tenor_unit` | The source repeats a report on eight dates. Use the first copy when counting observations. |
| Commodities | `quote_id` | Contracts with different delivery months can share a code. |
| Economic observations | `series_row_id` | Check `definition_id` for changes in frequency or units. |
| Futures and index members | `record_id` | Numbering is separate for each market. Check the related record ID in duplicate reports. |
| Government auctions | `event_id`, `observation_id` | Distinguish the auction from its individual results. |

## Coverage and verification

The notice, reviewed-term and bonus-screen tables retain existing notice IDs. The adjusted history is sorted by code and date. Join it by key because row positions and segment boundaries have changed. Sixteen fields were added across the quotation, price-limit, notice, auction, index and event tables.

From the project folder, after downloading all tables, run the following checks.

```sh
python -m pip install numpy pandas pyarrow pytest
python verify_methods.py dataset
python -m pytest -q tests
python verify_series.py dataset --symbol EWIC --symbol DCR
```

For the complete calculation check, run `python verify_series.py dataset` without a symbol filter. It takes several minutes. The [calculation inputs](src/pakmarkets/calculation_inputs.json) contain numerical event terms and reviewed dates. The check reproduces adjusted prices, returns and the 30 default share indicators. It cannot establish the accuracy of the original providers or the historical availability of their reports.

## Citation and licences

Muhammad Zulfiqar Ali. *PakMarkets V1*, revision of 29 December 2026. Cite the table ID, original provider, coverage dates, revision date and source commit. Record any changes and the SHA-256 of `SHA256SUMS.txt` for this revision.

```text
86ad1387276ecbed32feb9ddae67fa582d78452496a2737ff96cef5115752688
```

The earlier V1 checksum file had SHA-256 `3697eb2641d51f0e764d6f2fc6044545d07e52eaeca7a9a48b48fc5afce1d121`. A tag or a source commit alone cannot recover a previous copy of the data.

[Sources and attribution](RIGHTS.md) · [Data licence](LICENSE-DATA.md) · [Software licence](LICENSE) · [Font licence](docs/FONT-LICENSE.md)
