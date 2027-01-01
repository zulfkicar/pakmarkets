# PakMarkets V1

[Explore the data](index.html) · [Tables](tables.csv) · [Columns](fields.csv) · [Data guide](guide.html) · [Sources and terms](reference/RIGHTS.md)

[Ask PakMarkets](ask/index.html) can look up fields and calculate answers from your files in the browser. Choose the extracted Parquet files when prompted. Questions and files stay on your device.

## PSX daily market data

[**psx.parquet**](psx.parquet) contains daily quotations for 891 Pakistan Stock Exchange symbols from 30 June 1998 through 30 September 2026. Each row represents one series symbol on one date. The symbol count includes rights and preference shares. The file has 3,614,857 rows and 111 columns.

| Columns | Contents |
|---|---|
| 1–7 | Symbol, trading date, open, high, low, close and volume |
| 8–10 | Reference price, exchange weighted average and provider average |
| 11–13 | Previous trade date, holding period in sessions and gross return |
| 14–28 | Adjustment dates, share, capital and distribution prices, and adjusted volume |
| 29–42 | Corporate action terms and factors on the effective date |
| 43–69 | Technical indicators |
| 70–71 | Weekday and month |
| 72–85 | Opening estimates, ranges, estimated price limits and turnover |
| 86–101 | Conditional holding returns and corporate action terms |
| 102–111 | Provider fields, archive prices, printed exchange symbol, name and sector |

Prices are in Pakistani rupees. Volume is the reported quantity traded. The series covers shares and other listed securities, including ETFs, rights and preference shares. The file includes the row key, date range and descriptions of all 111 fields in its Parquet metadata.

**For daily prices, start with `open`, `high`, `low`, `close` and `volume`.** For opening-price research, read `archive_open` and `estimated_open` alongside `open`. The `reported_open` field can contain a reference price. See [price definitions](guide.html) before using alternative readings.

**Find a security.** Use `symbol` for a price series and `exchange_symbol` for a code as printed on an exchange report. In the [explorer](index.html), choose **Exchange code** to look up a dated code such as TPLPL. The ordinary share IMAGE and the right IMAGER2 have distinct rows.

## Read trading prices

Run this query in DuckDB from the extracted directory. It selects the 2,059,692 observations with positive trading volume.

~~~sql
SELECT symbol, trading_date, open, high, low, close, volume
FROM read_parquet('psx.parquet')
WHERE volume > 0
ORDER BY symbol, trading_date;
~~~

In Python, select just the columns and dates you need.

~~~python
import pandas as pd

hbl = pd.read_parquet(
    "psx.parquet",
    engine="pyarrow",
    columns=["symbol", "trading_date", "open", "high", "low", "close", "volume"],
    filters=[("symbol", "=", "HBL"), ("volume", ">", 0)],
)
print(hbl.tail())
~~~

## Select observations

| Use | Filter | Rows |
|---|---|---:|
| Daily quotations | All rows | 3,614,857 |
| Trading days by security | `volume > 0` | 2,059,692 |
| Trades with a closing price | `volume > 0 AND close > 0` | 2,059,665 |
| Trades with an opening price | `volume > 0 AND open IS NOT NULL` | 1,580,789 |
| Open and close inside the daily range | `volume > 0 AND low > 0 AND open BETWEEN low AND high AND close BETWEEN low AND high` | 1,556,333 |
| Adjusted prices | `basis_date IS NOT NULL` | 1,083,889 |
| Holding returns | `gross_return IS NOT NULL` | 1,083,058 |
| Consecutive-session holding returns | `return_sessions = 1` | 997,562 |
| Corporate actions | `event_id IS NOT NULL` | 4,292 |

The 1,555,165 zero-volume observations can contain a closing mark or reference price. Keep these dates when studying corporate actions. Of the 4,292 actions, 160 take effect on a zero-volume date.

## Files

- [Trading calendar](calendar/psx_sessions.parquet) covers 6,984 exchange sessions.
- [PSX price-limit schedule](calendar/psx_price_limit_schedule.parquet) covers 17 periods. Join the date on or after the start and before the end.
- **companies** contains issuer links, financial announcements, book closures, meetings, shareholder entitlements, listings and payouts.
- **supplementary** contains quotations from separate listing periods and dates with unresolved price or identity issues.
- **markets** covers indices, KIBOR, PMEX, PSX futures, [debt quotations](markets/psx_debt.parquet), [index futures prices](markets/psx_index_futures.parquet), Treasury bill and bond auctions, and economic series.

The [field guide](fields.csv) gives the type, units, definition and coverage of each column. Open [index.html](index.html) to search the files or explore a symbol and year. The [price-limit guide](reference/psx-price-limit-guide-v1.pdf) accompanies the [17-period schedule](reference/psx-price-limit-schedule-v1.csv).

Run `python verify.py` to check the files against [SHA256SUMS.txt](https://github.com/zulfkicar/pakmarkets/releases/download/V1/SHA256SUMS.txt). The check uses the Python standard library.
