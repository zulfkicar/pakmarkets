# PakMarkets V1

[Ask PakMarkets](https://zulfkicar.github.io/pakmarkets/ask/) · [Market explorer](https://zulfkicar.github.io/pakmarkets/) · [Data guide](https://zulfkicar.github.io/pakmarkets/guide.html) · [PSX price limits](https://zulfkicar.github.io/pakmarkets/price-limits/)

PakMarkets covers Pakistan’s share market, indices, commodities, interbank rates, government auctions and economic indicators. The full collection has **24 Parquet tables, 370 fields and 7,135,661 rows**. The tables measure different things, from a security on a trading date to a single company announcement.

## Choose a download

| Download | Contents | Size |
|---|---|---:|
| [Full collection](https://github.com/zulfkicar/pakmarkets/releases/download/V1/PakMarkets-V1.zip) | All 24 tables, field definitions, offline explorer and chat | 613.3 MB |
| [PSX collection](https://github.com/zulfkicar/pakmarkets/releases/download/V1/PakMarkets-V1-PSX.zip) | Daily quotations, sessions, price-limit schedule and seven company tables | 531.7 MB |
| [psx.parquet](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx.parquet) | Daily prices, volume, corporate actions, returns, indicators and estimates | 519.0 MB |

The **Calendar** folder contains [trading sessions](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_sessions.parquet) and [psx_price_limit_schedule.parquet](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx_price_limit_schedule.parquet). The schedule has one row for each of 17 periods between 2 January 2002 and 30 September 2026. A date belongs to a period when `from_inclusive <= trading_date` and `trading_date < to_exclusive`. The schedule describes historical estimates. See the notes for exceptions.

The two ZIPs contain the same daily file. Download either one, extract it and open `index.html`. Run `python verify.py` inside the extracted folder to check every packaged file.

The [V1 release](https://github.com/zulfkicar/pakmarkets/releases/tag/V1) also provides individual Parquet files. The [directory](data/README.md) lists keys, dates and links for all 24.

## Ask about the data

[Ask PakMarkets](https://zulfkicar.github.io/pakmarkets/ask/) searches the field dictionary and data guide, looks up symbols and runs selected calculations in your browser. Open the SQL to see the filters or save the displayed rows as CSV. For example, ask “Compare IMAGE and IMAGER2 on 16 April 2024”, then “And on 25 March 2024?”

The assistant runs without an account or API key. The web version reads static files from this site. In a downloaded copy, choose the Parquet files when prompted. Optional **Local AI** on the web downloads a 271 MB model to generate short explanations from retrieved text. Check model output against the linked evidence. Numerical queries run separately in DuckDB. See the [browser documentation](web/README.md) for examples and limitations.

## Read PSX prices

**PSX daily data** spans 30 June 1998 through 30 September 2026. Each row identifies one symbol and trading date. The 891 symbols include rights, funds and preference shares. A symbol is not a permanent company identifier.

| Measure | Observations |
|---|---:|
| Daily observations | 3,614,857 |
| Positive trading volume | 2,059,692 |
| Zero recorded volume | 1,555,165 |
| Observed opening price | 1,580,789 |
| Complete OHLCV within the daily range | 1,556,333 |
| Eligible holding return | 1,083,058 |
| Corporate actions | 4,292 |

Use `open` for observed openings. The fields `reported_open`, `archive_open`, `estimated_open` and `early_median_open` have different evidence and timing. An estimate that uses end-of-day information cannot establish a price available at the opening.

Run the following DuckDB query in an extracted folder. An ordinary share and a separately traded right keep distinct rows.

```sql
SELECT symbol, trading_date, open, high, low, close, volume
FROM read_parquet('psx.parquet')
WHERE symbol IN ('IMAGE', 'IMAGER2') AND trading_date = DATE '2024-04-16'
ORDER BY symbol;
```

| Symbol | Close, PKR | Volume |
|---|---:|---:|
| IMAGE | 11.75 | 3,599,000 |
| IMAGER2 | 0.96 | 11,987,500 |

For a single symbol in Python, install pandas and PyArrow, then select only the columns you need.

```python
import pandas as pd

hbl = pd.read_parquet(
    "psx.parquet",
    columns=["symbol", "trading_date", "open", "high", "low", "close", "volume"],
    filters=[("symbol", "=", "HBL"), ("volume", ">", 0)],
)
print(hbl.tail())
```

## Download individual tables

From a copy of this repository, use Python 3.11 or later. The downloader checks file length and SHA-256 before installing each table. It refuses to overwrite different data.

```sh
python download.py --list
python download.py --table psx --table psx_sessions --table psx_price_limit_schedule --output prices
python download.py --table kibor --output rates
```

Omit `--table` for the full set, or use `--psx` for the ten PSX tables. For the explorer and chat, use one of the ZIPs above.

## Evidence and downloads

- [Table directory](https://github.com/zulfkicar/pakmarkets/releases/download/V1/tables.csv) and [field definitions and missing counts](https://github.com/zulfkicar/pakmarkets/releases/download/V1/fields.csv)
- [Interactive price-limit calculator](https://zulfkicar.github.io/pakmarkets/price-limits/), [17-period CSV](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx-price-limit-schedule-v1.csv) and [illustrated PDF](https://github.com/zulfkicar/pakmarkets/releases/download/V1/psx-price-limit-guide-v1.pdf)
- [Historical research samples](https://github.com/zulfkicar/pakmarkets/releases/download/V1/PakMarkets-V1-research.zip) with [sample definitions](https://github.com/zulfkicar/pakmarkets/blob/V1/HISTORICAL.md)
- [Calculation inputs](https://github.com/zulfkicar/pakmarkets/releases/download/V1/PakMarkets-V1-inputs.zip) for the [source checks](https://github.com/zulfkicar/pakmarkets/blob/V1/evidence/README.md) and [index of 96 source documents](https://github.com/zulfkicar/pakmarkets/releases/download/V1/documents.csv)
- [Checksums for the release files](https://github.com/zulfkicar/pakmarkets/releases/download/V1/SHA256SUMS.txt) and [machine-readable table downloads](https://github.com/zulfkicar/pakmarkets/releases/download/V1/downloads.json)

Coverage varies by source. The files do not establish when every value first became available. Account for missing issuers, zero-volume days, changes of instrument and the effective dates of actions. Read the [methods](https://github.com/zulfkicar/pakmarkets/blob/V1/METHODS.md) and [source terms](https://github.com/zulfkicar/pakmarkets/blob/V1/RIGHTS.md) before use.

The SHA-256 digest of `SHA256SUMS.txt` is `8ba80d1e03eee2df43a5787a1aeb5b9f45c30d4c225aa944b5b91425a26ead2e`.

## Citation

Muhammad Zulfiqar Ali. *PakMarkets V1*. Cite the table, its original provider and the dates used. The [compilation licence](LICENSE-DATA.md) covers the author’s contribution. See the [software licence](LICENSE) and [browser dependency notices](docs/ask/notices.txt).
