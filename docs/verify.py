"""Check a PakMarkets V1 download offline with standard Python."""
from pathlib import Path
import csv,hashlib,re
ROOT=Path(__file__).resolve().parent
def need(ok,what):
    if not ok:raise ValueError(what)
def rows(name):
    with (ROOT/name).open(encoding='utf-8',newline='')as stream:return list(csv.DictReader(stream))
def verify():
    seen={}
    for ln in (ROOT/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines():
        wanted,name=ln.split('  ',1)
        f=(ROOT/name).resolve()
        need(f.is_relative_to(ROOT) and f.is_file() and f.relative_to(ROOT).as_posix()==name,name)
        need(name not in seen and re.fullmatch(r'[0-9a-f]{64}',wanted),name)
        h=hashlib.sha256()
        with f.open('rb')as inp:
            for chunk in iter(lambda:inp.read(1024*1024),b''):h.update(chunk)
        need(h.hexdigest()==wanted,'Hash mismatch for '+name);seen[name]=wanted
    need({'index.html','README.md','guide.html','tables.csv','fields.csv','psx.parquet','verify.py'}<=seen.keys(),'Incomplete file set')
    tables=rows('tables.csv');columns=rows('fields.csv')
    paths={t['path'] for t in tables}
    need(len(paths)==len(tables)==len({t['table'] for t in tables}),'Table list')
    need(paths=={f.relative_to(ROOT).as_posix()for f in ROOT.rglob('*.parquet')},'Unexpected or missing data file')
    need(len(columns)==sum(int(t['columns'])for t in tables),'Field list')
    for t in tables:
        k=t['table'];f=ROOT/t['path']
        need(seen[t['path']]==t['sha256'] and f.stat().st_size==int(t['bytes']),k)
        s=[d for d in columns if d['table']==k]
        need(len({d['column']for d in s})==len(s)==int(t['columns']),k)
        need(set(t['key'].split(', '))<={d['column']for d in s},k)
        for j,d in enumerate(s,1):
            need(d['meaning'] and d['type'] and int(d['position'])==j,d['column'])
            need(int(d['available'])+int(d['missing'])==int(t['rows']),d['column'])
            need(0<=int(d['group_missing'])<=int(d['group_rows'])<=int(t['rows']),d['column'])
    schedule=rows('reference/psx-price-limit-schedule-v1.csv')
    need(len(schedule)==17 and all(a['to_exclusive']==b['from_inclusive']for a,b in zip(schedule,schedule[1:])),'Schedule')
    print('PakMarkets V1 verified.',len(seen),'file hashes,',len(tables),'data files,',len(columns),'columns.')
if __name__=='__main__':verify()
