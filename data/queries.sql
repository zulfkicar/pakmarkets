-- Each section is one SELECT. make_tables.py binds the matching V1 source files.
-- The reviewed correction journal has at most one edit per field and quote.
-- table: psx_daily
WITH edits AS (
    SELECT symbol, trading_date::DATE AS trading_date,
           max(corrected_value::DOUBLE) FILTER (field='open') AS open,
           max(corrected_value::DOUBLE) FILTER (field='high') AS high,
           max(corrected_value::DOUBLE) FILTER (field='low') AS low,
           max(corrected_value::DOUBLE) FILTER (field='close') AS close,
           max(corrected_value::DOUBLE) FILTER (field='average_price') AS average_price,
           max(corrected_value::BIGINT) FILTER (field='volume') AS volume
    FROM journal GROUP BY 1,2
), prices AS (
    SELECT q.symbol, q.trading_date::DATE AS trading_date, q.price_basis,
           coalesce(e.open, q.open) AS open, coalesce(e.high, q.high) AS high,
           coalesce(e.low, q.low) AS low, coalesce(e.close, q.close) AS close,
           coalesce(e.volume, q.volume::BIGINT) AS volume,
           coalesce(e.average_price, q.average_price) AS average_price
    FROM quotations q LEFT JOIN edits e USING (symbol, trading_date)
)
SELECT symbol, trading_date,
       CASE WHEN price_basis <> 'placeholder price' THEN nullif(open,0) END AS open,
       CASE WHEN price_basis <> 'placeholder price' AND high>=low THEN nullif(high,0) END AS high,
       CASE WHEN price_basis <> 'placeholder price' AND (low<=high OR high=0) THEN nullif(low,0) END AS low,
       CASE WHEN price_basis <> 'placeholder price' THEN nullif(close,0) END AS close,
       volume,
       CASE WHEN price_basis <> 'placeholder price' AND volume>0 THEN nullif(average_price,0) END AS average_price
FROM prices

-- table: psx_trades
SELECT symbol, trading_date, open, high, low, close, volume
FROM psx_daily
WHERE volume>0 AND low>0 AND open BETWEEN low AND high AND close BETWEEN low AND high

-- table: psx_references
WITH edits AS (
    SELECT symbol, trading_date::DATE AS trading_date, corrected_value::DOUBLE AS price, verification_method
    FROM journal WHERE field='reference_price'
)
SELECT q.symbol, q.trading_date::DATE AS trading_date, coalesce(e.price,q.reference_price) AS reference_price
FROM quotations q LEFT JOIN edits e USING (symbol,trading_date)
WHERE q.reference_basis IN ('reported','PSX closing summary')
  AND e.verification_method IS DISTINCT FROM 'derived untraded reference'
  AND coalesce(e.price,q.reference_price)>0

-- table: psx_adjusted
SELECT symbol, trading_date::DATE AS trading_date, adjustment_segment,
       open_share_adjusted, high_share_adjusted, low_share_adjusted, close_share_adjusted,
       open_capital_adjusted, high_capital_adjusted, low_capital_adjusted, close_capital_adjusted,
       open_distribution_adjusted, high_distribution_adjusted, low_distribution_adjusted,
       close_distribution_adjusted, adjusted_volume
FROM adjusted WHERE retrospective_price_eligible

-- table: psx_returns
SELECT symbol, previous_traded_date::DATE AS previous_traded_date,
       trading_date::DATE AS trading_date, conservative_action_return AS gross_return
FROM adjusted WHERE conservative_action_return IS NOT NULL

-- table: psx_indicators
WITH series AS (
    SELECT * FROM indicators
    WHERE symbol NOT IN (SELECT DISTINCT symbol FROM corrected)
    UNION ALL BY NAME
    SELECT trading_date, symbol, return_1, log_return_1, log_return_5,
           log_return_20, log_return_60, sma_gap_5, sma_gap_20, sma_gap_60,
           ema_gap_ratio, macd, macd_signal_9, rsi_14, stochastic_k_14,
           stochastic_d_3, adx_14, volatility_20, downside_volatility_20, return_skew_60,
           excess_kurtosis_60, drawdown_60, true_range, average_true_range_14, parkinson_volatility_20,
           garman_klass_volatility_20, close_position, estimated_turnover, average_turnover_20, amihud_illiquidity_20,
           zero_volume_share_20, unchanged_share_20, weekday, month FROM corrected
)
SELECT symbol, trading_date::DATE AS trading_date, * EXCLUDE (symbol,trading_date)
FROM series

-- table: psx_actions
SELECT f.symbol, f.effective_date::DATE AS effective_date, f.event_id, d.action_class,
       f.capital_reference::DOUBLE AS capital_reference,
       f.distribution_reference::DOUBLE AS distribution_reference,
       f.capital_factor::DOUBLE AS capital_factor,
       f.distribution_factor::DOUBLE AS distribution_factor,
       f.volume_factor::DOUBLE AS volume_factor
