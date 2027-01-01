import sys, tempfile
from pathlib import Path
from unittest.mock import patch
import pytest
import pandas as pd
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import download
from src.pakmarkets.source_corrections import apply_public_corrections

def test_interruption(tmp_path):
    source=tmp_path/'source'
    source.write_bytes(b'abcdefgh')
    dst=tmp_path/'target'
    def fail(src,out,*args):
        out.write(src.read(3))
        raise OSError('interrupted')
    with patch.object(download.shutil,'copyfileobj',fail),pytest.raises(OSError):
        download.install(source,dst)
    assert not dst.exists()
    download.install(source,dst)
    assert dst.read_bytes()==b'abcdefgh'
    source.write_bytes(b'changed')
    with pytest.raises(FileExistsError):download.install(source,dst)
    assert dst.read_bytes()==b'abcdefgh'

def test_public_keys():
    frame=pd.DataFrame(dict(symbol=['A','B'],trading_date=['2024-01-01']*2,close=[12.,13.]))
    journal=pd.DataFrame(dict(symbol=['B'],trading_date=['2024-01-01'],field=['close'],original_value=[13.],corrected_value=[9.]))
    assert apply_public_corrections(frame,journal).close.tolist()==[12,9]
    assert frame.close.tolist()==[12,13]
    with pytest.raises(ValueError):apply_public_corrections(frame,pd.concat([journal,journal]))

def test_catalogue():
    directory=Path(__file__).resolve().parents[1]
    manifest=json.loads((directory/'downloads.json').read_text())
    data=(directory/'docs/ask/data.js').read_text(encoding='utf8')
    db=json.loads(data.removeprefix('globalThis.PakData=').strip().removesuffix(';'))
    assert len(db['tables'])==24
    assert db['total']==7_135_661
    assert {a['id']:a['content_sha256'] for a in manifest}=={k:t['sha256']for k,t in db['tables'].items()}
    for t in db['tables'].values():
        assert len(t['fields'])==t['columns']
        assert all(f['available']+f['missing']==t['rows'] for f in t['fields'])
        assert len(t['blocks'])==(t['bytes']+db['blockBytes']-1)//db['blockBytes']
    assert len(db['calendar'])==6984 and len(db['gaps'])==4
    assert len({a[0] for a in db['annual']})==891
    assert [sum(a[i] for a in db['annual']) for i in (2,3,4,5,9)]==[3614857,2059692,1556333,1580789,4292]
