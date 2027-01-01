"""Fetch DuckDB's signed Parquet module for the pinned browser runtime."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

URL = 'https://extensions.duckdb.org/v1.4.3/wasm_eh/parquet.duckdb_extension.wasm'
SHA256 = '22765c8f7dc741cda2b571a66ac7bb355295d7d69a6c37e5315b265672984f55'
if __name__ == '__main__':
    path = Path(__file__).resolve().parent / 'build' / 'parquet.duckdb_extension.wasm'
    if path.is_file():
        data = path.read_bytes()
    else:
        with urlopen(URL, timeout=90) as response:
            data = response.read(3_045_040)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('The Parquet module does not match the pinned DuckDB build.')
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(data)
    print('Verified DuckDB extension', SHA256)
