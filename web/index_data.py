"""Build the browser's local search index from an extracted PakMarkets package."""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

import duckdb

BLOCK = 8 * 1024**2

def read_csv(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source, strict=True))

def numbered(row, fields):
    return {key: (int(v) if key in fields else v) for key, v in row.items()}

def paragraphs(path):
    """Keep source section numbers to reproduce links to the guide."""
    content = path.read_text(encoding="utf8")
    for i, section in enumerate(content.split("\n## ")[1:], 1):
        title, text = section.split("\n", 1)
        for p in re.split(r"\n\n+|\n(?=[|-] )", text.strip()):
            p = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", p)
            p = re.sub(r"[*\x60]", "", p).removeprefix("- ").strip()
            if not p or re.match(r"^\|\s*[-:]", p):
                continue
            if p.startswith("|"):
                cells = [v.strip() for v in p.strip("|").split("|")]
                if cells[0] in {"Data", "Field", "Basis", "Source"}:
                    continue
                p = " · ".join(cells)
            yield [i, title.strip(), " ".join(p.split())]

def make(root, out):
    tables = read_csv(root / "tables.csv")
    fields = read_csv(root / "fields.csv")
    db = duckdb.connect(config={"threads": 2, "memory_limit": "480MB"})
    records = {}
    for r in tables:
        t = r["table"]
        p = root / r["path"]
        db.read_parquet(str(p)).create_view(t)
        h = hashlib.sha256()
        pieces = []
        with p.open("rb") as f:
            for chunk in iter(lambda: f.read(BLOCK), b""):
                h.update(chunk)
                pieces.append(hashlib.sha256(chunk).hexdigest())
        if h.hexdigest() != r["sha256"]:
            raise ValueError(p)
        records[t] = dict(**numbered(r, {"rows", "columns", "bytes"}), blocks=pieces,
            fields=[numbered(a, {"position", "missing", "available", "group_missing", "group_rows"})
                    for a in fields if a["table"] == t])
    def get(sql):
        return db.sql(sql).fetchall()
    def distinct(t, column):
        if t not in records:
            return []
        return [q[0] for q in get(f"SELECT DISTINCT {column} FROM {t} WHERE {column} IS NOT NULL ORDER BY 1")]
    by = """SELECT symbol, year(trading_date), count(*), count(*) FILTER (WHERE volume>0),
         count(*) FILTER (WHERE volume>0 AND low>0 AND open BETWEEN low AND high AND close BETWEEN low AND high),
         count(open), count(high), count(low), count(*) FILTER (WHERE close IS NOT NULL AND volume>0), count(event_id),
         min(trading_date), max(trading_date), count(gross_return),
         count(*) FILTER (WHERE volume>0 AND open IS NULL), count(estimated_open), count(archive_open)
         FROM psx GROUP BY 1,2 ORDER BY 1,2"""
    annual = get(by)
    if sum(r[2] for r in annual) != records["psx"]["rows"]:
        raise ValueError("Incomplete symbol index")
    first = get("""SELECT exchange_symbol,symbol,min(trading_date),max(trading_date) FROM psx
                WHERE exchange_symbol IS NOT NULL GROUP BY 1,2 ORDER BY 1,2""")
    counts = {m["table"]: m["rows"] for m in records.values()}
    # Keep the exact fixed-point values and end-exclusive dates in the local index.
    schedule = [dict(zip((c["column"] for c in records["psx_price_limit_schedule"]["fields"]),
                         map(str, row), strict=True))
                for row in get("SELECT * FROM psx_price_limit_schedule ORDER BY regime_id")]
    if schedule != read_csv(root / "reference/psx-price-limit-schedule-v1.csv"):
        raise ValueError("The price-limit table and CSV disagree")
    data = dict(tables=records, guides=list(paragraphs(root / "guide.md")),
                rights=list(paragraphs(root / "reference/RIGHTS.md")),
                calendar=distinct("psx_sessions","trading_date"),
                gaps=[a[0] for a in get("""SELECT trading_date FROM psx_sessions EXCEPT
                         SELECT DISTINCT trading_date FROM psx ORDER BY 1""")],
                companies=get("SELECT symbol, company_name FROM psx_issuer_securities ORDER BY 1,2"),
                annual=annual, aliases=first, blockBytes=BLOCK, total=sum(counts.values()),
                metrics=distinct("sbp_macro","series_id"), indices=distinct("index_levels","index_code"),
                members=distinct("index_members","index_name"),
                pmex=distinct("pmex","contract_code"), futures=distinct("psx_futures","contract_code"),
                debt=distinct("psx_debt","symbol"), contracts=distinct("psx_index_futures","contract_code"),
                other=distinct("psx_other_quotes","symbol"),
                schedule=schedule)
    db.close()
    result = "globalThis.PakData=" + json.dumps(data, ensure_ascii=False, separators=(",", ":"),default=str,
                                             allow_nan=False).replace("<", "\\u003c") + ";\n"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(result.encode())
    print(len(tables), "tables,", len(fields), "fields,", len(annual), "symbol-years,", len(result), "characters")

if __name__ == "__main__":
    make(Path(sys.argv[1]), Path(sys.argv[2]))
