# PakMarkets V1 · Data guide

[Explore the data](index.html) · [Ask PakMarkets](ask/index.html) · [Quick start](README.html) · [Field definitions](fields.csv) · [Sources](reference/RIGHTS.md)

## Trading dates and prices

The key in [psx.parquet](psx.parquet) is `symbol, trading_date`. Dates follow the Pakistan exchange calendar. The calendar contains 6,984 sessions. Daily quotations cover 6,980 of them. Four session dates have no quotation records for any security.

One daily row can represent many trades. A volume of zero indicates no recorded volume for the security on that date. Closing marks can appear on these dates. A missing price is blank. A code can be reused or changed, so check issuer identity before joining long histories.

| Field | Interpretation |
|---|---|
| open | Opening price on a traded date. Historical periods without an identifiable opening remain blank. |
| high, low | Prices at the extremes of the traded range. |
| close | Closing price or daily valuation. An official close can lie outside the traded range. |
| reference_price | Price used to measure the day's change. |
| weighted_average | Weighted price printed in the exchange report. |
| provider_average_price | Average supplied by the historical data provider. It may differ from the exchange average. |

Historical opening prices use the security identifier, date, range, close and volume to match source records. Reference prices belong in their own field. Among the 2,059,692 trading observations, 1,580,789 have an opening price and 2,059,665 have a closing price.

In the [column dictionary](fields.csv), `missing` counts all blanks. The last three columns also give the group, its size and the blank count within that group. An event field applies only on an event date. For example, subscription prices apply to the 99 rights actions.

## Symbols and trading instruments

Use `symbol` and `trading_date` as the daily key. The 891 symbols include ordinary shares, preference shares, funds and rights. One issuer can have several securities trading on the same day.

- On 16 April 2024, the ordinary share `IMAGE` closed at PKR 11.75 on 3,599,000 units. The separately traded right `IMAGER2` closed at PKR 0.96 on 11,987,500 units. Keep these instruments distinct.
- A single security can also trade under different codes over time. On 4 November 2016, TPL Properties appears once under `symbol = 'TPLP'` and `exchange_symbol = 'TPLPL'`. That day's volume is 7,700,000 shares.
- The **Exchange code** option in the explorer selects observations with a printed ticker from 4 November 2013 onward. The 938 printed codes include historical aliases. This is a subset of the same daily data. A blank exchange code means there is no matched printed identifier for that observation.

