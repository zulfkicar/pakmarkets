"""Check the counts and examples in the methods guide against the downloaded tables.

The script also runs the published calculation code on a few stock codes and
compares the results with the tables. It needs pandas, NumPy and PyArrow.
"""
import csv
import json
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pcsv
import pyarrow.parquet as pq

pa.set_cpu_count(1)
pa.set_io_thread_count(1)
root = Path(sys.argv[1] if len(sys.argv) > 1 else 'dataset')
catalog = json.loads((root / 'catalog.json').read_text(encoding='utf8'))['tables']
tables = {t['id']: root / t['path'] for t in catalog}

def check(label, actual, expected):
    if actual != expected:
        raise ValueError(f'{label} expected {expected}, got {actual}')
    print(label, actual)

def batches(table, cols):
    return pq.ParquetFile(tables[table]).iter_batches(columns=cols.split(), use_threads=False)

def rows(table):
    with tables[table].open(encoding='utf-8-sig', newline='') as src:
        yield from csv.DictReader(src)

def values(table, field):
    if tables[table].suffix == '.csv':
        return Counter(r[field] for r in rows(table))
    found = Counter()
    for batch in batches(table, field):
        found.update({v['values']: v['counts'] for v in batch[0].value_counts().to_pylist()})
    return found

def count(mask):
    return pc.sum(pc.fill_null(mask, False)).as_py()

def check_files():
    import hashlib
    manifest = json.loads(Path(__file__).with_name('downloads.json').read_text(encoding='utf8'))
    guide, = [item['members'] for item in manifest if item['name'] == 'field-guide.zip']
    for name, expected in guide.items():
        with (root / name).open('rb') as stream:
            check('Matching guide file ' + name, hashlib.file_digest(stream, 'sha256').hexdigest() == expected, True)
    expected_files = {item['id']: (item['path'], item['content_sha256']) for item in manifest if 'id' in item}
    check('Catalogue matches the download manifest',
          {t['id']: (t['path'], t['sha256']) for t in catalog} == expected_files, True)
    totals = Counter()
    for t in catalog:
        with tables[t['id']].open('rb') as f:
            check('Digest ' + t['id'], hashlib.file_digest(f, 'sha256').hexdigest() == t['sha256'], True)
        if tables[t['id']].suffix == '.parquet':
            meta = pq.ParquetFile(tables[t['id']])
            found = meta.metadata.num_rows, meta.schema_arrow.names
        elif tables[t['id']].suffix == '.csv':
            parsing = pcsv.ParseOptions(newlines_in_values=True)
            with pcsv.open_csv(tables[t['id']], parse_options=parsing, convert_options=pcsv.ConvertOptions(
                    column_types=dict.fromkeys(t['cols'], pa.string()))) as reader:
                found = sum(b.num_rows for b in reader), reader.schema.names
        else:
            with tables[t['id']].open(encoding='utf8') as f:
                found = sum(1 for _ in f), t['cols']
        if found != (t['rows'], t['cols']):
            raise ValueError(f"{t['id']} differs from the catalogue")
        totals.update(tables=1, rows=found[0], columns=len(found[1]))
    check('Release', dict(totals), dict(tables=75, rows=37491943, columns=854))
    with (root / 'fields.csv').open(encoding='utf8', newline='') as f:
        fields = [(r['table_id'], r['column']) for r in csv.DictReader(f)]
    check('Field guide lists each column once, in order', fields == [(t['id'], c) for t in catalog for c in t['cols']], True)

