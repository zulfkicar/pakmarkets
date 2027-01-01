"""Cross-check price schedule row values, exact boundaries and lookup semantics."""
import csv
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from data.build_schedule import build, read_schedule

ROOT = Path(__file__).resolve().parents[1]


def test_typed_schedule_and_dictionary(tmp_path):
    out = tmp_path / 'schedule.parquet'
    build(out)
    observed = pq.read_table(out)
    assert observed.shape == (17, 12)
    assert all(a.null_count == 0 for a in observed.columns)
    assert all(not f.nullable and f.metadata[b'description'] for f in observed.schema)
    for field in ('from_inclusive', 'to_exclusive'):
        assert pa.types.is_date32(observed.schema.field(field).type)
    for field in ('up_limit_ratio','down_limit_ratio','min_rise_pkr','min_fall_pkr','tick_size_pkr'):
        assert pa.types.is_decimal(observed.schema.field(field).type)
    with (ROOT / 'docs/price-limits/psx-price-limit-schedule-v1.csv').open(encoding='utf8', newline='') as f:
        printed = list(csv.DictReader(f))
    assert printed == [{k:str(v) for k,v in r.items()} for r in observed.to_pylist()]
    info = json.loads((ROOT / 'data/files.json').read_text(encoding='utf8'))
    assert [r['id'] for r in info if r['group']=='Calendar'] == ['psx_sessions','psx_price_limit_schedule']
    assert info[2]['path']=='calendar/psx_price_limit_schedule.parquet'
    assert list(info[2]['columns'])==observed.column_names
    assert info[2]['keys']==['regime_id']
    assert sum(int(r['sessions']) for r in printed)==6124
    assert sum(int(r['quote_rows']) for r in printed)==3247360
    assert sum(int(r['rows_with_limits']) for r in printed)==1686582
    with pytest.raises(FileExistsError):
        build(out)


def test_all_calendar_days_and_session_counts():
    index = (ROOT/'docs/ask/data.js').read_text(encoding='utf8')
    catalog = json.loads(index.split('=',1)[1].strip().removesuffix(';'))
    schedule = read_schedule()
    assert catalog['schedule']==[{k:str(v) for k,v in r.items()} for r in schedule]
    coverage = {}
    for row in schedule:
        dt = row['from_inclusive']
        while dt < row['to_exclusive']:
            assert dt not in coverage
            coverage[dt]=row['regime_id']
            dt += timedelta(days=1)
    assert len(coverage)==(date(2026,10,1)-date(2002,1,2)).days
    assert date(2026,10,1) not in coverage
    assert coverage[date(2008,8,28)]==6
    assert schedule[5]['down_limit_ratio']==Decimal('0.000')
    assert coverage[date(2024,7,21)]==16
    assert coverage[date(2024,7,22)]==17
    sessions=[coverage.get(date.fromisoformat(dt)) for dt in catalog['calendar']]
    assert sessions.count(None)==860
    assert [sessions.count(i) for i in range(1,18)]==[r['sessions'] for r in schedule]


def test_invalid_boundary_is_rejected(tmp_path):
    text=(ROOT/'docs/reference/psx-price-limit-schedule-v1.csv').read_text(encoding='utf8')
    for replacement in ['2002-06-30','2002-07-02']:
        path=tmp_path/'invalid.csv'
        path.write_text(text.replace('2002-07-01',replacement,1),encoding='utf8')
        with pytest.raises(ValueError):
            read_schedule(path)
