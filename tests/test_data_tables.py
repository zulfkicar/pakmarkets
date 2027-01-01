"""Contract checks for the compact Parquet downloads and full V1 compatibility."""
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
    full = make_tables.read("../downloads.json")
    by_name = {f["name"] for f in full}
    full_ids = {f.get("id") for f in full}
    assert len(files) == 28
    assert len({f["name"] for f in files}) == len(files)
    assert [f["id"] for f in files] == list(keys) == list(make_tables.queries())
    assert len(full) == 76
    assert sum(f["rows"] for f in files) == 19_378_346
    assert sum(len(f["columns"]) for f in files) == 285
    assert set(sources.values()) == {s for f in files for s in f["sources"]} <= full_ids
    html = (ROOT / "docs/index.html").read_text(encoding="utf8")
    guide = (ROOT / "data/README.md").read_text(encoding="utf8")
    with (ROOT / "data/fields.csv").open(encoding="utf8", newline="") as stream:
        fields = list(csv.DictReader(stream))
    assert [(r["table"], r["field"], r["type"]) for r in fields] == [
        (t["id"], k, tp) for t in files for k, tp in t["columns"].items()
    ]
    assert all(r["meaning"].strip() for r in fields)
    for item in files:
        name = item["name"]
        assert name not in by_name and name == item["id"] + ".parquet"
        assert re.fullmatch(r"[a-z0-9_]+\.parquet", name)
        assert re.fullmatch(r"[a-f0-9]{64}", item["sha256"])
        assert item["sha256"] in html and download.BASE + name in html and download.BASE + name in guide
        assert item["keys"] == keys[item["id"]]
        assert set(item["keys"]) <= set(item["columns"])
        assert "BOOLEAN" not in item["columns"].values()
        assert not any(re.search(r"(_basis|_eligible|_status|_reason|_supported|_flag)$|^is_|^has_", k)
                       for k in item["columns"])


def test_equity_views():
    t = {f["id"]: f for f in tables()}
    assert list(t["psx_daily"]["columns"]) == [
        "symbol", "trading_date", "open", "high", "low", "close", "volume", "average_price"
    ]
    assert list(t["psx_returns"]["columns"]) == [
        "symbol", "previous_traded_date", "trading_date", "gross_return"
    ]
    assert t["psx_trades"]["rows"] == 1_703_557
    assert t["psx_returns"]["rows"] == 1_083_238
    assert t["psx_indicators"]["rows"] == t["psx_daily"]["rows"] == 3_629_228
    assert t["psx_adjusted"]["rows"] == 1_362_831
    assert "adjustment_segment" in t["psx_adjusted"]["columns"]
    assert "conservative_action_return" in make_tables.queries()["psx_returns"]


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


def test_keep_full_and_data_separate(tmp_path, monkeypatch):
    (tmp_path / "tables").mkdir()
    monkeypatch.setattr(sys, "argv", ["download.py", "--data-only", "--output", str(tmp_path)])
    with pytest.raises(SystemExit):
        download.main()
    (tmp_path / "kibor.parquet").write_bytes(b"example")
    monkeypatch.setattr(sys, "argv", ["download.py", "--output", str(tmp_path)])
    with pytest.raises(SystemExit):
        download.main()


def test_no_rebuild_over_existing_files(tmp_path):
    protected = tmp_path / "old.parquet"
    protected.write_bytes(b"earlier revision")
    with pytest.raises(FileExistsError):
        make_tables.build(tmp_path, tmp_path)
    assert protected.read_bytes() == b"earlier revision"
