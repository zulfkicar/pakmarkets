"""Small fixtures for revision changes and numerical verification."""
import gzip
import hashlib
import json
from datetime import date
from pathlib import Path
import sys
import zipfile

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import download
from verify_series import equal, quotations, by_code, coverage
from src.pakmarkets.price_adjustments import adjusted_price_rows
from src.pakmarkets.share_indicators import share_indicators


def sha(data):
    return hashlib.sha256(data).hexdigest()


def test_older_partial_download_is_not_mixed(tmp_path):
    other = tmp_path / "tables" / "other.csv"
    other.parent.mkdir()
    other.write_text("old")
    entries = [dict(path="tables/new.csv", content_sha256=sha(b"new")),
               dict(path="tables/other.csv", content_sha256=sha(b"replacement"))]
    with pytest.raises(FileExistsError, match="new folder"):
        download.preflight(entries, tmp_path)
    assert other.read_text() == "old" and not (other.parent / "new.csv").exists()


def test_old_guide_blocks_a_partial_install(tmp_path):
    existing = tmp_path / "fields.csv"
    existing.write_bytes(b"old")
    with pytest.raises(FileExistsError):
        download.preflight([{"members": {"fields.csv": sha(b"new")}}], tmp_path)
    assert existing.read_bytes() == b"old"


def test_zip_checks_every_member_before_install(tmp_path):
    asset = tmp_path / "guide.zip"
    with zipfile.ZipFile(asset, "w") as z:
        z.writestr("fields.csv", b"correct")
        z.writestr("catalog.json", b"bad")
    entry = dict(name=asset.name, sha256=download.digest(asset), bytes=asset.stat().st_size,
                 unpack="zip", members={"fields.csv": sha(b"correct"), "catalog.json": sha(b"expected")})
    with pytest.raises(ValueError, match="member"):
        download.download(entry, tmp_path, tmp_path)
    assert not (tmp_path / "fields.csv").exists()


def test_gzip_checks_both_digests(tmp_path):
    compressed = gzip.compress(b"one")
    file = tmp_path / "table.gz"
    file.write_bytes(compressed)
    entry = dict(name=file.name, path="tables/t.csv", bytes=len(compressed), sha256=sha(compressed),
                 content_sha256=sha(b"two"), unpack="gzip")
    with pytest.raises(ValueError, match="unpacked"):
        download.download(entry, tmp_path, tmp_path)
    assert not (tmp_path / "tables/t.csv").exists()
    entry["content_sha256"] = sha(b"one")
    download.download(entry, tmp_path, tmp_path)
    assert (tmp_path / "tables/t.csv").read_bytes() == b"one"


def test_series_verification_rejects_bad_keys_and_nonfinite_values(tmp_path):
    f = tmp_path / "test.parquet"
    pq.write_table(pa.table(dict(symbol=["A", "A"], trading_date=[date(2020,1,1)]*2)), f)
    with pytest.raises(ValueError):
        list(quotations(f, set()))
    with pytest.raises(ValueError):
        list(by_code(f, None, set()))
    assert not equal("gross_return", float("nan"), 0.0)
    assert not equal("gross_return", None, 0.0)
    assert not equal("volume_factor", "1.00000000000000000000000000001", "1")


def test_quotes_in_later_provider_blocks_are_included(tmp_path):
    f = tmp_path / "test.parquet"
    dates = [date(2021,1,4), date(2021,1,5)]
    pq.write_table(pa.table(dict(symbol=["A", "B", "A", "B"], trading_date=[dates[0]]*2+[dates[1]]*2)),
                   f, row_group_size=2)
    assert [(s, t["trading_date"].to_pylist()) for s, t in quotations(f, set())] == [("A", dates), ("B", dates)]


def test_non_session_notice_can_exclude_a_return():
    quotes = [dict(symbol="DCR", trading_date=date(2019,8,d), volume=1, close=p, open=p, high=p,
                   low=p, reference_price=9.90) for d,p in [(9,9.90), (16,9.71)]]
    last = adjusted_price_rows(quotes, [], notice_dates=[date(2019,8,15)])[-1]
    assert last["gross_return"] == pytest.approx(9.71/9.90 - 1)
    assert last["conservative_action_return"] is None
    assert share_indicators(quotes, [q["trading_date"] for q in quotes])["return_1"][1] == pytest.approx(last["gross_return"])


def test_reviewed_exceptions_and_terms():
    p = Path(__file__).resolve().parents[1] / "src/pakmarkets/calculation_inputs.json"
    data = json.loads(p.read_text(encoding="utf8"))
    assert len(data["terms"]) == 4570
    assert all(len(v) == len(data["columns"]) for v in data["terms"].values())
    assert "2019-08-15" not in data["open_dates"].get("DCR", [])
    assert not set(data["accepted"].get("FHAM", [])) & {"2020-03-24", "2020-03-25"}


def test_coverage_detects_an_unmatched_review_or_missing_segment(tmp_path):
    from types import SimpleNamespace
    symbols = [f"S{i}" for i in range(723)]
    pq.write_table(pa.table({"symbol": symbols, "records": [1] * len(symbols)}),
                   tmp_path / "identity.quoted_code_coverage.parquet")
    path = tmp_path / "prices.history_segments.csv"
    text = "symbol,records\n" + "".join(f"{s},1\n" for s in symbols[:454])
    path.write_text(text, encoding="utf8")
    inputs = SimpleNamespace(dates={"indicator_breaks": {"S700": []}}, events={"S100": []})
    assert len(coverage(tmp_path, inputs)[1]) == 454
    inputs.events["S700"] = []
    with pytest.raises(ValueError, match="Unknown code"):
        coverage(tmp_path, inputs)
    inputs.events.clear()
    path.write_text(text.replace("S2,1", "S2,2"), encoding="utf8")
    with pytest.raises(ValueError, match="segments"):
        coverage(tmp_path, inputs)
