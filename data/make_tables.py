"""Create DuckDB views over verified Parquet files without duplicating their rows."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent

def read(path):
    return json.loads((HERE/path).read_text(encoding='utf8'))

def queries(root=None):
    queries_by_id = {}
    for row in read('files.json'):
        table = row['id']
        if not re.fullmatch('[a-z][a-z0-9_]*', table):
            raise ValueError('Unexpected table name')
        relative = Path(row['path'])
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Unexpected data path')
        path = (Path(root).resolve()/relative if root else relative).as_posix().replace("'", "''")
        queries_by_id[table] = f"SELECT * FROM read_parquet('{path}')"
    return queries_by_id

def build(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    import duckdb
    manifest = read('files.json')
    for t in manifest:
        p = (root/t['path']).resolve()
        if not p.is_relative_to(root):
            raise ValueError('Data path leaves the collection')
        with p.open('rb') as f:
            if p.stat().st_size != t['bytes'] or hashlib.file_digest(f,'sha256').hexdigest() != t['sha256']:
                raise ValueError('Checksum mismatch for ' + t['id'])
    lookup = queries(root)
    with duckdb.connect(str(output)) as db:
        db.execute('BEGIN')
        for t in manifest:
            k = t['id']
            db.execute('CREATE VIEW "' + k + '" AS ' + lookup[k])
            if db.execute('SELECT count(*) FROM "' + k + '"').fetchone()[0] != t['rows']:
                raise ValueError(k)
            if list(t['columns']) != [c[0] for c in db.execute('DESCRIBE "' + k + '"').fetchall()]:
                raise ValueError(k)
        db.execute('COMMIT')
    print(len(manifest), 'views in', output)

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    build(args.directory,args.output)
