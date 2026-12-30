# PakMarkets V1 historical research files

30 December 2026 revision · A separate, retrospective research sample

The regular V1 installer does not load this archive. Keep each file independent. A price reference inferred from a historical opening or an unchanged inactive price may conceal a distribution. No early result here qualifies as a reported-reference total return. No sample certifies that its inputs were public at the time.

| File | Rows | Interpretation |
|---|---:|---|
| earlier-features.parquet | 431,713 | Five finite-window measures for 534 tickers, 3 June 2005 to 1 November 2013. Every window has 21 consecutive session quotes, positive references including estimates and an active last date. |
| inferred-targets.parquet | 349,519 | Separate labels on exactly the following scheduled session for 401 codes. The previous actual trade must be the input date. |
| all-inferred-returns.parquet | 518,080 | Each numeric trade interval based on inferred references, including 105 ending after 1 November 2013. Some span many sessions. |
| november-alternate-symbols.csv | 178 | Verified exchange references under earlier tickers, including 176 active rows. Only the dated reference is used in V1. Later controls use future information. |
| november-trade-comparisons.csv | 949 | Adjacent active dates with two verified closing-file matches (839 same-code and 110 earlier-code comparisons) and no reference change at either end. These are price ratios for 4–8 November 2013. No wealth or eligibility claim follows. |
| august-2022-membership-estimates.parquet | 1,001 | One proposed constituent per index and ISIN, using 29 July and 2 August to examine 1 August. This uses later observations. No missing weights or float data have been invented. |
| psx-daily-weighted-averages.parquet | 1,009,221 | Exchange daily weighted averages under the printed ticker, matched to positive-volume provider observations by date and ticker. Keep this measure separate from the provider average. |
| psx-average-sources.csv | 3,023 | Report dates, PDF URLs, SHA-256 digests, cover pages and row counts for the weighted averages. |
| corrected-trade-comparisons.csv | 49 | Intervals adjoining 25 corrections to a close or volume. Forty-eight price ratios pass the reference and notice checks. POML is withheld because a dividend intervenes. |
| additional-index-prices.csv | 2,221 | Prices and positive volumes as printed in constituent workbooks for seven instruments outside the quoted panel. No OHLC reconstruction or return. |
| index-price-comparisons.csv | 97 | Targeted cross-checks of marks, quotation sheets and closing files for those instruments. Includes all direct disagreements. |
| historical-identifier-candidates.csv | 5 | Secondary leads for one ordinary share and four rights. They supply no permanent ID or verified ISIN. |
| issue-quotation-evidence.csv | 544 | Dated corroborating prices and instrument details for those five codes. No identifier is imputed on these dates. |
| printed-futures-history.csv | 2,852 | Prior V1 counts by the earlier contract strings. The main download groups by restored labels. Do not combine the two histories. |

The five historical features are the one-session simple return, 20-session log return, sample standard deviation of 20 daily log returns, closing price relative to its 20-session average minus one and 20-session mean of close times volume. They follow V1 price breaks. Of the earlier rows, 405,140 have at least ten active days and 260,866 have all 21 active. The five measures have been independently recalculated from the quotations.

## Example

After extracting the files, run this query from the extracted folder using DuckDB. It returns 341,015 pairs. Keep the target column and target date out of the model inputs. Use the target date for chronological splits and leave an appropriate gap for overlapping windows.

    SELECT x.*, y.target_date, y.next_inferred_price_return
    FROM 'earlier-features.parquet' AS x
    JOIN 'inferred-targets.parquet' AS y
      ON x.symbol = y.symbol AND x.trading_date = y.input_date
    WHERE x.active21 >= 10 AND y.target_date > x.trading_date
    ORDER BY x.trading_date, x.symbol

## Reproduce from V1

Use the matching 30 December 2026 V1 installation. In DuckDB set the dataset_dir variable to the directory containing catalog.json and tables. Use forward slashes on Windows. Then load historical_research.sql in the same connection.

    SET VARIABLE dataset_dir = 'path/to/dataset';
    .read historical_research.sql
    SELECT count(*) FROM pm_earlier_20;
    SELECT count(*) FROM pm_earlier_next_session;
    SELECT count(*) FROM pm_inferred_returns;
    SELECT count(*) FROM pm_index_prices_outside_quotes;

The SQL also exposes the retrospective August membership review. None of these views updates stored data. For source provenance and limitations consult the matching V1 methods guide and the included data terms. Always retain your edition and checksums.

## Exchange daily weighted averages

The exchange series covers 617 codes from 23 January 2014 through 30 September 2026. For each selected row the PDF date, page, price columns and ticker passed a coordinate check and an independent text read. The close matches to the paisa. On continuous multipage tables the average column can be labelled on an earlier page in the same PDF. A separate read of 62,870 observations across 185 reports verified the ticker, close, average, capital and reporting month together. Of these, 25,354 have a heading on an earlier page. Both the close and the average are inside the reported high and low. The screen leaves out untraded dates, correction-journal dates for the ticker, missing ranges and uncertain text. A different ticker also requires unambiguous register and identifier support. This comparison uses later evidence. Ticker relationships may run in either direction.

