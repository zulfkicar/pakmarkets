"""Assemble a static Pages site from verified V1 release files, without an API."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ASSETS = "https://github.com/zulfkicar/pakmarkets/releases/download/V1/"
MODEL = {
    "url": "https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF/resolve/"
           "7be6f65f1db715fe5dc5a4634c0d459b4eed42ec/SmolLM2-360M-Instruct-Q4_K_M.gguf",
    "path": "ask/smollm2-q4.gguf",
    "name": "smollm2-q4.gguf",
    "bytes": 270590880,
    "sha256": "2fa3f013dcdd7b99f9b237717fa0b12d75bbb89984cc1274be1471a465bac9c2",
}

def pin_file(root, task, local=None):
    dest = (root / task['path']).resolve()
    if not dest.is_relative_to(root) or dest.name != task['name'] or dest.is_symlink():
        raise ValueError("Unknown resource")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if local:
        src = (local / task['path']).resolve()
        if not src.is_relative_to(local.resolve()):
            raise ValueError("Unknown local file")
        shutil.copyfile(src, dest)
    else:
        url = task.get("url", ASSETS+task["name"])
        for attempt in range(4):
            try:
                request = urllib.request.Request(url, headers={"User-Agent":"PakMarkets-V1-Pages"})
                with urllib.request.urlopen(request, timeout=300) as stream, dest.open("wb") as out:
                    n = 0
                    while block := stream.read(1 << 20):
                        n += len(block)
                        if n > task["bytes"]:
                            raise ValueError("Unexpected length")
                        out.write(block)
                if n != task["bytes"]:
                    raise OSError("Incomplete response")
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(3+attempt*4)
    with dest.open('rb') as stream:
        if (dest.stat().st_size != task['bytes'] or
            hashlib.file_digest(stream, 'sha256').hexdigest() != task['sha256']):
            raise ValueError("Digest mismatch for "+task['path'])
    print(task['path'], task['bytes'], task['sha256'], flush=True)

def assemble(dest, local=None, weights=None):
    dest = dest.resolve()
    if dest.exists():
        raise FileExistsError('Choose a fresh site directory.')
    tasks = json.loads((ROOT/'downloads.json').read_text(encoding='utf8'))
    if len(tasks) != 23 or len({entry['path'] for entry in tasks}) != 23:
        raise ValueError('Incomplete data manifest')
    shutil.copytree(ROOT/'docs',dest)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(pin_file,dest,t,local) for t in tasks]
        jobs.append(pool.submit(pin_file,dest,MODEL,weights))
        for job in jobs:
            job.result()
    size = sum(p.stat().st_size for p in dest.rglob('*') if p.is_file())
    if size >= 10**9:
        raise ValueError('Static site size exceeds the deployment budget.')
    expected = json.loads((dest/'ask/data.js').read_text(encoding='utf8')
                          .removeprefix("globalThis.PakData=").strip().removesuffix(';'))
    if {k:t['sha256'] for k,t in expected['tables'].items()} != {t['id']:t['sha256']for t in tasks}:
        raise ValueError('The assistant index and data disagree.')
    print('Site verified',size,'bytes')

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination', type=Path)
    p.add_argument('--local', type=Path, help='Extracted full package for a local preview')
    p.add_argument('--weights', type=Path, help='Directory containing ask/smollm2-q4.gguf')
    args=p.parse_args()
    assemble(args.destination,args.local,args.weights)