FROM factors f JOIN examples d USING (event_id, symbol, effective_date)

-- table: psx_estimated_limits
SELECT b.symbol, b.trading_date::DATE AS trading_date, b.reference_price,
       b.upper_limit, b.lower_limit, b.up_limit_ratio, b.down_limit_ratio
FROM bands b JOIN psx_references r USING (symbol,trading_date,reference_price)
WHERE b.reference_price BETWEEN b.lower_limit AND b.upper_limit AND b.lower_limit>0

-- table: psx_sessions
SELECT calendar_date::DATE AS trading_date FROM sessions
WHERE closure_status IN ('observed_session','listed_holiday_was_trading_day','session_missing_from_archive')

-- table: psx_listings
SELECT symbol, listing_date::DATE AS listing_date, company_name, category
FROM listings WHERE date_precision='day' AND symbol IS NOT NULL

-- table: psx_payouts
SELECT symbol, announcement_time::TIMESTAMPTZ AS announcement_time, company_name,
       book_closure_start::DATE AS book_closure_start, book_closure_end::DATE AS book_closure_end,
       payout, sector
FROM payouts

-- table: index_levels_khistocks
WITH unique_rows AS (
    SELECT DISTINCT index_code, observation_date::DATE AS observation_date, index_name,
           open, high, low, close, turnover, market_cap, traded_value FROM khistocks
    WHERE include_in_session_series
), unambiguous AS (
    SELECT * FROM unique_rows QUALIFY count(*) OVER (PARTITION BY index_code, observation_date)=1
)
SELECT index_code, observation_date, index_name, nullif(open,0) AS open,
       CASE WHEN close BETWEEN low AND high THEN high END AS high,
       CASE WHEN close BETWEEN low AND high THEN low END AS low,
       close, turnover, market_cap, traded_value
FROM unambiguous WHERE close>0

-- table: index_levels_scs
WITH unique_rows AS (
    SELECT DISTINCT index_code, observation_date::DATE AS observation_date, index_name,
           open, high, low, close, activity, change_points, change_percent FROM scs
), unambiguous AS (
    SELECT * FROM unique_rows QUALIFY count(*) OVER (PARTITION BY index_code, observation_date)=1
)
SELECT index_code, observation_date, index_name, nullif(open,0) AS open,
       CASE WHEN close BETWEEN low AND high THEN high END AS high,
       CASE WHEN close BETWEEN low AND high THEN low END AS low,
       close, activity, change_points
FROM unambiguous WHERE close>0

-- table: index_members
SELECT record_id::INTEGER AS record_id, snapshot_date::DATE AS snapshot_date,
       index_name,
       CASE WHEN regexp_full_match(upper(isin),'[A-Z]{2}[A-Z0-9]{9}[0-9]') THEN upper(isin) END AS isin,
       symbol, company_name, nullif(price::DOUBLE,0) AS price,
       CASE WHEN index_weight_percent::DOUBLE BETWEEN 0 AND 100
            THEN index_weight_percent::DOUBLE END AS index_weight_percent,
       free_float_shares::BIGINT AS free_float_shares, free_float_market_cap::DOUBLE AS free_float_market_cap,
       ordinary_shares::BIGINT AS ordinary_shares, ordinary_shares_market_cap::DOUBLE AS ordinary_shares_market_cap,
       volume::BIGINT AS volume
FROM members

-- table: index_summary
SELECT index_name, snapshot_date::DATE AS snapshot_date, constituent_count::INTEGER AS constituent_count,
       total_weight_percent, weight_concentration, effective_members, largest_weight_percent,
       top_five_weight_percent, total_free_float_value
FROM index_stats WHERE sheet_status='OBSERVED' AND total_weight_percent BETWEEN 95 AND 105

-- table: psx_futures
SELECT record_id::INTEGER AS record_id, request_date::DATE AS request_date, contract_code,
       category, open_interest_contracts::BIGINT AS open_interest_contracts,
       open_interest_volume::BIGINT AS open_interest_volume,
       open_interest_value::BIGINT AS open_interest_value, free_float_volume::BIGINT AS free_float_volume,
       free_float_percent::DOUBLE AS free_float_percent
FROM futures

-- table: psx_futures_indicators
SELECT record_id, request_date, contract_code, log_contracts, contract_change,
       contract_change_ratio, log_volume, log_value, volume_per_contract, contract_rank
FROM futures_features

-- table: pmex_daily
SELECT quote_id, posted_date, contract_code,
       CASE WHEN no_trade AND open=0 THEN NULL ELSE open END AS open,
       CASE WHEN no_trade AND high=0 THEN NULL ELSE high END AS high,
       CASE WHEN no_trade AND low=0 THEN NULL ELSE low END AS low,
       CASE WHEN no_trade AND close=0 THEN NULL ELSE close END AS close,
       traded_volume, settlement_price, conversion_rate FROM commodities

