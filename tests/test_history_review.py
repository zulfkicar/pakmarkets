"""Regression fixtures for the V1 historical review. No dataset download required."""
from datetime import date
from decimal import Decimal
from pathlib import Path
import csv
import json
import sys

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pakmarkets.adjusted_history import return_reference
from src.pakmarkets.price_adjustments import ActionEvent, adjusted_price_rows
from src.pakmarkets.source_corrections import apply_public_corrections

DECISIONS = json.loads((ROOT / 'src/pakmarkets/calculation_inputs.json').read_text(encoding='utf8'))


def read(file):
    with (ROOT / 'evidence' / file).open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def obs(symbol, day, price, ref, volume=1, label='reported'):
    return dict(symbol=symbol, trading_date=date.fromisoformat(day), open=price, high=price,
                low=price, close=price, reference_price=ref, price_basis=label, volume=volume)


def test_transition_reference_is_never_a_trade_screen():
    for day in range(4,9):
        assert return_reference({'reference_price':12},date(2013,11,day)) is None
    assert return_reference({'reference_price':12},date(2013,11,11)) == 12
    keys = read('november-direct.csv') + read('november-alternate.csv')
    assert len({(x['symbol'],x['trading_date']) for x in keys}) == 1517
    assert len({(x['source_line'],x['trading_date']) for x in keys}) == 1517
    assert len(read('ticker-review.csv')) == 50
    assert len(read('ticker-checks.csv')) == 551


def test_inactive_day_never_becomes_a_trade():
    q = [obs('BATA','2014-12-10',3326,3300),
         obs('BATA','2014-12-11',3399.66,3399.66,0,'stale no-trade quote'),
         obs('BATA','2014-12-12',3325.50,3326)]
    accepted = [date.fromisoformat(x) for x in DECISIONS['accepted']['BATA']]
    out = adjusted_price_rows(q,[],accepted_changes=accepted)
    assert not out[1]['retrospective_price_eligible']
    assert out[1]['gross_return'] is None
    assert out[2]['previous_traded_date'] == q[0]['trading_date']
    assert out[2]['gross_return'] == pytest.approx(3325.50/3326-1)
    q[1]['volume'] = 1
    with pytest.raises(ValueError):
        adjusted_price_rows(q,[],accepted_changes=accepted)


def test_distributions_are_applied_once_between_trades():
    key = 'UBLPETF-20200625-cash_dividend'
    terms = dict(zip(DECISIONS['columns'],map(Decimal,DECISIONS['terms'][key]),strict=True))
    event = ActionEvent(key,'UBLPETF',date(2020,6,25),date(2020,6,23),source_basis='quoted_unadjusted',**terms)
    assert event.factors()['distribution_reference'] == Decimal('11.3745')
    q = [obs('UBLPETF','2020-06-23',11.44,11.17),
         obs('UBLPETF','2020-06-24',11.44,11.44,0),
         obs('UBLPETF','2020-06-25',11.23,11.37,2000)]
    out=adjusted_price_rows(q,[event])
    assert out[1]['gross_return'] is None
    assert out[2]['gross_return'] == pytest.approx((11.23+0.0655)/11.44-1)
    assert out[2]['conservative_action_return'] == out[2]['gross_return']
    assert out[0]['applied_event_ids'] == [key]
    assert out[2]['applied_event_ids'] == []


@pytest.mark.parametrize('symbol,day',[
    ('NCPL','2020-03-27'), ('BML','2021-11-01'), ('SRVI','2021-10-26')])
def test_rejected_provider_intervals_are_breaks(symbol,day):
    assert day in DECISIONS['breaks'][symbol]
    assert day not in DECISIONS['accepted'].get(symbol,[])
    q = [obs(symbol,day,10,10,10,'exchange trade differs')]
    row = adjusted_price_rows(q,[])[0]
    assert not row['benchmark_price_eligible']
    assert not row['retrospective_price_eligible']


def test_release_keeps_unresolved_notices():
    open_dates = {(s,d) for s,ds in DECISIONS['open_dates'].items() for d in ds}
    decisions = read('notice-decisions.csv')
    assert len(decisions) == 609
    assert len(open_dates) == 250
    assert {(r['symbol'],r['notice_date']) for r in decisions if r['clear']=='False'} == open_dates
    assert ('PSEL','2017-10-17') in open_dates
    assert ('POML','2021-10-20') in open_dates
    assert ('DCR','2019-08-15') not in open_dates
    assert ('BIFO','2021-05-05') not in open_dates
    assert ('UBLPETF','2020-06-25') not in open_dates
    assert len(read('replacement-schedules.csv')) == 53
    assert sum(x['source_basis']=='intervening corrected schedule' for x in read('notice-pages.csv')) == 11


