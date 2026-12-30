-- V1 retrospective sensitivity views. Use SET VARIABLE dataset_dir before loading.
-- Do not merge future labels into model inputs. A reference obtained from a quotation
-- does not establish point-in-time identity, a trade or a dividend.
create or replace temp view pm_calendar as select * from read_csv(getvariable('dataset_dir') || '/tables/core.psx_session_calendar.csv',all_varchar=true,header=true,nullstr='',delim=',',quote='"',escape='"');
create or replace temp view pm_quotes as select * from read_parquet(getvariable('dataset_dir') || '/tables/core.psx_daily_quotations.parquet');
create or replace temp view pm_constituents as select * from read_csv(getvariable('dataset_dir') || '/tables/core.psx_index_constituent_observation.csv',all_varchar=true,header=true,nullstr='',delim=',',quote='"',escape='"');
create or replace temp view pm_history as select * from read_parquet(getvariable('dataset_dir') || '/tables/prices.adjusted_history.parquet');
create or replace temp view pm_features as select * from read_parquet(getvariable('dataset_dir') || '/tables/strict.psx_raw_feature_v1.parquet');
-- Optional screens, using only the public V1 tables. These views do not redefine V1 eligibility.
-- Use a 21-session span for a 20-session log return. All sessions must be present, even those with no trade.
create or replace temp view pm_reference_windows as
with sessions as (
  select calendar_date::date d,row_number() over(order by calendar_date::date) seq
  from pm_calendar where closure_status in ('observed_session','listed_holiday_was_trading_day','session_missing_from_archive')
), tagged as (
  select q.symbol,s.d,seq,q.volume,q.close,q.reference_price,q.reference_basis,q.price_basis,
    q.close>0 and q.price_basis in ('reported','high and low filled with close') as usable_quote,
    q.reference_price>0 and q.reference_basis in ('reported','inferred from open','inferred from unchanged close') as has_reference,
    q.reference_price>0 and q.reference_basis='reported' as direct_reference,
    f.return_1, f.log_return_20, f.volatility_20, f.sma_gap_20, f.average_turnover_20, f.log_return_60
  from pm_quotes q join sessions s on q.trading_date=s.d
  join pm_features f using(symbol,trading_date)
), measured as (
  select *,seq-lag(seq,20) over w=20 as contiguous21,
    seq-lag(seq,60) over w=60 as contiguous61,
    countif(usable_quote) over s21 as prices21,
    countif(usable_quote and has_reference) over s21 as refs21,
    countif(usable_quote and direct_reference) over s21 as reports21,
    countif(usable_quote and has_reference) over s61 as refs61,
    countif(volume>0) over s21 as active21
  from tagged
  window w as (partition by symbol order by d), s21 as (partition by symbol order by d rows between 20 preceding and current row),
    s61 as (partition by symbol order by d rows between 60 preceding and current row)
)
select symbol,d as trading_date,volume,close,reference_basis,price_basis,return_1,log_return_20,volatility_20,sma_gap_20,average_turnover_20,log_return_60,active21,
 case when not coalesce(contiguous21,false) or prices21<21 or log_return_20 is null then 'excluded'
      when reports21=21 then 'all reported'
      when refs21=21 then 'includes inferred'
      else 'price-only' end as basis20,
 coalesce(contiguous61 and refs61=61 and log_return_60 is not null,false) as complete_references60
from measured;

-- All five inputs use finite windows. This avoids certifying an unbounded recursive seed.
-- Require an active final quote. V1's default restart decisions still apply.
create or replace temp view pm_earlier_20 as
select symbol,trading_date,return_1,log_return_20,volatility_20,sma_gap_20,average_turnover_20,active21,basis20
from pm_reference_windows
where trading_date between date '2005-05-06' and date '2013-11-01'
and volume>0 and price_basis='reported' and basis20='includes inferred'
and return_1 is not null and log_return_20 is not null and volatility_20 is not null
and sma_gap_20 is not null and average_turnover_20 is not null;

-- For a sensitivity comparison only. No inferred interval enters the reported-reference sample.
create or replace temp view pm_return_tiers as
select symbol,previous_traded_date::date start_date,trading_date::date end_date,
       date_diff('day',previous_traded_date::date,trading_date::date) elapsed_days,
       gross_return,conservative_action_return,gross_return_eligible,benchmark_gross_return_eligible,return_status,
       case when conservative_action_return is not null then 'reported, notice screen passed'
            when gross_return_eligible then 'reported, open notice'
            when return_status='GROSS_PRICE_RETURN_INFERRED_REFERENCE' then 'inferred, retrospective only'
            else 'unsupported' end as tier
from pm_history where gross_return is not null;