def check_labels():
    """Labels that show how a value was found."""
    for table, field, expected in [
        ('core.psx_daily_quotations', 'price_basis', {
            'reported': 2095753, 'high and low filled with close': 1478844, 'placeholder price': 35271,
            'stale no-trade quote': 90, 'exchange trade differs': 25,
            'no close reported': 12547, 'placeholder replaced with PSX close': 6562, 'close taken from open': 126,
            'wrong price replaced with PSX close': 7, 'close confirmed by next reference price': 3}),
        ('core.psx_daily_quotations', 'reference_basis', {
            'reported': 1776611, 'not available': 799261, 'inferred from open': 605641,
            'PSX closing summary': 1517,
            'inferred from unchanged close': 446198}),
        ('prices.adjusted_history', 'return_status', {
            'GROSS_PRICE_RETURN': 1079085, 'SOURCE_REFERENCE_UNAVAILABLE': 558982,
            'EXCHANGE_REFERENCE_OUTSIDE_RETURN_SCREEN': 1392,
            'GROSS_PRICE_RETURN_INFERRED_REFERENCE': 518080, 'NO_TRADE_PRICE_CARRIED': 513882,
            'GROSS_ENTITLEMENT_RETURN': 4375, 'UNRESOLVED_ACTION_BOUNDARY': 4059,
            'RIGHTS_OR_SOURCE_BASIS_POLICY_REQUIRED': 179, 'NO_PREVIOUS_TRADED_PRICE': 113,
            'GROSS_ENTITLEMENT_CHAIN_RETURN': 2}),
        ('prices.event_factors', 'evidence_grade', {
            'cash per unit confirmed by fund accounts': 1, 'printed terms': 2875, 'notice and quotation checked': 1265, 'payout column, amount chosen to fit': 166,
            'issuer proposal and exchange rate, date under review': 1,
            'printed terms read from a scan': 147, 'printed terms, subscription at par assumed': 70,
            'printed terms, one of several versions': 25, 'payout column, individual review': 13,
            'individual review': 7}),
        ('core.psx_reset_reconciliation', 'outcome', {
            'certificate_price_comparison': 3,
            'delayed_entitlement_match': 53,
            'delayed_multiple_entitlements': 4,
            'delisting_price_match': 4,
            'entitlement_reset': 4615,
            'fund_conversion': 2,
            'holder_specific_payout': 5,
            'new_listing_boundary': 1,
            'printed_payout_comparison': 8,
            'verified_cash_reference_conflict': 2,
            'right_reference_change': 1,
            'reference_raised': 38,
            'repeated_earlier_reference': 3,
            'right_opening_after_halt': 1,
            'unchanged_reference_after_no_trade': 19,
            'verified_stale_no_trade_quote': 60,
            'verified_trade_correction': 26}),
        ('core.psx_session_calendar', 'closure_status', {
            'observed_session': 6973, 'closed_weekend': 2926, 'closed_no_session_found': 305,
            'annual_schedule_confirmed_by_strict_notice': 58, 'strict_notice_no_annual_calendar_source': 24,
            'strict_notice_outside_same_date_annual_schedule': 23, 'listed_holiday_was_trading_day': 7,
            'session_missing_from_archive': 4}),
        ('core.sbp_government_auction_observation', 'bid_outcome', {
            'accepted': 2417, 'bids rejected': 312, 'no bids received': 253, None: 400}),
        ('core.psx_observed_to_durable_mapping', 'match_supported', {
            'True': 663, 'False': 308, 'Not applicable': 3467}),
    ]:
        check(f'{table} {field}', dict(values(table, field)), expected)

def check_equities():
    totals = Counter()
    codes = set()
    luck = {}
    columns = 'symbol trading_date open high low close volume'
    for batch in batches('core.psx_daily_quotations', columns):
        code, day, o, h, l, c, volume = batch.columns
        codes.update(pc.unique(code).to_pylist())
        positive = pc.fill_null(pc.greater(pc.min_element_wise(o, h, l, c, skip_nulls=False), 0), False)
        inside = pc.and_(pc.greater_equal(h, pc.max_element_wise(o, c)), pc.less_equal(l, pc.min_element_wise(o, c)))
        valid = pc.and_(positive, pc.fill_null(inside, False))
        traded = pc.and_(valid, pc.fill_null(pc.greater(volume, 0), False))
        totals['unusable'] += batch.num_rows - count(positive)
        totals['inconsistent'] += count(positive) - count(valid)
        totals['quoted'] += count(valid) - count(traded)
        totals['traded'] += count(traded)
        mask = pc.equal(code, 'LUCK')
        for d, price, vol in zip(*(pc.filter(x, mask).to_pylist() for x in (day, c, volume))):
            if '2025-04-18' <= str(d)[:10] <= '2025-04-28':
                luck[str(d)[:10]] = (price, vol)
    check('Stock codes', len(codes), 723)
    check('Quote checks', dict(totals), dict(unusable=20810, inconsistent=363033, quoted=1541866, traded=1703519))
    start = luck['2025-04-18'][0]
    end = luck['2025-04-28'][0]
    check('Days with an unchanged price and zero volume', sum(item == (start, 0) for item in luck.values()), 5)
    check('Raw change (%)', round(100 * (end / start - 1), 2), -79.51)
    check('Change for the same holding (%)', round(100 * (5 * end / start - 1), 2), 2.45)
    with tables['corrections.psx_source_corrections'].open(encoding='utf-8-sig') as f:
        journal = [v for v in csv.DictReader(f) if v['symbol']=='ORM' and v['trading_date']=='2024-05-14']
    check('ORM reviewed fields', len({r['field'] for r in journal}), 6)
    check('Rows in the adjusted price history', pq.ParquetFile(tables['prices.adjusted_history']).metadata.num_rows, 2680149)

