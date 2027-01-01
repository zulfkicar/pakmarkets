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
    """Check existing files before installing any part of the selected collection."""
    for e in entries:
        expected = {e['path']:e['content_sha256']} if 'path' in e else e['members']
        for name, checksum in expected.items():
            path = within(root,name)
            if path.exists() and (not path.is_file() or digest(path)!=checksum):
                raise FileExistsError(f'{path} differs from the V1 checksum. '
                                      'Use --output with a new folder.')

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
            # Snapshot the response to a temporary file before installation.
            from urllib.request import Request
            with urlopen(Request(BASE+name,headers={'User-Agent':'PakMarkets-V1-downloader'}),timeout=300) as src,file.open('wb') as f:
                shutil.copyfileobj(src,f,1024*1024)
        if file.stat().st_size!=entry['bytes'] or digest(file)!=entry['sha256']:raise ValueError('The downloaded file failed its checksum check. Try again with '+name)
        if entry['unpack']=='zip':
            with zipfile.ZipFile(file) as z:
                members=entry['members']
                listed=z.namelist()
                if set(listed)!=set(members) or len(listed)!=len(members):
                    raise ValueError('Unexpected archive contents')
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
    """Translate the published field manifest into validated file paths."""
    return [dict(id=t['id'], name=t['name'], path=t.get('path',t['name']),
                 bytes=t['bytes'], sha256=t['sha256'], content_sha256=t['sha256'],
                 unpack='copy') for t in manifest]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--table',action='append',help='Table ID. Repeat for several tables.')
    parser.add_argument('--psx',action='store_true',help='Use only the daily, calendar and company tables.')
    parser.add_argument('--data-only',action='store_true',help='Read the detailed table manifest.')
    parser.add_argument('--output',type=Path,default=Path('dataset'),help='Destination, default dataset.')
    parser.add_argument('--local',type=Path,help='Use an extracted collection or a directory of release assets.')
    parser.add_argument('--list',action='store_true',help='List IDs, paths and sizes without downloading.')
    args=parser.parse_args()
    folder=Path(__file__).resolve().parent
    if args.data_only:
        all_entries=data_entries(json.loads((folder/'data/files.json').read_text(encoding='utf8')))
    else:
        all_entries=json.loads((folder/'downloads.json').read_text(encoding='utf8'))
    for t in all_entries:
        if (t['name'] != t['id']+'.parquet' or Path(t['path']).name!=t['name'] or
                Path(t['name']).name!=t['name'] or t['unpack']!='copy' or t['content_sha256']!=t['sha256']):
            raise ValueError('Invalid table manifest')
    entries=all_entries
    if args.psx:
        entries=[t for t in entries if t['id']=='psx' or t['path'].startswith(('calendar/','companies/'))]
    if args.table:
        invalid=set(args.table)-{t['id'] for t in entries}
        if invalid:parser.error('Unknown table ID in this selection: '+', '.join(sorted(invalid)))
        entries=[t for t in entries if t['id'] in args.table]
    if args.list:
        for t in entries:print(t['id'],t['path'],t['bytes'],sep='\t')
        return
    root=args.output.resolve()
    if root==folder:parser.error('Choose a data directory outside the source files.')
    if (root/'catalog.json').exists() or (root/'tables').exists():
        parser.error('Choose a data directory separate from calculation inputs.')
    for t in all_entries:
        if t['path']!=t['name'] and (root/t['name']).exists():
            parser.error('Choose a directory without loose release assets or use --local with an empty destination.')
    preflight(all_entries,root)
    root.mkdir(exist_ok=True,parents=True)
    for entry in entries:
        local=args.local
        if local and (local/entry['path']).is_file():local=(local/entry['path']).parent
        download(entry,root,local)
    print('Verified',len(entries),'Parquet files in',root)


if __name__=='__main__':
    main()