`printed_name` and `sector_code` follow the report for the date. Leading zeros in sector codes matter. Company abbreviations, market labels and sector codes can change. For a ticker transition, check the dated exchange code, the instrument and the [PSX name-change register](https://www.psx.com.pk/psx/themes/psx/uploads/Change-of-name-information-19-Sep-2025.pdf).

## Opening prices and source readings

Each row keeps the opening price, other source readings and estimates in distinct columns. Select the field that matches your analysis.

| Field | What it measures | Positive-volume dates with a value |
|---|---|---:|
| `open` | Daily opening price | 1,580,789 |
| `archive_open` | Opening from one archive when the daily opening is unavailable | 173,600 |
| `estimated_open` | Single-price, one-unit or statistical estimate | 217,352 |
| `early_median_open` | Model extrapolation for 1998–2001 | 63,265 |
| `reported_open` | A provider field that can represent a reference price | 476,973 |

`reported_open` can overlap the other source fields. For example, on 26 September 2007 HBL had a provider reading of PKR 275.30 and an archive reading of PKR 266.00. The daily opening is blank. The two readings are alternatives. Adding their coverage counts would count the same day twice. Where the exchange reports trading but gives no opening price, the provider value stays in `reported_open`. The `reported_high` field also preserves the provider’s quoted precision when the exchange supplies a more precise high.

On dates with zero recorded volume, `reported_open`, `reported_high` and `reported_low` may contain valuation marks. The main open, high and low stay blank. The `archive_low` field holds a separate reading for AKDSL on 23 September 2016.

When the provider and exchange volumes differ, `exchange_volume` gives the exchange quantity for comparison with `volume`. The 332 differences are all dated 27 October 2021. The two quantities describe the same security and date. Do not add them. `average_page` locates the weighted price in the day's exchange report. The weighted price can differ from the closing price.

## Estimates and conditional terms

The opening estimates use end-of-day information. They cannot establish an execution price available at the opening.

- `estimated_open` covers 217,352 observations. The calculations use a single-price condition, a one-unit trade or a conditional median. The 209 one-unit cases also have estimated highs and lows.
- `early_median_open` covers 63,265 observations during 1998–2001. Treat this period separately because it precedes the training years.
- `open_p10` and `open_p90` are empirical percentiles for the model groups. The groups use the closing position, the preceding close, the price average and the width of the day's range. The training sample covers 2014–2018. The percentiles do not guarantee an interval for a particular day.
- Estimated turnover equals the closing price times quantity. The rolling average and illiquidity measure use this approximation.
- `estimated_upper_limit` and `estimated_lower_limit` use eligible reference prices and the historical schedule. There are 1,686,582 pairs with a positive lower bound from 4 November 2013 onward.
- Conditional actions and returns depend on assumptions about a date, price, subscription or payment term. They occupy the columns beginning with `conditional_`.

## Adjusted prices

Compare observations with the same `symbol`, `segment_start` and `basis_date`. The basis date is the final eligible trade in the segment. The adjustment series begins in November 2013. An interval without a reliable adjustment factor can break the series.

| Basis | Effect |
|---|---|
| Share | Expresses prices and volume in the share units at the end of a segment. Paid rights are excluded from unit changes. |
| Capital | Accounts for capital changes, including the subscription value of rights. |
| Distribution | Also accounts for cash distributions. |

Let P be the pre-event price, M the share multiplier, R the rights ratio, S the subscription price and D the cash per old share. The share price factor is 1 / (M − R). The capital factor is (P + R × S) / (P × M). The distribution factor is (P − D + R × S) / (P × M). With no rights, the subscription contribution R × S is zero. Apply factors for events after the observation through the basis date. This calculation uses subsequent events.

## Returns and indicators

`gross_return` measures the return from the close on `previous_traded_date` to the close on `trading_date`, before fees and taxes. Cash distributions stay in cash. Share changes apply to the holding. Intervals that require paid rights participation are excluded. A value of 0.01 means 1%.

`return_sessions` counts exchange sessions after the purchase date through the sale date. Use 1 for a single session. A suspension can make a trade-to-trade interval much longer.

`return_1` is a change between consecutive quotation closes. Rolling indicators use eligible quotations, including inactive marks. A change in the closing mark without recorded volume can restart a series. The indicator calculation also breaks at missing sessions and unexplained price resets. For consecutive dates with matching reference prices, it follows the transition from LPCL to PAKCEM on 18 August 2015 and from NITG-ETF and UBLP-ETF to NITGETF and UBLPETF on 31 March 2020. Window lengths are observations. Range-based volatility requires the necessary price fields throughout the window.

The daily file can contain a market quotation and technical indicators without an adjustment segment or a holding return. The latter fields require an eligible sequence of corporate actions. Use `return_1` for a consecutive quotation price change and `gross_return` for an eligible holding interval.

## Corporate actions and companies

A corporate action appears on its effective date. The last trade with entitlement and the date of the pre-event price can differ. The latter identifies the price used for adjustment factors.

Company announcements cover 10 April through 30 September 2026. The 1,252 notices include 1,106 financial results. Profit is stated in PKR millions and earnings per share in PKR. Keep consolidated and unconsolidated accounts separate. Values in the annual columns come from the annual statements and may have appeared after the announcement date.

Some issuers have several securities. Match notices to issuers before mapping them to symbols. Meeting dates can lie beyond the quotation window. The first and last quotation dates for a notice show when it appeared in the available reports. Payout timestamps are stored in UTC. Interpret them in Asia/Karachi for local analysis.

## Debt and index contracts

[PSX debt quotations](markets/psx_debt.parquet) covers Treasury bills, Pakistan investment bonds, term finance certificates and other debt securities. Quantities can represent face amounts. Keep reported debt volumes separate from share counts. These daily quotes serve a different purpose from SBP auction results.

[KSE-30 index futures](markets/psx_index_futures.parquet) records daily prices in index points and volume in contracts. `contract_code` includes the contract month. The [PSX futures reports](markets/psx_futures.parquet) measure open interest. Daily turnover and open interest measure different things.

[Other quotations](supplementary/psx_other_quotes.parquet) covers separate listing periods and dates with uncertainty about repeated observations or price units. Confirm the dated identity before using these records in a continuous series.

## Other markets

| Data | Join and interpretation |
|---|---|
| Index levels | Select one provider per time series. Price observations and units of market activity may differ across providers. |
| Index membership | The snapshot date identifies the report. Keep the record ID. An ISIN can occur under more than one code. Index composition statistics cover reports with weights totaling 95% to 105%. |
| KIBOR | Match the observation date, term length and unit. A term spread is the longer-term midpoint less the shorter-term midpoint on the same date. One year equals twelve months. |
| PMEX | Quote ID distinguishes delivery months that can share a contract code and date. |
| PSX futures | Use record ID for a contract observation. The request date identifies the report. |
| Treasury bills | Auction totals and maturity-level results overlap. A combined target can appear against several maturities. |
| Investment bonds | Security reports and tenor reports give distinct values. Their yields differ for 18 records and accepted face values differ for one. Read the tenor columns separately. |
| Economic series | Follow the definition, frequency and unit alongside the series ID. Multiply a value by ten raised to its scale exponent for base units. The bulletin's issue date describes the release. It may differ from the first availability of a figure. |


## Price limits

The [PSX price-limit schedule](calendar/psx_price_limit_schedule.parquet) ([CSV](reference/psx-price-limit-schedule-v1.csv)) covers 17 periods from January 2002 through September 2026. The start is inclusive and the end is exclusive. Rates are fractions. A rate of 0.10 means 10%.

The calculation first rounds the reference to the nearest paisa. For each direction it rounds the percentage move down to a whole paisa and applies the minimum rupee move. The schedule gives indicative bounds. The rules for rights, the first day of trading and special securities can differ. The [illustrated guide](reference/psx-price-limit-guide-v1.pdf) gives a worked example, source links and the assumptions for periods with uncertain rules. Consult the applicable exchange notice when exact rules matter.

Use a left join to keep all 6,984 trading sessions. Exactly 6,124 match a period. The 860 earlier sessions have no scheduled regime. The sample below runs in DuckDB from the extracted folder.

~~~sql
SELECT c.trading_date, s.regime_id, s.up_limit_ratio, s.down_limit_ratio,
       s.min_rise_pkr, s.min_fall_pkr, s.tick_size_pkr
FROM read_parquet('calendar/psx_sessions.parquet') AS c
LEFT JOIN read_parquet('calendar/psx_price_limit_schedule.parquet') AS s
  ON c.trading_date >= s.from_inclusive
 AND c.trading_date < s.to_exclusive
ORDER BY c.trading_date;
~~~
