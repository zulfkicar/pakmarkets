"""Contract checks for PakMarkets Parquet downloads and the field dictionary."""
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import download
from data import make_tables


def tables():
    return make_tables.read("files.json")


def test_manifest_links_and_schema():
    files = tables()
    keys = make_tables.read("keys.json")
    sources = make_tables.read("sources.json")
    manifest = make_tables.read("../downloads.json")
    assert len(files) == len(manifest) == 24
    assert download.data_entries(files) == manifest
    assert len({f["name"] for f in files}) == len(files)
    assert [f["id"] for f in files] == list(keys) == list(make_tables.queries()) == list(sources)
    assert sum(f["rows"] for f in files) == 7_135_661
    assert sum(len(f["columns"]) for f in files) == 370
    html = (ROOT / "docs/index.html").read_text(encoding="utf8")
    assert 'href="ask/index.html"' in html
    with (ROOT / "data/fields.csv").open(encoding="utf8",newline="") as stream:
        fields = list(csv.DictReader(stream))
    assert [(r["table"], r["column"], r["type"]) for r in fields] == [
        (t["id"], k, tp) for t in files for k, tp in t["columns"].items()
    ]
    assert all(r["meaning"].strip() for r in fields)
    for item in files:
        k=item["id"]
        assert item["name"] == k + ".parquet"
        assert item["path"] in html and item["sources"]==sources[k]
        assert re.fullmatch("[0-9a-f]{64}",item["sha256"])
        assert keys[k]==item["keys"] and set(item["keys"])<=set(item["columns"])
        assert "BOOLEAN" not in item["columns"].values()
        assert not any(re.search(r"(_eligible|_status|_reason|_supported|_flag)$|^is_|^has_", col)
                       for col in item["columns"])


def test_equity_views():
    t={f["id"]:f for f in tables()}
    assert t["psx"]["rows"]==3_614_857
    cols=list(t["psx"]["columns"])
    assert len(cols)==111 and cols[:7]==["symbol","trading_date","open","high","low","close","volume"]
    assert {"estimated_open","early_median_open","archive_open","reported_open",
            "gross_return","exchange_symbol","printed_name","sector_code","estimated_upper_limit"}<=set(cols)
    assert t["psx"]["keys"]==["symbol","trading_date"]
    assert t["psx_index_futures"]["rows"]==37 and t["psx_debt"]["rows"]==17_077
    assert sum(t[k]["rows"] for k in t if t[k]["group"] in ("Daily market","Calendar","Companies"))==3_625_032
    assert sum(t[k]["rows"] for k in t if t[k]["group"]=="Companies")==3_174


def test_small_download_and_resume(tmp_path, monkeypatch):
    src, dst = tmp_path / "source", tmp_path / "result"
    src.mkdir()
    item = tables()[0]
    sample = b"local test file"
    (src / item["name"]).write_bytes(sample)
    updated = dict(item, bytes=len(sample), sha256=hashlib.sha256(sample).hexdigest())
    (tmp_path / "data").mkdir()
    (tmp_path / "data/files.json").write_text(json.dumps([updated]))
    monkeypatch.setattr(download, "__file__", str(tmp_path / "download.py"))
    monkeypatch.setattr(sys, "argv", ["download.py", "--data-only", "--local", str(src),
                                     "--table", item["id"], "--output", str(dst)])
    download.main()
    assert (dst / item["name"]).read_bytes() == sample
    (src / item["name"]).unlink()
    download.main()
    (dst / item["name"]).write_bytes(b"other")
    with pytest.raises(FileExistsError):
        download.main()
    assert (dst / item["name"]).read_bytes() == b"other"


def test_keep_inputs_and_downloads_separate(tmp_path, monkeypatch):
    (tmp_path / "tables").mkdir()
    monkeypatch.setattr(sys, "argv", ["download.py", "--data-only", "--output", str(tmp_path)])
    with pytest.raises(SystemExit):
        download.main()
    (tmp_path / "tables").rmdir()
    (tmp_path / "kibor.parquet").write_bytes(b"example")
    monkeypatch.setattr(sys, "argv", ["download.py", "--output", str(tmp_path)])
    with pytest.raises(SystemExit):
        download.main()


def test_no_rebuild_over_existing_files(tmp_path):
    protected = tmp_path / "old.parquet"
    protected.write_bytes(b"important material")
    with pytest.raises(FileExistsError):
        make_tables.build(tmp_path, tmp_path)
    assert protected.read_bytes() == b"important material"
