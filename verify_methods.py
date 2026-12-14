"""Check the examples in the methods guide using the downloaded tables, pandas, NumPy and PyArrow."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

pa.set_cpu_count(1)
pa.set_io_thread_count(1)
root = Path(sys.argv[1] if len(sys.argv) > 1 else 'dataset')
tables = {t['id']: root / t['path'] for t in json.loads((root / 'catalog.json').read_text(encoding='utf8'))['tables']}

def check(label, actual, expected):
    if actual != expected:
        raise ValueError(f'{label} expected {expected}, got {actual}')
    print(label, actual)

def batches(table, cols):
    return pq.ParquetFile(tables[table]).iter_batches(columns=cols.split(), use_threads=False)

def count(mask):
    return pc.sum(pc.fill_null(mask, False)).as_py()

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
    check('Quote checks', dict(totals), dict(unusable=1541625, inconsistent=357024, quoted=27060, traded=1703519))
    start = luck['2025-04-18'][0]
    end = luck['2025-04-28'][0]
    check('Days with an unchanged price and zero volume', sum(item == (start, 0) for item in luck.values()), 5)
    check('Raw change (%)', round(100 * (end / start - 1), 2), -79.51)
    check('Change for the same holding (%)', round(100 * (5 * end / start - 1), 2), 2.45)
    with tables['corrections.psx_source_corrections'].open(encoding='utf-8-sig') as f:
        journal = [v for v in csv.DictReader(f) if v['symbol']=='ORM' and v['trading_date']=='2024-05-14']
    check('ORM reviewed fields', len({r['field'] for r in journal}), 6)
    check('Rows in the adjusted price history', pq.ParquetFile(tables['prices.adjusted_history']).metadata.num_rows, 815000)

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
    missing = mismatch = 0
    for batch in batches('core.pmex_source_post_date_eod', 'traded_volume no_trade'):
        volume, flag = batch.columns
        missing += volume.null_count
        mismatch += count(pc.not_equal(pc.is_null(volume), pc.is_null(flag)))
    check('Missing PMEX volumes', missing, 47)
    check('Rows where missing volume and missing trading status disagree', mismatch, 0)

def check_reference():
    def rows(name):
        with tables[name].open(encoding='utf-8-sig', newline='') as src:
            yield from csv.DictReader(src)

    def values(name, field):
        for batch in batches(name, field):
            yield from batch[0].to_pylist()

    links = list(rows('core.psx_observed_to_durable_mapping'))
    supported = [r['security_id'] for r in links if r['security_id']]
    check('Supported stock codes', len(supported), 615)
    check('Distinct securities', len(set(supported)), 605)
    check('PMEX groups with conflicting closes',
          Counter(values('extension.pmex_field_agreement', 'close_agreement'))['DISAGREEMENT'], 61204)
    check('KIBOR reports without rates', len(list(values('core.sbp_kibor_unresolved_document', 'reason'))), 3)
    check('Quotes excluded by the stricter window check',
          Counter(values('extension.history_screen_coverage', 'window_eligible'))[False], 1854019)
    group_sizes = {}
    for b in batches('actions.evidence_clusters','group_id report_count'):
        group_sizes.update(zip(b[0].to_pylist(), b[1].to_pylist()))
    check('Groups of similar reports', len(group_sizes), 359)
    members = Counter(values('actions.cluster_membership', 'group_id'))
    check('Group counts match', dict(members) == group_sizes, True)
    ricl = set(range(114733, 114738))
    source = '51% (B ) 06-May-3035'
    expected = {i: ('2025-05-06', source) for i in ricl}
    notices = set()
    reports = {}
    for r in rows('core.psx_corporate_action_observation'):
        key = int(r['action_id'])
        notices.add(key)
        if key in ricl:
            reports[key] = (r['ex_date'], r['terms'])
    check('Reliance Insurance notices and printed terms', reports == expected, True)
    terms = {}
    for batch in batches('research.actions', 'action_id ex_date reported_terms'):
        for r in batch.to_pylist():
            if r['action_id'] in ricl:
                terms[r['action_id']] = (r['ex_date'], r['reported_terms'])
    check('Reliance Insurance action terms', terms == expected, True)
    dates = {int(r['action_id']): r['ex_date'] for r in rows('core.psx_action_factor_eligibility')
             if int(r['action_id']) in ricl}
    check('Reliance Insurance bonus check dates', dates == dict.fromkeys(ricl, '2025-05-06'), True)
    check('Distinct action reports', len(notices), 116130)
    check('Reports match the terms table', set(values('research.actions','action_id')) == notices, True)
    check('Unknown group members', len(set(values('actions.cluster_membership','action_id')) - notices), 0)
    check('Reports match the bonus test',
          {int(r['action_id']) for r in rows('core.psx_action_factor_eligibility')} == notices, True)
    for kind,market,expected in [('futures_oi_duplicate_row','futures_oi_observation',1172),
                                 ('index_duplicate_conflict','index_constituent_observation',21)]:
        issues = list(rows('core.psx_'+kind))
        check(kind, len(issues), expected)
        wanted = {r[k] for r in issues for k in ('record_id','other_record_id')}
        dates = {}
        for r in rows('core.psx_'+market):
            if r['record_id'] in wanted:
                dates[r['record_id']] = r.get('request_date', r.get('snapshot_date'))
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
    journal=pd.read_csv(tables['corrections.psx_source_corrections'])
    fixed=apply_public_corrections(q,journal)
    check('Applied ORM values',int((fixed.fillna(-1)!=q.fillna(-1)).sum().sum()),6)
    y=subset('corrections.psx_corrected_features').set_index(keys,verify_integrity=True).sort_index()
    frames=[subset(t).set_index(keys,verify_integrity=True).sort_index() for t in
            ['strict.psx_raw_feature_v1','extension.psx_close_input_features','extension.psx_close_indicators']]
    check('ORM keys',all(f.index.equals(y.index) for f in frames),True)
    x=pd.concat(frames,axis=1)[y.columns]
    check('ORM cells',x.size,94342)
    for tol,expected in [(0,(1040,293)),(1e-10,(752,41))]:
        changed=~np.isclose(x.astype(float),y.astype(float),atol=tol,rtol=tol,equal_nan=True)
        check(f'ORM changes at {tol}',(int(changed.sum()),int(changed.any(axis=1).sum())),expected)

def check_adjustments():
    import pandas as pd
    import hashlib
    for name,entry in ((t['id'],t) for t in json.loads((root/'catalog.json').read_text(encoding='utf8'))['tables']):
        with tables[name].open('rb') as f:
            check('Digest '+name,hashlib.file_digest(f,'sha256').hexdigest()==entry['sha256'],True)
    a=pd.read_csv(tables['core.psx_corporate_action_observation'],keep_default_na=False).set_index('action_id')
    b=pd.read_parquet(tables['research.actions']).set_index('action_id')
    c=pd.read_csv(tables['core.psx_action_factor_eligibility'],keep_default_na=False).set_index('action_id')
    for frame in (a,b,c):
        check('Same classification',frame.action_type.sort_index().equals(a.action_type.sort_index()),True)
        check('Earlier Reliance schedule',frame.loc[108712,'action_type'],'bonus_issue_percentage')
        check('Changed classifications',int((frame.action_type!=frame.original_action_type).sum()),886)
    organic=a.terms.str.replace(r'\s','',regex=True).str.upper().eq('10%BONUS') & a.company_name.str.contains('Organic')
    check('Organic bonus reports',int((organic & a.action_type.eq('bonus_issue_percentage')).sum()),47)
    e=pd.read_parquet(tables['prices.event_evidence'])
    check('Located evidence',int((e.page.notna() & e.sha256.str.len().eq(64)).sum()),6463)
    factors=pd.read_csv(tables['prices.event_factors'])
    check('Factor keys',len(factors.drop_duplicates(['symbol','effective_date'])),1265)
    check('Evidence coverage',set(e.event_id)==set(factors.event_id),True)
    x=pd.read_parquet(tables['prices.adjusted_history'],columns=['symbol','trading_date','share_unit_factor','gross_return','retrospective_price_eligible','conservative_action_return'])
    check('Assessed closes',int(x.retrospective_price_eligible.sum()),424834)
    check('Returns',int(x.gross_return.count()),353623)
    check('Notice-screened returns',int(x.conservative_action_return.count()),353508)
    luck=x[x.symbol.eq('LUCK') & x.trading_date.lt('2025-04-28')]
    check('LUCK pre-split rows',int(luck.share_unit_factor.astype(float).eq(0.2).sum()),6623)

if __name__ == '__main__':
    if json.loads((root/'catalog.json').read_text())['dataset_version']=='V1':
        check_adjustments()
    check_public_orm()
    check_equities()
    check_kibor()
    check_pmex()
    check_reference()
