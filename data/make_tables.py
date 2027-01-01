"""Rebuild the V1 data tables locally from a matching full installation.

Use Python 3.11 or newer and DuckDB 2.0.1. No network access is needed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def queries():
    parts = re.split(r"^-- table: (\w+)\n", (HERE / "queries.sql").read_text(encoding="utf-8"), flags=re.M)
    names = parts[1::2]
    if len(set(names)) != len(names) or names != list(read("keys.json")):
        raise ValueError("Table list and key definitions disagree")
    return dict(zip(names, parts[2::2], strict=True))


def source(file):
    path = sql_path(file)
    if file.suffix == ".parquet":
        return f"read_parquet({path})"
    if file.suffix == ".csv":
        return (f"read_csv({path},header=true,all_varchar=true,delim=',',"
                "quote='\"',escape='\"',nullstr='',allow_quoted_nulls=true)")
    if file.suffix == ".jsonl":
        return f"read_json({path},format='newline_delimited',maximum_object_size=20000000)"
    raise ValueError(file.name)


def mount(con, dataset):
    entries = {r["id"]: r for r in read("../downloads.json") if r.get("id")}
    for name, table in read("sources.json").items():
        row = entries[table]
        file = dataset / row["path"]
        if checksum(file) != row["content_sha256"]:
            raise ValueError(f"{table} differs from the matching V1 download")
        con.execute(f'CREATE VIEW "{name}" AS SELECT * FROM {source(file)}')


def validate(con, table, keys):
    names = {r[0]: r[1] for r in con.execute(f"DESCRIBE {table}").fetchall()}
    if "BOOLEAN" in names.values() or not set(keys) <= names.keys():
        raise ValueError(f"Unexpected columns in {table}")
    key = ", ".join(keys)
    missing = " OR ".join(f"{col} IS NULL" for col in keys)
    rows, unique, empty = con.execute(
        f"SELECT count(*), count(DISTINCT ({key})), count(*) FILTER (WHERE {missing}) FROM {table}"
    ).fetchone()
    if not rows or empty or unique != rows:
        raise ValueError(f"Invalid key for {table} ({rows} rows, {unique} distinct, {empty} missing)")
    return rows


def build(dataset, output):
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("Choose an empty destination for the data tables")
    import duckdb

    queries_by_table = queries()
    keys = read("keys.json")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as tmp, duckdb.connect(
        config={"threads": 1, "memory_limit": "1800MB"}
    ) as con:
        con.execute("SET TimeZone='UTC'")
        con.execute(f"SET temp_directory={sql_path(Path(tmp) / 'sort')}")
        mount(con, dataset)
        for table, sql in queries_by_table.items():
            order = ", ".join(keys[table])
            path = Path(tmp) / (table + ".parquet")
            con.execute(f"COPY ({sql} ORDER BY {order}) TO {sql_path(path)} "
                        "(FORMAT PARQUET, COMPRESSION ZSTD, COMPRESSION_LEVEL 5, ROW_GROUP_SIZE 65536)")
            con.execute(f"CREATE VIEW {table} AS SELECT * FROM {source(path)}")
            n = validate(con, table, keys[table])
            print(f"{table:<28} {n:>10,}", flush=True)
        con.close()
        for table in queries_by_table:
            path = Path(tmp) / (table + ".parquet")
            path.rename(output / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Directory created by download.py")
    parser.add_argument("output", type=Path, help="New directory for the Parquet files")
    args = parser.parse_args()
    build(args.dataset.resolve(), args.output.resolve())
