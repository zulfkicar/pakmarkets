"""Download PakMarkets tables and check each file before saving it."""
from pathlib import Path
from urllib.request import urlopen
import argparse, gzip, hashlib, json, shutil, tempfile, zipfile

BASE='https://github.com/zulfkicar/pakmarkets/releases/download/V1/'
def digest(p):
    with p.open('rb') as src:
        return hashlib.file_digest(src,'sha256').hexdigest()

def within(root,path):
    dest=(root/path).resolve()
    if not dest.is_relative_to(root):raise ValueError('Unsafe destination')
    return dest

def install(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    if dst.exists():
        if digest(dst)!=digest(src):raise FileExistsError(f'{dst} differs from the release. Choose a new output folder to keep both copies.')
        return
    import os
    with tempfile.TemporaryDirectory(dir=dst.parent) as staging:
        ready=Path(staging)/'complete'
        with src.open('rb') as inp,ready.open('xb') as out:
            shutil.copyfileobj(inp,out,1024*1024)
            out.flush()
            os.fsync(out.fileno())
        if digest(ready)!=digest(src):
            raise ValueError('Incomplete staged file')
        try:
            if os.name=='nt':
                os.rename(ready,dst)
            else:
                os.link(ready,dst)
        except FileExistsError:
            if digest(dst)!=digest(ready):
                raise

def preflight(entries,root):
    """Check the entire destination before installing even a single table.

    The tag stays V1 across corrections. Existing files must agree with the
    specific revision in downloads.json, including an incomplete earlier run.
    """
    for e in entries:
        expected = {e['path']:e['content_sha256']} if 'path' in e else e['members']
        for name, checksum in expected.items():
            path = within(root,name)
            if path.exists() and (not path.is_file() or digest(path)!=checksum):
                raise FileExistsError(f'{path} differs from this V1 revision. '
                                      'Keep the earlier copy and use --output with a new folder.')

def download(entry,root,local=None):
    if 'path' in entry:
        target=within(root,entry['path'])
        if target.exists():
            if digest(target)!=entry['content_sha256']:raise FileExistsError(f'{target} differs from the release. Choose a new output folder to keep both copies.')
            return
    name=entry['name']
    if entry['unpack']=='zip' and entry.get('members') and all(
            within(root,k).is_file() and digest(within(root,k))==h for k,h in entry['members'].items()):
        return
    print('Downloading' if not local else 'Checking',name,flush=True)
    with tempfile.TemporaryDirectory(dir=root) as work:
        work=Path(work)
        file=work/'asset'
        if local:file=local/name
        else:
            with urlopen(BASE+name,timeout=180) as src,file.open('wb') as f:
                shutil.copyfileobj(src,f,1024*1024)
        if file.stat().st_size!=entry['bytes'] or digest(file)!=entry['sha256']:raise ValueError('The downloaded file failed its checksum check. Try again with '+name)
        if entry['unpack']=='zip':
            with zipfile.ZipFile(file) as z:
                members=entry['members']
                listed=z.namelist()
                if set(listed)!=set(members) or len(listed)!=len(members):
                    raise ValueError('Unexpected field guide contents')
                for key in listed:
                    within(root,key)
                    with z.open(key) as src:
                        if hashlib.file_digest(src,'sha256').hexdigest()!=members[key]:
                            raise ValueError(f'Invalid field guide member {key}')
                for member in z.infolist():
                    if member.is_dir():continue
                    dest=within(root,member.filename)
                    with z.open(member) as inp,(work/'item').open('wb') as out:
                        shutil.copyfileobj(inp,out)
                    install(work/'item',dest)
            return
        if entry['unpack']=='gzip':
            with gzip.open(file,'rb') as inp,(work/'table').open('wb') as out:
                shutil.copyfileobj(inp,out,1024*1024)
            file=work/'table'
        if digest(file)!=entry['content_sha256']:raise ValueError('The unpacked table failed its checksum check. Try again with '+name)
        install(file,target)

def data_entries(manifest):
    """Use the same file checks for direct Parquet downloads as for the full archive."""
    return [
        dict(id=table["id"], name=table["name"], path=table["name"],
             bytes=table["bytes"], sha256=table["sha256"],
             content_sha256=table["sha256"], unpack="copy")
        for table in manifest
    ]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--table',action='append',help='Download one table by ID. Repeat --table for more than one.')
    parser.add_argument('--data-only', action='store_true',
                        help='Get the Parquet data tables without review fields. See data/README.md.')
    parser.add_argument('--output',type=Path,help='Destination (default market-data with --data-only, dataset otherwise).')
    parser.add_argument('--local',type=Path,help='Use an existing folder of release assets.')
    args=parser.parse_args()
    directory = Path(__file__).resolve().parent
    if args.data_only:
        entries = data_entries(json.loads((directory / 'data' / 'files.json').read_text(encoding='utf8')))
    else:
        entries = json.loads((directory / 'downloads.json').read_text(encoding='utf8'))
    all_entries=entries
    if args.table:
        unknown=set(args.table)-{v.get('id') for v in entries}
        if unknown:parser.error('Unknown table IDs: '+', '.join(sorted(unknown)))
        entries=[e for e in entries if e.get('id') in args.table]
    root = (args.output or Path('market-data' if args.data_only else 'dataset')).resolve()
    if args.data_only and ((root / 'catalog.json').exists() or (root / 'tables').is_dir()):
        parser.error('Use a separate directory for the data tables. The full archive belongs in its own folder.')
    if not args.data_only and (directory / 'data' / 'files.json').is_file() and any(
        (root / t['name']).exists()
        for t in json.loads((directory / 'data' / 'files.json').read_text(encoding='utf8'))
    ):
        parser.error('This folder contains data-only tables. Choose another folder for the full archive.')
    catalog=root/'catalog.json'
    if catalog.exists() and json.loads(catalog.read_text(encoding='utf8')).get('dataset_version')!='V1':
        parser.error('This folder contains a different release. Choose a new folder with --output.')
    root.mkdir(exist_ok=True,parents=True)
    preflight(all_entries,root)
    for entry in entries:download(entry,root,args.local)
    print('Verified',len(entries),'files in',root)

if __name__=='__main__':main()
