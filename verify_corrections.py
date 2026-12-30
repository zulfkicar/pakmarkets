"""Recalculate the corrected V1 histories and their calendar columns.

Run python verify_corrections.py dataset from the matching V1 source directory.
The caller's quotation table is never written.
"""
import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from src.pakmarkets.inputs import CalculationInputs
from src.pakmarkets.share_indicators import share_indicators
from src.pakmarkets.source_corrections import apply_public_corrections

KEYS = ["symbol", "trading_date"]


def check_column(code, dates, label, expected, actual):
    expected = np.asarray(expected, dtype=float)
    actual = np.asarray(actual, dtype=float)
    relative = 1e-9 if "skew" in label or "kurt" in label else 1e-10
    same = ((np.isnan(actual) & np.isnan(expected)) |
            (np.isfinite(expected) & np.isfinite(actual) &
             (np.abs(expected - actual) <= np.maximum(1e-12, relative * np.abs(expected)))))
    if not same.all():
        i = np.flatnonzero(~same)[0]
        raise ValueError(f"{code} {dates[i]} {label} differs from the recalculation")


def check(root):
    tables = Path(root) / "tables"
    journal = pd.read_csv(tables / "corrections.psx_source_corrections.csv", dtype={"symbol": str})
    with (tables / "identity.quoted_code_coverage.parquet").open("rb") as source:
        entries = pq.read_table(source, columns=["symbol", "records"]).to_pylist()
    expected = {r["symbol"]: int(r["records"]) for r in entries}
    inputs = CalculationInputs(root)
    symbols = set(journal.symbol)
    path = tables / "corrections.psx_corrected_features.parquet"
    actual = Counter(pq.read_table(path, columns=["symbol"]).column("symbol").to_pylist())
    if set(actual) != symbols or any(actual[s] != expected.get(s) for s in symbols):
        raise ValueError("Incorrect code set or incomplete corrected series")
    if len(journal) != 681 or len(symbols) != 78 or journal[KEYS].drop_duplicates().shape[0] != 138:
        raise ValueError("Unexpected V1 correction journal")
    checked = rows = 0
    for code in sorted(symbols):
        filters = [("symbol", "=", code)]
        frame = pd.read_parquet(tables / "core.psx_daily_quotations.parquet", filters=filters)
        source = frame.sort_values("trading_date").reset_index(drop=True)
        fixed = apply_public_corrections(source, journal[journal.symbol == code])
        published = pd.read_parquet(path, filters=filters).sort_values("trading_date").reset_index(drop=True)
        days = fixed.trading_date.dt.date.to_list()
        if days != published.trading_date.dt.date.to_list() or len(days) != len(set(days)):
            raise ValueError(f"{code} duplicate or incorrect quotation dates")
        records = fixed.astype(object).where(fixed.notna(), None).to_dict("records")
        calculation = share_indicators(records, **inputs.indicators(code))
        calculation["weekday"] = [d.isoweekday() for d in days]
        calculation["month"] = [d.month for d in days]
        features = set(published.columns) - set(KEYS)
        if len(features) != 43:
            raise ValueError(f"{code} invalid indicator count")
        for label in sorted(features):
            key = label.removeprefix("close_only_")
            if key not in calculation:
                raise ValueError(f"{code} unknown corrected indicator {label}")
            check_column(code, days, label, calculation[key], published[label].to_numpy())
            checked += len(days)
        rows += len(days)
    if (checked, rows) != (19_568_784, 455_088):
        raise ValueError("Incomplete comparison")
    print(f"Verified {len(journal):,} edits and {checked:,} outputs on {rows:,} rows for {len(symbols)} codes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    check(parser.parse_args().dataset)