The provider reports zero for 74,495 of the selected rows, the same number as PSX for 815,669 and a different positive value for 119,057. Of 91,298 active rows with zero provider average, 16,803 have no covered alternative. In the 12 May 2023 to 7 March 2024 gap alone, the exchange figure covers 65,187 of 69,839 active rows. Use the exchange and provider measures separately. Retain missing observations when neither covers the chosen measure.

The exchange measure is transcribed from a printed column. A strict sensitivity check flags 207 rows, six of them with missing provider averages. If at least one unit traded at both extrema, volume is V, and all observations refer to the same trades, the volume-weighted average must be between low + (high − low) / V and high − (high − low) / V. The flag allows half a paisa for rounding. Trading conventions and the scope of each source can differ. The flag does not prove that the printed rate is wrong.

    SELECT symbol, trading_date, exchange_symbol, psx_daily_weighted_average, source_page
    FROM 'psx-daily-weighted-averages.parquet'
    WHERE comparison = 'provider unavailable' AND NOT outside_conditional_bounds

## Prices outside the quoted panel

The view `pm_index_prices_outside_quotes` selects 2,221 index records after grouping 3,184 underlying observations in 1,443 workbooks. It requires a trading session, positive reported volume and price, consistent observations for the code on its date, one unambiguous ISIN that agrees with the identifier register, and a supported security ID with no quotation history. It excludes codes in the primary panel. The downloadable file adds workbook locations, checksums and comparison flags.

| Instrument type | Symbols | Observations |
|---|---|---:|
| Ordinary shares | GLPL | 1,361 |
| Preference shares | JSCLPSA | 797 |
| Rights | FRSMR, MUGHALR2, OBOYR2, TOMCLR, TSBLR1 | 63 |

Start with `direct_disagreement = false` for the 2,205 rows where at least one additional price check agrees and no tested daily quotation or closing-file comparison disagrees. This screen cannot verify execution or settlement. A figure can be stale, including an identical price and volume repeated in adjacent sessions. Sixteen pairs repeat. Treat each row as an index publication. Retain the trading date and the named instrument, including its class.

The daily quotation check matched the price on 2,162 rows and differed on 15. The other 44 lacked a comparable print. The 97 targeted closing-file checks include all 59 missing or conflicting daily price checks, repeats and unusual dates. Of those 97, 88 match both price and volume. Seven conflicts with a daily price agree with the closing file. Eight conflict with both. One further row agrees on price but differs on volume. All 16 disagreements remain visible. The checks are targeted and cannot estimate the market-wide error rate.

Exchange register marks serve another purpose. Twelve differ, 13 have a member-date discrepancy, and two on 13 February 2025 have competing marks in the same archive. These flags alone do not invalidate an index print. No adjusted price, distribution or investor return is supplied for these seven instruments.

## Historical instrument checks

These five leads come from a [third-party copy of the Central Depository Company list dated 11 January 2022](https://www.scribd.com/document/880877096/Sec-List). The identifier checksum passes for each entry. The printed issue size and face value agree with the capital in contemporary PSX reports to their displayed precision. The copy is a retrospective lead. An identifier's appearance there does not establish historical validity, publication timing or an unbroken series.

The linked observations cover 446 ASRL trades and all 98 traded dates for the four 2017 rights GHGLR1, HSMR1, ICLR1 and SMLR1. Exchange quotations confirm name, code, price and capital on 520 observations. Closing files confirm name, code, price and volume on another 24. The 13 April 2016 ASRL quotation and earlier history outside this review still lack those checks. [ASRL merged into Macter on 31 July 2017](https://www.psx.com.pk/psx/themes/psx/uploads/Merger_Report_%2818-Apr-2023%29.pdf#page=2). Do not apply a successor's identifier to the earlier series or convert a right into the parent's ordinary share. These files supply no default security links. All five appear as closed in the copy. The CDC live date is a depository field and can differ from the first PSX trade.

**Do not join on a candidate ISIN.** One of the five directly conflicts with the exchange. Page 315 of the copy pairs PK0064303024 with GHGLR1 and PK0064303040 with GHGLR2. All 17 dated PSX workbooks from 19 November to 11 December 2018 print PK0064303024 against GHGLR2. The issues also have different sizes. Keep both observations and the conflict flag. The report dated 21 November 2018 repeats the previous day's workbook on a closed date, leaving 16 distinct files. The other four checks found no competing code in the index summary. That absence does not authenticate the numbers.

## Corrected trade comparisons

These figures use the public corrections in the matching V1 edition. They compare real trade prices after applying the journal. A ratio requires consecutive recorded trades, a complete session path, consistent references and no intervening booked action or open notice. This file does not create eligible returns or modify the primary index. Every row is retrospective. The corrected indicators for all 78 affected codes are in the standard download.
