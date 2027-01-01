# PakMarkets V1

PakMarkets brings together share prices, company notices, index members, futures, commodities, interest rates and economic statistics for Pakistan. Daily quotations cover **723 stock codes** from 30 June 1998 to 30 September 2026. **454 codes have adjusted prices**.

**[Download 28 Parquet tables · 612 MB](https://github.com/zulfkicar/pakmarkets/releases/download/V1/pakmarkets-V1-data.zip)** · [Search the tables](https://zulfkicar.github.io/pakmarkets/) · [Column guide](data/README.md) · [Full V1 release](https://github.com/zulfkicar/pakmarkets/releases/tag/V1)

## Start with the data

The Parquet files contain dates, identifiers, values and the labels needed to read them. You can use the tables without filtering review flags. All 28 fit in one ZIP. You can also download a single table.

| Download | Rows | Best for |
|---|---:|---|
| [Daily share prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_daily.parquet) | 3,629,228 | Prices and volume for 723 codes, including days without recorded trades |
| [Complete traded prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_trades.parquet) | 1,703,557 | Positive volume and an opening and closing price inside the trading range |
| [Reported references](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_references.parquet) | 1,778,040 | Positive reference prices from the provider and PSX |
| [Adjusted prices](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_adjusted.parquet) | 1,362,831 | Historical comparisons within one adjustment segment |
| [Returns between trades](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_returns.parquet) | 1,083,238 | Gross returns on screened intervals, with start and end dates |
| [Share indicators](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_indicators.parquet) | 3,629,228 | The V1 indicators with recalculated histories for 78 corrected codes |

The [other tables](data/README.md#files) cover corporate actions, trading dates, indices, futures, commodities, interest rates, government debt and the economy. The [17-regime price-limit guide](https://zulfkicar.github.io/pakmarkets/price-limits/) includes a CSV and a two-page PDF.

To use Python, get the [V1 source ZIP](https://github.com/zulfkicar/pakmarkets/archive/refs/tags/V1.zip). Run the following in the extracted folder. Omit `--table psx_daily` to get all 28 files.

```sh
python download.py --data-only --table psx_daily --output market-data
```

**Choose one calculation basis.** The daily price and indicator tables apply reviewed corrections. Adjusted prices and returns use the original V1 inputs and reviewed return screens. Earlier observations can include carried prices, repeated opening quotes or a later stock code. Read the [selection rules](data/README.md#choosing-a-series) before combining tables.

## Full archive and evidence

**V1 revision of 30 December 2026, published 1 January 2027.** The [full archive](https://zulfkicar.github.io/pakmarkets/#home) contains 75 tables, 37,491,943 rows and 854 columns. It preserves the source fields and audit history behind the Parquet downloads. This revision adds verified references and correction records, repairs return intervals and separates source dates from economic dates. See the [review evidence](evidence/README.md), [field guide](https://github.com/zulfkicar/pakmarkets/releases/download/V1/field-guide.zip) and [methods](METHODS.md).

If you already have V1, keep your old files and checksums. Download the matching code and data into a **new folder**. The V1 name stays the same across revisions.

**Optional historical research.** [Download the separate archive](https://github.com/zulfkicar/pakmarkets/releases/download/V1/pakmarkets-V1-historical-research.zip) for earlier features and targets, exchange-weighted averages, dated price comparisons, estimated index membership, earlier futures labels, seven additional instruments in index reports and five provisional identifier leads. The full installer does not load it. [Read the sample definitions](HISTORICAL.md) before using the data.

### Choose a full-archive table

| Collection | Tables | Where to start |
|---|---:|---|
| Market data | 16 | [Share quotations](https://zulfkicar.github.io/pakmarkets/#table/core.psx_daily_quotations), [index members](https://zulfkicar.github.io/pakmarkets/#table/core.psx_index_constituent_observation), [futures](https://zulfkicar.github.io/pakmarkets/#table/core.psx_futures_oi_observation), [commodities](https://zulfkicar.github.io/pakmarkets/#table/core.pmex_source_post_date_eod), [KIBOR](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_kibor_fixing), [auctions](https://zulfkicar.github.io/pakmarkets/#table/core.sbp_government_auction_observation) |
| Calculated indicators | 18 | [Adjusted prices](https://zulfkicar.github.io/pakmarkets/#table/prices.adjusted_history), [share indicators](https://zulfkicar.github.io/pakmarkets/#table/strict.psx_raw_feature_v1), [KIBOR spreads](https://zulfkicar.github.io/pakmarkets/#table/strict.sbp_kibor_curve_feature_v1) |
| Reference data | 41 | [Calendar](https://zulfkicar.github.io/pakmarkets/#table/core.psx_session_calendar), [company notices](https://zulfkicar.github.io/pakmarkets/#table/core.psx_corporate_action_observation), [security lookup](https://zulfkicar.github.io/pakmarkets/#table/core.psx_observed_to_durable_mapping), [adjustment evidence](https://zulfkicar.github.io/pakmarkets/#table/prices.event_evidence) |

For a historical price chart, use the appropriate adjusted close in `prices.adjusted_history`. Check `adjustment_segment` and the underlying company first. A price series can cross a gap in identity or an unresolved change in units.

For returns between trades, start with `gross_return` and inspect `return_status`. Of 1,601,542 populated returns, 518,080 depend on inferred reference prices. Filter on `gross_return_eligible` for the 1,083,462 intervals covered by reported references. Use `conservative_action_return` for the 1,083,238 that also avoid open notices. Check the time between trades. It can be weeks or months.

For a corrected price study, start with `corrections.psx_source_corrections`. The [corrected indicators](https://zulfkicar.github.io/pakmarkets/#table/corrections.psx_corrected_features) cover the complete history of 78 affected codes. The original quotation columns remain available. Review the [calculation example](evidence/README.md#using-the-correction-journal) before joining these views.

**PSX price limits.** [Look up the 17 reconstructed regimes](https://zulfkicar.github.io/pakmarkets/price-limits/), [get the CSV](https://zulfkicar.github.io/pakmarkets/price-limits/psx-price-limit-schedule-v1.csv) or [save the two-page PDF](https://zulfkicar.github.io/pakmarkets/price-limits/psx-price-limit-guide-v1.pdf). The guide documents the V1 calculation, differences from historical downside rates and the 2008 floor approximation.

## Known limits of V1

- **A day without a trade can have a price.** When the close carries forward, a zero high or low is filled from that close. The resulting flat range describes a convention. No one necessarily traded at that price. A blank trade-to-trade return should stay blank.
- **Historical coverage is incomplete.** Many companies that left the market before 2017 are absent. A backtest of the surviving codes can overstate performance. No eligibility flag certifies what was public on a given day.
- **Adjustments have gaps.** There are no dividend, bonus or rights factors before 11 November 2013. Some later entitlements also lack factors. Purchasing rights requires an assumption about participation. Avoid calculating investor returns from changes in adjusted price levels.
- **Some reported prices are unreliable.** Early opening prices often repeat the previous close. Check `price_basis` and `reference_basis` before using them. Some older quotations use placeholders or appear under reused codes.
- **Notice dates have different meanings.** A sheet can repeat an earlier notice. Use `announcement_date` only where established. Coverage of the daily notice sheets ends on 24 July 2026.
- **Market conventions change.** The meaning of several commodity fields appears to change in late 2020. The [methods guide](METHODS.md) covers this and remaining index, interest-rate and futures limitations.

## Install the full archive

For one table, choose **Download** on its full-archive page. To install all 75, [get the matching project ZIP](https://github.com/zulfkicar/pakmarkets/archive/refs/tags/V1.zip), extract it and open a terminal in the folder containing `download.py`. Use Python 3.11 or newer. Allow 4 GB of free space for the 1.55 GB download, 1.87 GB of installed files and temporary copies.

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

The 29 additional fields preserve the earlier column order. Join price histories by code and date. Earlier adjustment segments and restored futures totals have changed. The raw notice IDs, payment dates as printed, provider trading fields and original identity flags remain available. The coverage register now includes all 723 quoted codes, including rows without a confirmed security ID.

From the project folder, after downloading all tables, run the following checks.

```sh
python -m pip install numpy pandas pyarrow pytest
python verify_methods.py dataset
python -m pytest -q tests
python verify_revision.py dataset
python verify_series.py dataset --symbol EWIC --symbol DCR
```

For the complete calculation check, run `python verify_series.py dataset` without a symbol filter. It takes several minutes. The [calculation inputs](src/pakmarkets/calculation_inputs.json) contain numerical event terms and reviewed dates. The check reproduces adjusted prices, returns and the 30 default share indicators. It cannot establish the accuracy of the original providers or the historical availability of their reports. Use `python verify_corrections.py dataset` to recalculate the 43 corrected indicator and calendar columns for all 78 codes. To check the optional archive too, run the revision check with the additional argument `--historical path/to/pakmarkets-V1-historical-research.zip`.

## Citation and licences

Muhammad Zulfiqar Ali. *PakMarkets V1*, revision of 30 December 2026. Cite the table ID, original provider, coverage dates, revision date and source commit. Record any changes and the SHA-256 of `SHA256SUMS.txt` for this revision.

```text
c71bc1cf4fefaf2e9697f339a3b9647baaa7ed41f246f8a329571a4ee3db5feb
```

The 29 December 2026 edition used checksum file SHA-256 `86ad1387276ecbed32feb9ddae67fa582d78452496a2737ff96cef5115752688`. An earlier V1 checksum file had SHA-256 `3697eb2641d51f0e764d6f2fc6044545d07e52eaeca7a9a48b48fc5afce1d121`. Keep checksums and copies of the files you used. A tag alone cannot recover a previous download.

[Sources and attribution](RIGHTS.md) · [Data licence](LICENSE-DATA.md) · [Software licence](LICENSE) · [Font licence](docs/FONT-LICENSE.md)
