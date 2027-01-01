# PakMarkets V1 source evidence

[Data guide](../METHODS.md) · [Table directory](../data/README.md) · [Historical samples](../HISTORICAL.md)

## Exchange quotations

The [report register](exchange-receipts.csv) identifies exchange summaries and checksums. The [source map](source-map.csv) covers 9,033 observations from 237 exchange codes across 2,785 dates. Each record gives the exchange code, date, source line and available information about the weighted-price report. The map uses four routes.

| Route | Observations | Where to look |
|---|---:|---|
| add | 8,169 | Daily file, under the security’s own symbol |
| pair | 756 | Daily file, with the printed code in exchange_symbol |
| debt | 71 | PSX debt quotations |
| index | 37 | KSE-30 index futures |

Check [the seven dated aliases](alias-pairs.csv) before treating two tickers as different instruments. A matching price on a single date is insufficient evidence. In 19 matched cases a provider recorded a value when the exchange opening was absent. The [price comparisons](openings.csv) preserve the competing evidence. Use the reported field for the provider number.

The [17-period schedule](../docs/price-limits/psx-price-limit-schedule-v1.csv) and [calculator](https://zulfkicar.github.io/pakmarkets/price-limits/) document historical price bounds. The [validation table](open-model-validation.csv) compares opening estimates with observations withheld from the model fit.

## Issuer and corporate-action records

The [source document index](documents.csv) covers 96 PDFs and 3,756 pages. It gives an original source, a release URL, page count, byte count and checksum for each document. Providers retain their rights. See the [source terms](../RIGHTS.md).

- [Dated notice decisions](notice-decisions.csv), [evidence pages](notice-pages.csv) and [open questions about issuer notices](unresolved-symbols.csv)
- [Trade price checks](trade-corrections.csv), [inactive quotations](no-trade-quotations.csv) and [changes between trades](return-changes.csv)
- [Verified cash amounts](verified-cash-comparisons.csv), [rights terms](payment-and-rights-sources.csv) and [multiple entitlements](multiple-entitlements.csv)
- [Dated identifier matches](dated-isin-matches.csv) and [conflicting GHGL identifiers](ghgl-rights-conflict.csv)
- [Exchange references under dated names](november-alternate.csv), [direct closing file matches](november-direct.csv) and [auction amounts](auction-546.csv)

## Three price differences

In these three cases, the [issuer and clearing documents](payment-and-rights-sources.csv), [contemporaneous notices](remaining-payout-sources.csv), [index workbooks](three-cases-index.csv) and [price registers](three-cases-register.csv) answer different questions. The [two issuer cash amounts](verified-cash-comparisons.csv) are distinct from the changes in exchange marks. Neither has a new price factor.

**ADMM · 22 October 2018.** [Artistic Denim](https://dps.psx.com.pk/download/document/153566.pdf#page=48) confirms that it paid PKR 2.50 for the 2018 financial year. The amount times 84 million shares gives the reported PKR 210 million. Subtracting the payout from 66.00 gives 63.50. The exchange prints 63.60 on 17–19 October without a trade. The actual closes were PKR 66.00 on 16 October and 64.50 on 22 October. Using the confirmed payment gives (64.50 + 2.50) / 66.00 − 1, or +1.5152% before costs and tax. That separate cash calculation does not settle the PKR 0.10 discrepancy.

**MSOTPS · 20 November 2025.** Pages 26 and 27 of the [8 October report](https://dps.psx.com.pk/download/quote/2025-10-08.pdf#page=26) use a currency amount and a percentage for 1.82. [Masood Textile's subsequent accounts](https://masoodtextile.com/docs/interim/Half%20Year%20-%20Dec%202025.pdf#page=16) give PKR 1.8183 per preference share and PKR 50.003 million paid, consistent with 27.5 million shares. The price calculation gives 9.76 − 1.8183 = 7.9417. The exchange shows 9.58 for 24 inactive sessions before the provider's reference changes. One register archive dated 5 November contains a member dated 6 November. The dated constituent workbooks confirm the marks independently. All 2,650 provider rows have zero volume. There is no trade return to estimate.

**JSBLR1 · 10 July 2023.** [The clearing notice](https://dps.psx.com.pk/download/attachment/211597-1.pdf#page=3) identifies the right as PK0088203069. On 7 July the KSE All Shares workbook records 9,000 units at PKR 4.39. The [closing file](https://dps.psx.com.pk/download/mkt_summary/2023-07-07.Z) omits the right. It is the sole positive-volume omission among 542 constituents. The [bank-sector and market totals](rights-volume.csv) both differ by exactly 9,000. July 10 reconciles. The 6 July register shows the same 5.39 mark and 4.39 lower limit for JSBL and the right. The [7 July archive](https://dps.psx.com.pk/download/symbol_price/2023-07-07.zip) shows a 0.01 mark for the right. The [10 July closing report](https://dps.psx.com.pk/download/closing_rates/2023-07-10.pdf#page=2) confirms the 0.01 reference and 0.22 close. The archive date does not establish publication time. [Settlement was scheduled for 11 July](https://dps.psx.com.pk/download/attachment/211459-1.pdf). The evidence does not establish settlement, cancellation or the reason for the reference change.

## Reproduce source checks

These checks use the separate [calculation inputs](https://github.com/zulfkicar/pakmarkets/releases/download/V1/PakMarkets-V1-inputs.zip). This archive retains the input records, calculation intermediates, definitions and document references used for the audits. They overlap the daily collection. Avoid stacking them with the published Parquet tables.

From the repository root, install Python 3.11 or later with NumPy, pandas and PyArrow. Extract the inputs and leave the [historical samples](https://github.com/zulfkicar/pakmarkets/releases/download/V1/PakMarkets-V1-research.zip) zipped.

```sh
python verify_methods.py PakMarkets-V1-inputs
python verify_revision.py PakMarkets-V1-inputs --historical PakMarkets-V1-research.zip
python verify_corrections.py PakMarkets-V1-inputs
python verify_series.py PakMarkets-V1-inputs
```

The scripts compare the [input hashes](input-hashes.json), calculate source-level indicators and adjustments, and check specific events. Counts from an input file can differ from the sample in the daily file because of security eligibility, dated aliases and interval rules. For a downloaded collection, run its own `verify.py` to check the packaged files.