def test_labelled_trade_and_flat_carry_are_distinct():
    q=pd.DataFrame([obs('NITGETF','2021-02-23',12.40,12.40,0,'exchange trade differs'),
                    obs('NITGETF','2021-02-24',12.40,12.40,0,'stale no-trade quote')])
    q['reference_basis']='reported'
    q['average_price']=0.0
    original=q.copy(deep=True)
    traded='exchange closing summary'
    fields=[(23,'volume',0,2500,traded),
            (23,'close',12.40,12.25,traded),
            (23,'open',12.40,12.43,traded),
            (23,'high',12.40,12.43,traded),
            (23,'low',12.40,12.25,traded),
            (23,'average_price',0,12.33,'printed weighted average'),
            (24,'close',12.40,12.25,'printed inactive rate'),
            (24,'reference_price',12.40,12.25,'derived untraded reference')]
    fields.extend((24,f,12.40,12.25,'flat no-trade placeholder') for f in ['open','high','low'])
    journal=pd.DataFrame([dict(symbol='NITGETF',trading_date=date(2021,2,d),field=f,original_value=a,
                               corrected_value=b,verification_method=m) for d,f,a,b,m in fields])
    out=apply_public_corrections(q,journal)
    pd.testing.assert_frame_equal(q,original)
    assert out.volume.tolist()==[2500,0]
    assert out.price_basis.tolist()==['PSX corrected quote','PSX corrected inactive rate']
    assert out.reference_basis.tolist()==['reported','derived untraded reference']
    with pytest.raises(ValueError, match='original V1 quotations'):
        adjusted_price_rows(out.to_dict('records'), [])
    assert return_reference(out.iloc[1],date(2021,2,24)) is None
    with pytest.raises(ValueError, match='original V1 quotations'):
        adjusted_price_rows([out.iloc[1].to_dict()], [])
    pd.testing.assert_frame_equal(out, apply_public_corrections(q, journal.iloc[::-1]))
    with pytest.raises(ValueError):
        apply_public_corrections(out,journal)
    journal.loc[3,'original_value']=0
    with pytest.raises(ValueError):
        apply_public_corrections(q,journal)
    pd.testing.assert_frame_equal(q,original)


@pytest.mark.parametrize("code,day,old,rate", [
    ('SUHJ', '2023-07-25', 26.50, 24.51),
    ('786R', '2025-12-19', 12.58, 2.58),
])
def test_inactive_marks_with_reported_reference_stay_out_of_returns(code, day, old, rate):
    source = pd.DataFrame([obs(code, day, old, old, 0, 'stale no-trade quote')])
    source['reference_basis'] = 'reported'
    edits = pd.DataFrame([
        dict(symbol=code, trading_date=day, field=field, original_value=old, corrected_value=rate,
             verification_method='printed inactive rate' if field == 'close' else 'flat no-trade placeholder')
        for field in ('open', 'high', 'low', 'close')])
    out = apply_public_corrections(source, edits)
    assert out.iloc[0].price_basis == 'PSX corrected inactive rate'
    assert out.iloc[0].reference_basis == 'reported'
    assert out.iloc[0].volume == 0
    with pytest.raises(ValueError, match='original V1 quotations'):
        adjusted_price_rows(out.to_dict('records'), [])


def test_incomplete_bml_edit_does_not_promote_stale_quote():
    q = pd.DataFrame([obs('BML','2021-10-29',2.48,2.48,0,'exchange trade differs')])
    journal = pd.DataFrame([dict(symbol='BML',trading_date='2021-10-29',field='volume',
                                 original_value=0,corrected_value=68500,
                                 verification_method='exchange closing rate PDF')])
    with pytest.raises(ValueError, match='Incomplete or altered'):
        apply_public_corrections(q,journal)
    with pytest.raises(ValueError, match='No matching V1 review'):
        apply_public_corrections(q,journal.drop(columns='verification_method'))
    assert q.iloc[0].volume == 0 and q.iloc[0].close == 2.48


@pytest.mark.parametrize('change', [
    {'verification_method':'invented'}, {'verification_method':None},
    {'corrected_value':-1.0}, {'corrected_value':float('inf')},
    {'corrected_value':float('nan')}, {'corrected_value':9.19},
])
def test_unreviewed_edits_rejected(change):
    q = pd.DataFrame([obs('BML','2021-10-29',2.48,2.48,0,'exchange trade differs')])
    q['average_price'] = 0.
    original = q.copy(deep=True)
    fields = [('open',2.48,2.47),('high',2.48,2.50),('low',2.48,2.4),('close',2.48,2.4),
              ('volume',0,68500),('average_price',0,2.41)]
    journal = pd.DataFrame([dict(symbol='BML',trading_date='2021-10-29',field=f,
                                 original_value=a,corrected_value=b,
                                 verification_method='printed weighted average' if f=='average_price'
                                 else 'exchange closing rate PDF') for f,a,b in fields])
    out = apply_public_corrections(q,journal)
    assert out.iloc[0].volume == 68500 and out.iloc[0].close == 2.4
    for field,value in change.items():
        journal.loc[0,field] = value
    with pytest.raises(ValueError):
        apply_public_corrections(q, journal)
    pd.testing.assert_frame_equal(q,original)


def test_count_distinct_corrections_and_closed_cases():
    entries=read('return-changes.csv')
    assert len(entries)==len({(r['symbol'],r['trading_date']) for r in entries})==379
    assert len([r for r in entries if r['conservative_after'] and not r['conservative_before']])==376
    assert len([r for r in entries if r['gross_after'] and not r['gross_before']])==26
    assert {r['symbol'] for r in entries if not r['gross_after']}=={'BML','NCPL','SRVI'}
    assert len(read('reviewed-falls.csv'))==151
    assert len(read('holder-specific-distributions.csv'))==5
    assert len(read('certificate-comparisons.csv'))==5