-- table: pmex_indicators
SELECT quote_id, posted_date, contract_code, log_return_1, log_return_5, log_return_20,
       volatility_20, true_range, average_true_range_14, close_position, log_volume,
       no_trade_share_20, settlement_gap_ratio
FROM commodity_features

-- table: kibor
SELECT observation_date, tenor_quantity, tenor_unit, bid, offer, midpoint, bid_offer_spread
FROM rates JOIN rate_features USING (observation_date,report_number,tenor_quantity,tenor_unit)
WHERE report_number=1 AND offer>=bid AND bid>0

-- table: kibor_spreads
WITH legs AS (
    SELECT observation_date,
           max(midpoint) FILTER (tenor_quantity=1 AND tenor_unit='week') AS w1,
           max(midpoint) FILTER (tenor_quantity=1 AND tenor_unit='month') AS m1,
           max(midpoint) FILTER (tenor_quantity=3 AND tenor_unit='month') AS m3,
           max(midpoint) FILTER ((tenor_quantity=12 AND tenor_unit='month') OR
                                 (tenor_quantity=1 AND tenor_unit='year')) AS m12
    FROM kibor GROUP BY 1
)
SELECT observation_date, m12-m1 AS spread_12m_1m, m3-w1 AS spread_3m_1w FROM legs

-- table: sbp_bill_auctions
SELECT observation_id, event_id, event_auction_date AS auction_date, auction_number,
       proceeds_pkr_m, weighted_average_yield_1_month, weighted_average_yield_3_month,
       weighted_average_yield_6_month, weighted_average_yield_12_month
FROM auctions
WHERE event_auction_date IS NOT NULL AND record_type='auction_summary'
  AND instrument='market_treasury_bill'

-- table: sbp_bill_tenors
SELECT observation_id, event_id, event_auction_date AS auction_date, auction_number,
       isin, issue_date::DATE AS issue_date, settlement_date::DATE AS settlement_date,
       maturity_date::DATE AS maturity_date, term_label, cutoff_price, cutoff_yield,
       weighted_average_yield, noncompetitive_price, offered_competitive_face_pkr_m,
       offered_competitive_proceeds_pkr_m, offered_noncompetitive_face_pkr_m,
       accepted_competitive_face_pkr_m, accepted_competitive_proceeds_pkr_m,
       accepted_noncompetitive_face_pkr_m, accepted_noncompetitive_proceeds_pkr_m,
       target_pkr_m, target_scope
FROM auctions
WHERE event_auction_date IS NOT NULL AND record_type='auction_tenor'
  AND instrument='market_treasury_bill'

-- table: sbp_bond_securities
SELECT observation_id, event_id, event_auction_date AS auction_date, isin,
       issue_date::DATE AS issue_date, settlement_date::DATE AS settlement_date,
       maturity_date::DATE AS maturity_date, tenor_months, auction_type, coupon_structure,
       coupon_rate, cutoff_price, cutoff_yield, weighted_average_yield,
       offered_competitive_face_pkr_m, offered_competitive_proceeds_pkr_m, target_pkr_m,
       accepted_competitive_face_pkr_m, accepted_competitive_proceeds_pkr_m,
       accepted_noncompetitive_face_pkr_m, accepted_noncompetitive_proceeds_pkr_m,
       short_sale_accepted_face_pkr_m, short_sale_accepted_proceeds_pkr_m,
       total_accepted_face_pkr_m, total_accepted_proceeds_pkr_m
FROM auctions
WHERE event_auction_date IS NOT NULL AND record_type='auction_security'
  AND instrument='pakistan_investment_bond'

-- table: sbp_bond_tenors
SELECT observation_id, event_id, event_auction_date AS auction_date,
       auction_settlement_date::DATE AS settlement_date, tenor_months, coupon_structure,
       coupon_rate, weighted_average_yield, accepted_face_pkr_m
FROM auctions
WHERE event_auction_date IS NOT NULL AND record_type='auction_tenor'
  AND instrument='pakistan_investment_bond'

-- table: sbp_macro
SELECT series_row_id, series_id, definition_id, period_start, period_end_exclusive,
       frequency, unit, scale_exponent, value FROM macro

-- table: sbp_macro_indicators
SELECT series_row_id, series_id, definition_id, period_start, period_end_exclusive,
       days_since_previous, value_change, change_ratio, z_score_12, standard_deviation_12
FROM macro_features

-- table: sbp_macro_releases
SELECT series_id, period_start, period_end_exclusive, issue_date, unit,
       scale_exponent, value::DECIMAL(38,12) AS value, previous_value::DECIMAL(38,12) AS previous_value
FROM bulletins
