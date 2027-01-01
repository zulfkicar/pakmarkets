"""Verify the eight V1 exception classes using the calculation inputs.

Usage: python verify_revision.py PakMarkets-V1-inputs
Optional: add --historical path/to/PakMarkets-V1-research.zip
"""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import argparse
import csv
import hashlib
import json
import zipfile

import pandas as pd
import pyarrow.parquet as pq


def require(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def audit(root):
    paths = {r['id']: root / r['path'] for r in json.loads(
        (root / 'catalog.json').read_text(encoding='utf8'))['tables']}

    def csv_rows(name):
        with paths[name].open(encoding='utf-8-sig', newline='') as stream:
            yield from csv.DictReader(stream, strict=True)

    def frame(name, cols=None):
        return pd.read_parquet(paths[name], columns=cols)

    levels = frame('indices.khistocks_daily_levels')
    outside = levels.loc[~levels.include_in_session_series]
    require(len(levels) == 40851 and len(outside) == 4 and
            set(pd.to_datetime(outside.observation_date).dt.strftime('%Y-%m-%d')) == {'2010-10-30'}
            and set(outside.index_code) == {'KSE100', 'KSE30', 'KMI30', 'ALLSHR'}
            and set(outside.calendar_status) == {'closed_weekend'}, 'Saturday index prints')

    ids = {r['symbol']: r for r in csv_rows('core.psx_observed_to_durable_mapping')}
    instruments = {r['symbol'] for r in csv_rows('core.psx_instrument_identifier')}
    coverage = frame('identity.quoted_code_coverage')
    extra = [x for x in ids.values() if x['lookup_basis'] != 'original register']
    dated = coverage.loc[coverage.durable_lookup_status == 'Index only']
    require(len(coverage) == 723 and coverage.symbol.is_unique and
            set(coverage.symbol) <= instruments == set(ids) and
            len(extra) == 65 and all(not x['security_id'] for x in extra) and
            len(dated) == 47 and dated.exact_isin_dates.sum() == 7478 and
            dated.active_isin_dates.sum() == 3286, 'Dated-only identity evidence')
    pairs = list(csv_rows('core.psx_code_isin_evidence'))
    require(len({(x['symbol'], x['isin']) for x in pairs}) == len(pairs) == 813
            and max(x['last_seen'] for x in pairs) == '2026-09-30', 'ISIN coverage')

    ex = {r['event_id']: r for r in csv_rows('prices.action_examples')}
    delayed = {r['symbol']: (r['effective_date'], r['matching_reference_date'])
               for r in ex.values() if r['effective_date'] != r['matching_reference_date']}
    require(len(ex) == 4570 and set(delayed) == {'SARC', 'SCL', 'JKSM', 'UPFL'}
            and delayed['JKSM'] == ('2026-09-29', '2026-09-30'), 'Four confirmation dates')
    quote = frame('core.psx_daily_quotations',
                  ['symbol', 'trading_date', 'reference_price', 'reference_basis', 'volume'])
    ticker_set = set(delayed)
    few = quote.loc[quote.symbol.isin(ticker_set)].copy()
    few['d'] = pd.to_datetime(few.trading_date).dt.strftime('%Y-%m-%d')
    for code, (event, binding) in delayed.items():
        interval = few.loc[(few.symbol == code) & few.d.between(event, binding)].sort_values('d')
        require(interval.d.tolist() == [event, binding] and interval.iloc[0].volume == 0,
                f'{code} binding quotation')
    supplied = quote[quote.reference_basis == 'PSX closing summary']
    require(len(supplied) == 1517 and supplied.reference_price.gt(0).all() and
            pd.to_datetime(supplied.trading_date).between('2013-11-04', '2013-11-08').all(),
            'Transition references')

    late = 0
    edge = []
    final_cases = {}
    for r in csv_rows('core.psx_reset_reconciliation'):
        a, b = Decimal(r['prior_close']), Decimal(r['reference_price'])
        margin = abs(a-b)*200 - a
        if margin == 0:
            edge.append((r['symbol'], r['trading_date']))
        require(margin >= 0 and (margin > 0) == (r['threshold_class'] == 'strictly above 0.5%'),
                'Paisa threshold')
        if r['outcome'] in {'verified_cash_reference_conflict', 'right_reference_change'}:
            key = r['symbol'], r['trading_date']
            require(key not in final_cases and not r['matched_event_id'], 'Ambiguous reset or factor')
            final_cases[key] = (r['outcome'], a, b)
        if r['trading_date'] > '2026-07-24':
            e = ex[r['matched_event_id']]
            require((e['symbol'], e['matching_reference_date']) == (r['symbol'], r['trading_date']),
                    'Reset/event join')
            late += 1
    require(late == 64 and edge == [('RMPL', '2022-08-26')], 'Reset coverage')
    cash = 'verified_cash_reference_conflict'
    require(final_cases == {
        ('ADMM', '2018-10-22'): (cash, Decimal('66'), Decimal('63.60')),
        ('MSOTPS', '2025-11-20'): (cash, Decimal('9.76'), Decimal('9.58')),
        ('JSBLR1', '2023-07-10'): ('right_reference_change', Decimal('4.39'), Decimal('.01')),
    }, 'Three price differences')
    checks = {
        '1423259': ('JSBLR1', '2023-07-07', 'PK0088203069', '4.39', 9000),
        '1424331': ('JSBLR1', '2023-07-10', 'PK0088203069', '0.22', 27939500),
        '243269': ('ADMM', '2018-10-16', 'PK0069501010', '66', 3500),
        '244306': ('ADMM', '2018-10-17', 'PK0069501010', '63.6', 0),
        '2049865': ('MSOTPS', '2025-10-16', 'PK0034202017', '9.76', 0),
        '2051081': ('MSOTPS', '2025-10-17', 'PK0034202017', '9.58', 0),
    }
    pending = set(checks)
    for r in csv_rows('core.psx_index_constituent_observation'):
        if r['record_id'] in checks:
            code, day, isin, price, units = checks[r['record_id']]
            require((r['symbol'], r['snapshot_date'], r['isin']) == (code, day, isin) and
                    Decimal(r['price']) == Decimal(price) and int(r['volume']) == units,
                    'Index evidence for ' + code)
            pending.remove(r['record_id'])
    require(not pending, 'Missing original constituent observations')
    fund = ex['UBLPETF-20200625-cash_dividend']
    require(abs(float(fund['gross_entitlement_return']) - ((11.23 + 0.0655)/11.44-1)) < 1e-13,
            'Cash per unit must be applied exactly once')

    original_difference = unknown = 0
    for batch in pq.ParquetFile(paths['prices.adjusted_history']).iter_batches(columns=[
            'symbol', 'identity_lookup_supported', 'current_lookup_supported',
            'historical_information_certified']):
        data = batch.to_pandas()
        for code, group in data.groupby('symbol', sort=False):
            x = ids[code]
            declared = x['match_supported']
            if x['lookup_basis'] != 'original register' or declared not in ('True', 'False'):
                require(group.current_lookup_supported.isna().all(), 'Spurious current identity')
                unknown += len(group)
            else:
                flag = declared == 'True'
                require(group.current_lookup_supported.notna().all() and
                        group.current_lookup_supported.eq(flag).all(), 'Current lookup discrepancy')
                original_difference += int(group.identity_lookup_supported.ne(flag).sum())
        require(not data.historical_information_certified.any(), 'Historical certification')
    require((original_difference, unknown) == (98023, 14446), 'Legacy and current identity flags')

    by_code = Counter()
    labels = Counter()
    changes = 0
    for r in csv_rows('core.psx_futures_oi_observation'):
        by_code[r['contract_code']] += 1
        if r['contract_code_as_printed'] == 'NETSOL-JU':
            labels[r['contract_code']] += 1
        changes += r['contract_code'] != r['contract_code_as_printed']
    grouped = Counter()
    for r in csv_rows('core.psx_futures_oi_displayed_symbol_reuse'):
        grouped[r['contract_code']] += int(r['observation_count'])
    require(by_code == grouped and by_code.total() == 347306 and changes == 1784 and
            labels == {'NETSOL-JUN': 23, 'NETSOL-JUL': 19}, 'Restored futures history')

    aug, = (r for r in csv_rows('core.psx_index_monthly_coverage')
            if r['year'] == '2022' and int(r['month']) == 8)
    require((aug['first_report_date'], aug['first_member_date'], int(aug['report_dates']),
             int(aug['member_dates'])) == ('2022-08-01', '2022-08-02', 23, 22),
            'August 2022 empty report')

    events = frame('core.sbp_government_auction_event').set_index('event_id')
    obs = frame('core.sbp_government_auction_observation')
    for event, day, reason, number in [
            ('A771', '2017-08-30', 'summary prints issue date', 1),
            ('A397', '2021-12-29', 'summary prints issue date', 1),
            ('A593', '2019-08-07', 'detail date differs from verified auction date', 3)]:
        selected = obs[obs.event_id == event]
        require(str(events.loc[event, 'auction_date'])[:10] == day and
                selected.event_auction_date.astype(str).str[:10].eq(day).all() and
                int((selected.auction_date_status == reason).sum()) == number, 'Auction ' + event)
    require(events.loc['A593', 'conflict_count'] == 1 and
            events.conflict_count.gt(0).sum() == 9, 'Unresolved proceeds conflicts')
    print('Verified all eight exception classes, transition references and UBLPETF cash')


def historical(path):
    with path.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() ==
                '7103dd376edb8df58a026413aadbae360788cb456ac2b2dcc4251ea64c17eda0',
                'The historical ZIP differs from the verified research sample')
    with zipfile.ZipFile(path) as z:
        sums = z.read('SHA256SUMS.txt').decode('utf8').splitlines()
        names = {n for n in z.namelist()}
        require(len(names) == len(z.namelist()) == len(sums)+1, 'Archive inventory')
        for line in sums:
            digest, name = line.split('  ', 1)
            with z.open(name) as stream:
                require(hashlib.file_digest(stream, 'sha256').hexdigest() == digest, name)
            names.remove(name)
        require(names == {'SHA256SUMS.txt'}, 'Missing or unlisted historical files')
        for filename, expected in [('earlier-features',431713), ('all-inferred-returns',518080),
                                   ('inferred-targets',349519), ('psx-daily-weighted-averages',1009221),
                                   ('august-2022-membership-estimates',1001)]:
            with z.open(filename + '.parquet') as f:
                require(pq.read_metadata(f).num_rows == expected, filename)
        with z.open('psx-daily-weighted-averages.parquet') as f:
            rates = pd.read_parquet(f)
        require(not rates.duplicated(['symbol','trading_date']).any() and
                not rates.duplicated(['exchange_symbol','trading_date']).any() and
                rates.comparison.eq('provider unavailable').sum() == 74495 and
                rates.outside_conditional_bounds.sum() == 207, 'Weighted sample')
        with z.open('historical-identifier-candidates.csv') as f:
            leads = pd.read_csv(f)
        with z.open('issue-quotation-evidence.csv') as f:
            prints = pd.read_csv(f)
        require(len(leads) == 5 and not leads.independently_verified_isin.any() and
                leads.quoted_active_days.sum() == 1232 and len(prints) == 544 and
                not prints.duplicated(['symbol', 'trading_date']).any() and
                prints.groupby('symbol').size().to_dict() ==
                leads.set_index('symbol').corroborated_quote_days.to_dict(), 'Instrument evidence')
        with z.open('corrected-trade-comparisons.csv') as f:
            price_changes = pd.read_csv(f)
        require(len(price_changes) == 49 and
                price_changes.loc[price_changes.price_change.isna(), 'symbol'].tolist() == ['POML'] and
                not price_changes.eligible_for_reported_sample.any(), 'Price comparison limits')
        require(not leads.use_as_join_key.any() and leads.cdc_status_as_printed.eq('Closed').all() and
                leads.loc[leads.other_code_dates > 0, 'symbol'].tolist() == ['GHGLR1'] and
                leads.other_code_dates.sum() == 17, 'Historical identifier conflict')
        with z.open('additional-index-prices.csv') as f:
            prices = pd.read_csv(f, dtype={'symbol': str})
        with z.open('index-price-comparisons.csv') as f:
            details = pd.read_csv(f)
        require(len(prices) == 2221 and prices.source_rows.sum() == 3184 and
                prices.symbol.nunique() == prices.index_isin.nunique() == 7 and
                not prices.duplicated(['symbol', 'trading_date']).any() and
                not prices.duplicated(['index_isin', 'trading_date']).any() and
                prices.index_price.gt(0).all() and prices.index_volume.gt(0).all() and
                len(details) == 97 and details.summary_status.eq('different').sum() == 9 and
                prices.direct_disagreement.sum() == 16 and
                (prices.daily_price_check.eq('agrees') |
                 prices.closing_price_volume_check.ne('not sampled')).all(),
                'Constituent prices and their independent comparisons')
    print('Verified separate archive checksums and historical coverage')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--historical', type=Path)
    args = parser.parse_args()
    audit(args.dataset)
    if args.historical:
        historical(args.historical)
