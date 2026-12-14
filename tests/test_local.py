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
    db=json.JSONDecoder().raw_decode((directory/'docs/index.html').read_text(encoding='utf8').split(' db=',1)[1])[0]
    assert manifest==db['assets']
    assert len(db['tables'])==75
    hashes={a.get('id'):a.get('content_sha256') for a in manifest}
    for t in db['tables']:
        assert hashes[t['id']]==t['sha256']
        assert [f['column'] for f in db['fields'][t['id']]]==t['cols']
