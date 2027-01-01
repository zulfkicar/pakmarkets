-- Run from the extracted full collection in DuckDB.
CREATE OR REPLACE TEMP VIEW "psx" AS SELECT * FROM read_parquet('psx.parquet');
CREATE OR REPLACE TEMP VIEW "psx_sessions" AS SELECT * FROM read_parquet('calendar/psx_sessions.parquet');
CREATE OR REPLACE TEMP VIEW "psx_announcements" AS SELECT * FROM read_parquet('companies/psx_announcements.parquet');
CREATE OR REPLACE TEMP VIEW "psx_issuer_securities" AS SELECT * FROM read_parquet('companies/psx_issuer_securities.parquet');
CREATE OR REPLACE TEMP VIEW "psx_book_closures" AS SELECT * FROM read_parquet('companies/psx_book_closures.parquet');
CREATE OR REPLACE TEMP VIEW "psx_meetings" AS SELECT * FROM read_parquet('companies/psx_meetings.parquet');
CREATE OR REPLACE TEMP VIEW "psx_entitlements" AS SELECT * FROM read_parquet('companies/psx_entitlements.parquet');
CREATE OR REPLACE TEMP VIEW "psx_listings" AS SELECT * FROM read_parquet('companies/psx_listings.parquet');
CREATE OR REPLACE TEMP VIEW "psx_payouts" AS SELECT * FROM read_parquet('companies/psx_payouts.parquet');
CREATE OR REPLACE TEMP VIEW "psx_other_quotes" AS SELECT * FROM read_parquet('supplementary/psx_other_quotes.parquet');
CREATE OR REPLACE TEMP VIEW "index_levels" AS SELECT * FROM read_parquet('markets/index_levels.parquet');
CREATE OR REPLACE TEMP VIEW "index_members" AS SELECT * FROM read_parquet('markets/index_members.parquet');
CREATE OR REPLACE TEMP VIEW "index_summary" AS SELECT * FROM read_parquet('markets/index_summary.parquet');
CREATE OR REPLACE TEMP VIEW "kibor" AS SELECT * FROM read_parquet('markets/kibor.parquet');
CREATE OR REPLACE TEMP VIEW "pmex" AS SELECT * FROM read_parquet('markets/pmex.parquet');
CREATE OR REPLACE TEMP VIEW "psx_futures" AS SELECT * FROM read_parquet('markets/psx_futures.parquet');
CREATE OR REPLACE TEMP VIEW "psx_index_futures" AS SELECT * FROM read_parquet('markets/psx_index_futures.parquet');
CREATE OR REPLACE TEMP VIEW "psx_debt" AS SELECT * FROM read_parquet('markets/psx_debt.parquet');
CREATE OR REPLACE TEMP VIEW "sbp_bill_auctions" AS SELECT * FROM read_parquet('markets/sbp_bill_auctions.parquet');
CREATE OR REPLACE TEMP VIEW "sbp_bill_tenors" AS SELECT * FROM read_parquet('markets/sbp_bill_tenors.parquet');
CREATE OR REPLACE TEMP VIEW "sbp_bonds" AS SELECT * FROM read_parquet('markets/sbp_bonds.parquet');
CREATE OR REPLACE TEMP VIEW "sbp_macro" AS SELECT * FROM read_parquet('markets/sbp_macro.parquet');
CREATE OR REPLACE TEMP VIEW "sbp_macro_releases" AS SELECT * FROM read_parquet('markets/sbp_macro_releases.parquet');

-- Counts distinguish a security-date from an individual transaction.
SELECT count(*) AS observations, count(DISTINCT symbol) AS symbols,
       countif(volume > 0) AS positive_volume,
       countif(volume = 0) AS zero_volume,
       countif(volume > 0 AND low > 0 AND open BETWEEN low AND high
               AND close BETWEEN low AND high) AS complete_ohlcv
FROM psx;

-- Two securities that trade independently.
SELECT symbol, trading_date, open, high, low, close, volume
FROM psx WHERE symbol IN ('IMAGE','IMAGER2')
AND trading_date = DATE '2024-04-16' ORDER BY symbol;

-- Select the observation type and the interest-rate term.
SELECT observation_date, bid, offer, midpoint
FROM kibor WHERE tenor_quantity = 3 AND tenor_unit = 'month'
ORDER BY observation_date DESC LIMIT 5;

-- Keep returns and market quotations in their native units.
SELECT symbol, trading_date, previous_traded_date, return_sessions, gross_return
FROM psx WHERE symbol = 'HBL' AND return_sessions = 1 AND gross_return IS NOT NULL
ORDER BY trading_date DESC LIMIT 10;