def check_kibor():
    key = 'observation_date report_number'
    docs = {}
    for batch in batches('core.sbp_kibor_document', key + ' rate_row_count'):
        for row in zip(*(col.to_pylist() for col in batch.columns)):
            if row[:-1] in docs:
                raise ValueError('Repeated fixing document')
            docs[row[:-1]] = row[-1]
    rates = Counter()
    terms = set()
    for batch in batches('core.sbp_kibor_fixing', key + ' tenor_quantity tenor_unit'):
        for row in zip(*(col.to_pylist() for col in batch.columns)):
            rates[row[:2]] += 1
            terms.add(row)
    check('KIBOR reports', len(docs), 5372)
    check('Distinct report dates', len({d for d,n in docs}), 5364)
    check('Distinct report and term combinations', len(terms), 45126)
    check('Duplicate keys without the report number', len(terms)-len({(d,q,u) for d,n,q,u in terms}), 66)
    check('Fixing rows', sum(rates.values()), 45126)
    check('Mismatched document counts', sum(docs.get(k)!=rates.get(k) for k in set(docs) | set(rates)), 0)

def check_pmex():
    missing = stated = 0
    unknown = Counter()
    for batch in batches('core.pmex_source_post_date_eod', 'traded_volume no_trade posted_date'):
        volume, flag, day = batch.columns
        missing += volume.null_count
        stated += count(pc.and_(pc.is_null(volume), pc.is_valid(flag)))
        for d, v in zip(*(x.filter(pc.and_(pc.is_valid(volume), pc.is_null(flag))).to_pylist() for x in (day, volume))):
            unknown[v == 0 and d > date(2020, 10, 24)] += 1
    check('Missing PMEX volumes', missing, 47)
    check('Rows with a trading status but no volume', stated, 0)
    check('Zero volumes after 24 October 2020 with an unknown trading status', dict(unknown), {True: 24199})

def check_index_links(issues, members):
    """A right and its parent can share an ISIN on the same index date."""
    for issue in issues:
        for key, prefix in [('record_id', ''), ('other_record_id', 'related_')]:
            member = members.get(issue[key])
            if not member or any(member[field] != issue[prefix + field] for field in ('symbol', 'isin')):
                raise ValueError(f"Index instrument does not match record {issue[key]}")
            if (member['snapshot_date'], member['index_name']) != (issue['snapshot_date'], issue['index_name']):
                raise ValueError(f"Wrong index or date for record {issue[key]}")