-- Sensitivity only. A label is joined at the next scheduled trading session and must start on the input date.
-- Neither an early corporate-action certification nor an assurance of investability is implied.
create or replace temp view pm_earlier_next_session as
with cal as (
  select calendar_date::date d,lead(calendar_date::date) over(order by calendar_date) nxt
  from pm_calendar where closure_status in ('observed_session','listed_holiday_was_trading_day','session_missing_from_archive')
)
select t.*,s.nxt as target_date,h.gross_return as next_inferred_price_return,
       h.identity_lookup_supported as legacy_lookup_at_target,h.shared_isin_history,
       h.gross_return_eligible as eligible_for_reported_sample
from pm_earlier_20 t join cal s on t.trading_date=s.d
join pm_history h on t.symbol=h.symbol and s.d=h.previous_traded_date::date and s.nxt=h.trading_date::date
where h.return_status='GROSS_PRICE_RETURN_INFERRED_REFERENCE' and h.gross_return is not null;

create or replace temp view pm_inferred_returns as
select symbol,start_date,end_date,elapsed_days,gross_return as inferred_price_return,
       gross_return_eligible as eligible_for_reported_sample
from pm_return_tiers where tier='inferred, retrospective only';

-- One-off historical sensitivity check. The later observation makes this unsuitable for a contemporaneous universe.
-- PSX/N-731 identifies the 2 August name change. No values for market cap, volume, float or weights are imputed.
create or replace temp view pm_august_membership_review as
with a as (select index_name,upper(isin) isin,symbol from pm_constituents where snapshot_date::date=date '2022-07-29'),
     b as (select index_name,upper(isin) isin,symbol from pm_constituents where snapshot_date::date=date '2022-08-02')
select date '2022-08-01' as missing_date,coalesce(a.index_name,b.index_name) index_name,coalesce(a.isin,b.isin) isin,
       a.symbol as prior_symbol, b.symbol as following_symbol,
       case when a.symbol=b.symbol or (a.symbol='BIPLS' and b.symbol='AKDSL' and a.isin='PK0090801017') then a.symbol end as possible_symbol,
       case when a.symbol=b.symbol then 'same on both sides'
            when a.symbol='BIPLS' and b.symbol='AKDSL' and a.isin='PK0090801017' then 'symbol change on 2 August'
            else 'review' end as status,
       false as observed_on_date, true as uses_future_evidence
from a full join b using(index_name,isin);

-- Index observations outside the quote panel. Keep the original observations separate.
CREATE OR REPLACE TEMP VIEW pm_index_prices_outside_quotes AS
WITH links AS (
  SELECT i.symbol, m.security_id, upper(i.isin) AS isin
  FROM read_csv(getvariable('dataset_dir') || '/tables/core.psx_instrument_identifier.csv',
               header=true, all_varchar=true) i
  JOIN read_csv(getvariable('dataset_dir') || '/tables/core.psx_observed_to_durable_mapping.csv',
               header=true, all_varchar=true) m USING(symbol)
  WHERE i.isin IS NOT NULL AND m.match_supported='True' AND m.security_id IS NOT NULL
), quoted AS (
  SELECT DISTINCT m.security_id
  FROM read_csv(getvariable('dataset_dir') || '/tables/core.psx_observed_to_durable_mapping.csv',
               header=true, all_varchar=true) m SEMI JOIN pm_quotes q USING(symbol)
  WHERE m.security_id IS NOT NULL
), observations AS (
  SELECT snapshot_date::date AS trading_date, symbol, upper(isin) AS isin, index_name, company_name,
         record_id::bigint AS record_id, price::decimal(22,8) AS index_price, volume::decimal(24,4) AS index_volume
  FROM pm_constituents
  SEMI JOIN pm_calendar ON snapshot_date = calendar_date
   AND closure_status IN ('observed_session','listed_holiday_was_trading_day')
), unambiguous AS (
  SELECT trading_date, symbol, min(isin) AS isin, min(index_price) AS index_price,
         min(index_volume)::bigint AS index_volume, min(record_id) AS example_record_id, count(*) AS source_rows
  FROM observations
  GROUP BY trading_date,symbol
  HAVING count(*)=count(isin) AND count(DISTINCT isin)=1 AND count(index_price)=count(*)
     AND count(index_volume)=count(*) AND min(index_price)>0 AND min(index_volume)>0
     AND min(index_volume)=floor(min(index_volume)) AND min(index_price)=max(index_price)
     AND min(index_volume)=max(index_volume)
)
SELECT i.symbol, i.trading_date, i.isin AS index_isin, l.security_id, o.company_name,
       i.index_price, i.index_volume, i.example_record_id, i.source_rows
FROM unambiguous i JOIN links l USING(symbol,isin)
JOIN observations o ON o.record_id=i.example_record_id
ANTI JOIN quoted q ON q.security_id=l.security_id
ANTI JOIN pm_quotes p ON p.symbol=i.symbol
ANTI JOIN observations u ON u.trading_date=i.trading_date AND u.isin=i.isin AND u.symbol<>i.symbol;