def check_reference():
    links = list(rows('core.psx_observed_to_durable_mapping'))
    supported = [r['security_id'] for r in links if r['security_id']]
    check('Supported stock codes', len(supported), 663)
    check('Distinct securities', len(set(supported)), 623)
    check('PMEX groups with conflicting closes',
          values('extension.pmex_field_agreement', 'close_agreement')['DISAGREEMENT'], 61204)
    check('KIBOR reports without rates', sum(values('core.sbp_kibor_unresolved_document', 'reason').values()), 3)
    check('Quotes excluded by the stricter window check',
          values('extension.history_screen_coverage', 'window_eligible')[False], 1852617)
    group_sizes = {}
    for b in batches('actions.evidence_clusters','group_id report_count'):
        group_sizes.update(zip(b[0].to_pylist(), b[1].to_pylist()))
    check('Groups of similar reports', len(group_sizes), 359)
    members = values('actions.cluster_membership', 'group_id')
    check('Group counts match', dict(members) == group_sizes, True)
    ricl = [*range(114733, 114738), 183217]
    notices = set()
    reports = {}
    for r in rows('core.psx_corporate_action_observation'):
        key = int(r['action_id'])
        notices.add(key)
        if key in ricl:
            reports[key] = (r['ex_date'], r['terms'], r['date_basis'])
    check('Reliance Insurance notices', reports == dict.fromkeys(
        ricl, ('2025-05-06', '51% (B )', 'corrected from later sheets')), True)
    terms = {}
    for batch in batches('research.actions', 'action_id ex_date reported_terms'):
        for r in batch.to_pylist():
            if r['action_id'] in ricl:
                terms[r['action_id']] = (r['ex_date'], r['reported_terms'])
    check('Reliance Insurance printed terms', terms == {
        i: ('2025-05-06', '51% (B )' if i == 183217 else '51% (B ) 06-May-3035') for i in ricl}, True)
    dates = {int(r['action_id']): r['ex_date'] for r in rows('core.psx_action_factor_eligibility')
             if int(r['action_id']) in ricl}
    check('Reliance Insurance bonus check dates', dates == dict.fromkeys(ricl, '2025-05-06'), True)
    check('Distinct action reports', len(notices), 190046)
    check('Reports match the terms table', set(values('research.actions','action_id')) == notices, True)
    check('Unknown group members', len(set(values('actions.cluster_membership','action_id')) - notices), 0)
    check('Reports match the bonus test',
          {int(r['action_id']) for r in rows('core.psx_action_factor_eligibility')} == notices, True)
    for kind,market,expected in [('futures_oi_duplicate_row','futures_oi_observation',1172),
                                 ('index_duplicate_conflict','index_constituent_observation',21)]:
        issues = list(rows('core.psx_'+kind))
        check(kind, len(issues), expected)
        wanted = {r[k] for r in issues for k in ('record_id','other_record_id')}
        records = {}
        for r in rows('core.psx_'+market):
            if r['record_id'] in wanted:
                if r['record_id'] in records:
                    raise ValueError('Duplicate record ID in ' + market)
                records[r['record_id']] = r
        if kind == 'index_duplicate_conflict':
            check_index_links(issues, records)
        dates = {k: r.get('request_date', r.get('snapshot_date')) for k, r in records.items()}
        check('Records on the wrong date', sum(dates.get(r[k]) != r.get('request_date', r.get('snapshot_date'))
              for r in issues for k in ('record_id','other_record_id')), 0)

def check_public_orm():
    import numpy as np
    import pandas as pd
    from src.pakmarkets.source_corrections import apply_public_corrections
    keys=['symbol','trading_date']
    def subset(name):
        return pd.read_parquet(tables[name],filters=[('symbol','=','ORM')])
    q=subset('core.psx_daily_quotations')
    journal=pd.read_csv(tables['corrections.psx_source_corrections'], dtype={'symbol':str})
    journal=journal[(journal.symbol=='ORM') & (journal.trading_date=='2024-05-14')]
    fixed=apply_public_corrections(q,journal)
    numeric=['open','high','low','close','volume','reference_price','average_price']
    check('Applied ORM values',int((fixed[numeric].fillna(-1)!=q[numeric].fillna(-1)).sum().sum()),6)
    check('Corrected ORM price label',fixed.loc[fixed.trading_date.eq(pd.Timestamp('2024-05-14')),'price_basis'].item(),'PSX corrected quote')
    y=subset('corrections.psx_corrected_features').set_index(keys).sort_index()
    frames=[subset(t).set_index(keys).sort_index() for t in
            ['strict.psx_raw_feature_v1','extension.psx_close_input_features','extension.psx_close_indicators']]
    check('Unique ORM keys',all(f.index.is_unique for f in [y,*frames]),True)
    check('ORM keys',all(f.index.equals(y.index) for f in frames),True)
    x=pd.concat(frames,axis=1)[y.columns]
    check('ORM cells',x.size,94342)
    for tol,expected in [(0,(1255,103)),(1e-10,(1255,103))]:
        changed=~np.isclose(x.astype(float),y.astype(float),atol=tol,rtol=tol,equal_nan=True)
        check(f'ORM changes at {tol}',(int(changed.sum()),int(changed.any(axis=1).sum())),expected)

def check_adjustments():
    import pandas as pd
    a=pd.read_csv(tables['core.psx_corporate_action_observation'],keep_default_na=False,dtype=str).set_index('action_id')
    b=pd.read_parquet(tables['research.actions'],columns=['action_id','action_type','original_action_type','symbol','reviewed_symbol'])
    b=b.set_index(b.action_id.astype(str))
    c=pd.read_csv(tables['core.psx_action_factor_eligibility'],keep_default_na=False,dtype=str).set_index('action_id')
    for frame in (a,b,c):
        check('Same classification',frame.action_type.sort_index().equals(a.action_type.sort_index()),True)
        check('Earlier Reliance schedule',frame.loc['108712','action_type'],'bonus_issue_percentage')
        check('Changed classifications',int((frame.action_type!=frame.original_action_type).sum()),14609)
    organic=a.terms.str.replace(r'\s','',regex=True).str.upper().eq('10%BONUS') & a.company_name.str.contains('Organic')
    check('Organic bonus reports',int((organic & a.action_type.eq('bonus_issue_percentage')).sum()),75)
    e=pd.read_parquet(tables['prices.event_evidence'],columns=['event_id','page','sha256'])
    check('Located evidence',int((e.page.ge(1) & e.sha256.str.fullmatch('[a-f0-9]{64}')).sum()),60591)
    check('Treet certificate notices',b.loc[['129754','61352','61358','61364'],'reviewed_symbol'].tolist(),['TCLTC']*4)
    check('FFBL ordinary share notices',b.loc[['72085','72088','72091','72095','72099','72102','72104'],'reviewed_symbol'].tolist(),['FFBL']*7)
    check('Symbols match eligibility records',b.symbol.fillna('').sort_index().tolist()==c.symbol.sort_index().tolist(),True)
    check('Derivative suffix in notice codes',int(b.symbol.str.contains(r'-(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)$',na=False).sum()),0)
    factors=pd.read_csv(tables['prices.event_factors'])
    check('Factor keys',len(factors.drop_duplicates(['symbol','effective_date'])),4570)
    check('Evidence coverage',set(e.event_id)==set(factors.event_id),True)
    adjusted=set(values('prices.adjusted_history','symbol'))
    check('Codes with adjusted prices',len(adjusted),454)
    check('Codes with factors',factors.symbol.nunique(),387)
    check('Factors for other codes',len(set(factors.symbol)-adjusted),0)
    traded=Counter()
    for batch in batches('core.psx_daily_quotations','symbol trading_date volume'):
        code,day,volume=batch.columns
        recent=pc.and_(pc.greater(volume,0),pc.greater_equal(day.cast(pa.date32()),date(2013,11,11)))
        traded.update(code.filter(recent).to_pylist())
    check('Other codes with 1,000 traded days',len({s for s,n in traded.items() if n>=1000}-adjusted),0)
    flags=[values('prices.adjusted_history',k)[True] for k in ('retrospective_price_eligible','gross_return_eligible')]
    check('Assessed closes and eligible returns',flags,[1362831,1083462])
    returns=[0,0]
    for batch in batches('prices.adjusted_history','gross_return conservative_action_return'):
        returns=[n+len(x)-x.null_count for n,x in zip(returns,batch.columns)]
    check('Returns, and those that leave out open notice dates',returns,[1601542,1083238])
    examples={r['event_id']:r for r in rows('prices.action_examples')}
    ewic=examples['EWIC-20240926-bonus']
    check('EWIC first accepted trade',ewic['first_trade_date'],'2024-09-27')
    check('EWIC bonus return',abs(float(ewic['gross_entitlement_return'])-(37.71*1.1/41.48-1))<1e-12,True)
    check('Dated leads in calculation inputs',sum(map(len,json.loads(
        (Path(__file__).parent/'src/pakmarkets/calculation_inputs.json').read_text('utf8'))['open_dates'].values())),250)
    luck=pd.read_parquet(tables['prices.adjusted_history'],columns=['share_unit_factor'],
                         filters=[('symbol','=','LUCK'),('trading_date','<',pd.Timestamp('2025-04-28'))])
    check('LUCK pre-split rows',int(luck.share_unit_factor.astype(float).eq(0.2).sum()),6623)

def check_calculations():
    """Calculate the adjusted prices of four codes and the share indicators of six again.

    The four have no rights issues. Derive their terms independently
    from the factors. Supply all reviewed dates, including holidays.
    For the complete replay using per-event terms, run verify_series.py.
    """
    import numpy as np
    import pandas as pd
    from src.pakmarkets.price_adjustments import ActionEvent, adjusted_price_rows
    from src.pakmarkets.inputs import CalculationInputs
    from src.pakmarkets.share_indicators import share_indicators
    from src.pakmarkets.source_corrections import apply_public_corrections

    def subset(name, code):
        return pd.read_parquet(tables[name],filters=[('symbol','=',code)]).sort_values('trading_date')
    def records(frame):
        return frame.astype(object).where(frame.notna(),None).to_dict('records')
    def differences(result, table):
        found = 0
        for name, column in result.items():
            x, y = np.array(column,dtype=object), table[name].astype(object).to_numpy()
            blank = pd.isna(x), pd.isna(y)
            both = ~(blank[0] | blank[1])
            if any(isinstance(v,str) for v in y[both][:1]) and not name.endswith('_factor'):
                same = x[both] == y[both]
            else:
                same = np.isclose(x[both].astype(float),y[both].astype(float),rtol=1e-9,atol=1e-12)
            found += int((blank[0] != blank[1]).sum() + (~same).sum())
        return found
    sessions=[date.fromisoformat(r['calendar_date']) for r in rows('core.psx_session_calendar') if r['closure_status'] in
              ('observed_session','listed_holiday_was_trading_day','session_missing_from_archive')]
    terms={r['event_id']: r for r in rows('prices.action_examples')}
    events={}
    for r in rows('prices.event_factors'):
        capital, paid = Decimal(r['capital_reference']), Decimal(r['distribution_reference'])
        shares, cum = Decimal(r['volume_factor']), terms[r['event_id']]['cum_date']
        events.setdefault(r['symbol'],[]).append(ActionEvent(
            r['event_id'],r['symbol'],date.fromisoformat(r['effective_date']),date.fromisoformat(cum),
            capital/Decimal(r['capital_factor']),shares,(capital-paid)*shares,source_basis='quoted_unadjusted'))
    cells=wrong=0
    calculated=('FTMM','PSEL','SYS','TPLI')
    decisions=CalculationInputs(root)
    for code in calculated:
        table=subset('prices.adjusted_history',code)
        quotes=subset('core.psx_daily_quotations',code)
        args=decisions.adjustments(code)
        args['events']=events[code]
        result=pd.DataFrame(adjusted_price_rows(records(quotes),**args)).drop(columns=['price_basis','reference_basis'])
        # Compare calendar dates, independent of pandas' timestamp resolution.
        for name in ('trading_date','previous_traded_date','adjustment_anchor'):
            result[name], table[name] = (pd.to_datetime(x[name]).dt.strftime('%Y-%m-%d') for x in (result,table))
        result['applied_event_ids'], table['applied_event_ids'] = (x.applied_event_ids.map(','.join) for x in (result,table))
        cells+=result.size
        wrong+=differences(result,table)
    check('Values of the adjusted prices calculated again, and differences',(cells,wrong),(665594,0))
    cells=wrong=0
    journal=pd.read_csv(tables['corrections.psx_source_corrections'], dtype={'symbol':str})
    journal=journal[(journal.symbol=='ORM') & (journal.trading_date=='2024-05-14')]
    for code in (*calculated,'ASLPS','ORM corrected'):
        quotes=subset('core.psx_daily_quotations',code.split()[0])
        name='strict.psx_raw_feature_v1'
        if code=='ORM corrected':
            quotes, name = apply_public_corrections(quotes,journal), 'corrections.psx_corrected_features'
        result=share_indicators(records(quotes),sessions)
        cells+=len(result)*len(quotes)
        wrong+=differences(result,subset(name,code.split()[0]))
    check('Values of the share indicators calculated again, and differences',(cells,wrong),(657690,0))

if __name__ == '__main__':
    check_files()
    check_labels()
    check_adjustments()
    check_calculations()
    check_public_orm()
    check_equities()
    check_kibor()
    check_pmex()
    check_reference()
