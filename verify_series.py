"""Recompute gross returns, adjusted prices and the 30 daily indicators from V1.

Run verify_methods.py first to check the downloaded files. This additional
check takes several minutes on a CPU. Use --symbol for a shorter example.
"""
import argparse
import csv
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, localcontext
from itertools import groupby
from functools import lru_cache
from math import isfinite
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from src.pakmarkets.inputs import CalculationInputs
from src.pakmarkets.price_adjustments import adjusted_price_rows
from src.pakmarkets.share_indicators import share_indicators

FACTORS = ("capital_factor", "distribution_factor", "volume_factor", "share_unit_factor")
EXACT = ("adjustment_segment", "gross_return_segment", "return_status", "applied_event_ids",
         "retrospective_price_eligible", "recorded_trade_eligible", "gross_return_eligible",
         "benchmark_price_eligible", "benchmark_gross_return_eligible", "open_notice_lead", "reference_price",
         "previous_traded_date", "adjustment_anchor")
NUMERIC = ("gross_return", "gross_return_index", "conservative_action_return", "adjusted_volume") + tuple(
    f"{p}_{k}_adjusted" for p in ("open", "high", "low", "close") for k in ("capital", "distribution", "share"))


def by_code(path, columns, subset):
    """Yield a complete code even when a row group splits its records."""
    def parts():
        for batch in pq.ParquetFile(path).iter_batches(batch_size=16384, columns=columns, use_threads=False):
            codes = batch.column("symbol").to_numpy(zero_copy_only=False)
            start = 0
            for stop in [*np.flatnonzero(codes[1:] != codes[:-1]) + 1, len(codes)]:
                key = codes[start]
                if not subset or key in subset:
                    yield key, batch.slice(int(start), int(stop-start))
                start = stop
    previous = None
    for code, blocks in groupby(parts(), lambda item: item[0]):
        if previous is not None and code <= previous:
            raise ValueError(f"{path.name}: repeated or unsorted code {code}")
        table = pa.Table.from_batches([batch for _, batch in blocks])
        days = table["trading_date"].to_numpy()
        if np.isnat(days).any() or np.any(days[1:] <= days[:-1]):
            raise ValueError(f"{code}: missing, repeated or unsorted dates")
        yield code, table
        previous = code


def quotations(path, subset):
    """Collect the appended sessions as well as the first block for each code."""
    file = pq.ParquetFile(path)
    runs = {}
    for group in range(file.num_row_groups):
        codes = file.read_row_group(group, columns=["symbol"])["symbol"].to_numpy()
        start = 0
        for stop in [*np.flatnonzero(codes[1:] != codes[:-1]) + 1, len(codes)]:
            code = codes[start]
            if not subset or code in subset:
                runs.setdefault(code, []).append((group, int(start), int(stop - start)))
            start = stop

    @lru_cache(maxsize=3)
    def read(group):
        return file.read_row_group(group, use_threads=False)

    for code, pieces in sorted(runs.items()):
        table = pa.concat_tables([read(g).slice(start, n) for g, start, n in pieces])
        table = table.sort_by("trading_date")
        dates = table["trading_date"].to_numpy()
        if np.isnat(dates).any() or np.any(dates[1:] <= dates[:-1]):
            raise ValueError(f"{code}: missing or repeated dates in quotations")
        yield code, table


def day(v):
    if isinstance(v, datetime):
        return v.date()
    return date.fromisoformat(v[:10]) if isinstance(v, str) else v


def equal(field, actual, expected):
    if actual is None or expected is None:
        return actual is expected
    if field in FACTORS:
        a, b = Decimal(actual), Decimal(expected)
        return a.is_finite() and b.is_finite() and min(a, b) > 0 and abs(a - b) <= abs(b) * Decimal("1e-30")
    if field in NUMERIC:
        return (isfinite(actual) and isfinite(expected)
                and abs(actual - expected) <= max(1, abs(expected)) * 1e-12)
    if field in ("previous_traded_date", "adjustment_anchor"):
        return day(actual) == day(expected)
    return actual == expected


def compare_history(code, prices, actual, expected):
    if len(actual) != len(expected) or not np.array_equal(prices["trading_date"].to_numpy(),
                                                         expected["trading_date"].to_numpy()):
        raise ValueError(f"{code}: adjusted dates differ")
    with localcontext() as ctx:
        ctx.prec = 48
        for row, target in zip(actual, expected.to_pylist(), strict=True):
            if row["symbol"] != code or day(row["trading_date"]) != day(target["trading_date"]):
                raise ValueError(f"{code}: wrong key")
            for name in (*EXACT, *NUMERIC, *FACTORS):
                if not equal(name, row[name], target[name]):
                    raise ValueError(f"{code} {row['trading_date']} {name}: {row[name]} != {target[name]}")
    return len(actual) * (len(EXACT) + len(NUMERIC) + len(FACTORS))


def compare_indicators(code, prices, actual, expected):
    if not np.array_equal(prices["trading_date"].to_numpy(), expected["trading_date"].to_numpy()):
        raise ValueError(f"{code}: indicator dates differ")
    if len(actual) != 30 or set(actual) != set(expected.column_names) - {"symbol", "trading_date", "weekday", "month"}:
        raise ValueError(f"{code}: incomplete set of indicator columns")
    for name, values in actual.items():
        if len(values) != len(expected):
            raise ValueError(f"{code}: missing rows for {name}")
        a = np.asarray(values, dtype=float)
        b = expected[name].to_numpy().astype(float)
        tol = 1e-9 if "skew" in name or "kurt" in name else 1e-10
        bad = ((np.isnan(a) != np.isnan(b)) | np.isinf(a) | np.isinf(b)
               | (np.abs(a - b) > np.maximum(1e-12, tol * np.abs(b))))
        if bad.any():
            i = int(np.flatnonzero(bad)[0])
            raise ValueError(f"{code} {prices['trading_date'][i]} {name}: {a[i]} != {b[i]}")
    return len(actual) * len(expected)


def check_factors(tables, inputs):
    calculated = {e.event_id: e for group in inputs.events.values() for e in group}
    if len(calculated) != 4570 or len(calculated) != sum(map(len, inputs.events.values())):
        raise ValueError("Incomplete or duplicate event inputs")
    with (tables / "prices.event_factors.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            event = calculated.pop(row["event_id"], None)
            if event is None:
                raise ValueError("Unexpected or duplicate factor row " + row["event_id"])
            if event.symbol != row["symbol"] or event.effective_date != day(row["effective_date"]):
                raise ValueError(f"Event key mismatch for {event.event_id}")
            for name, value in dict(event.factors(), volume_factor=event.volume_factor).items():
                with localcontext() as ctx:
                    ctx.prec = 48
                    if not equal("capital_factor", value, row[name]):
                        raise ValueError(f"Factor mismatch for {event.event_id} {name}")
    if calculated:
        raise ValueError("Some events are missing from the factor table")


def coverage(tables, inputs):
    """Cross-check the expected code sets even for a selected-code run."""
    records = pq.read_table(tables / "identity.quoted_code_coverage.parquet",
                            columns=["symbol", "records"]).to_pylist()
    quotes = {r["symbol"]: int(r["records"]) for r in records}
    histories = Counter()
    with (tables / "prices.history_segments.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            histories[row["symbol"]] += int(row["records"])
    if (len(quotes) != len(records) or len(quotes) != 723 or len(histories) != 454
            or any(quotes.get(k) != n for k, n in histories.items())):
        raise ValueError("Quotation coverage and adjusted segments do not agree")
    for key, codes in {**inputs.dates, "events": inputs.events}.items():
        allowed = quotes if key == "indicator_breaks" else histories
        extra = set(codes) - set(allowed)
        if extra:
            raise ValueError(f"Unknown code in {key}: {sorted(extra)}")
    return quotes, histories


def check(dataset, symbols=()):
    tables = Path(dataset) / "tables"
    inputs = CalculationInputs(dataset)
    check_factors(tables, inputs)
    required, covered = coverage(tables, inputs)
    subset = set(symbols)
    history = by_code(tables / "prices.adjusted_history.parquet",
                      ["symbol", "trading_date", *EXACT, *NUMERIC, *FACTORS], subset)
    indicators = by_code(tables / "strict.psx_raw_feature_v1.parquet", None, subset)
    quotes = quotations(tables / "core.psx_daily_quotations.parquet", subset)
    h = next(history, None)
    processed = set()
    adjusted = set()
    price_cells = indicator_cells = 0
    for (code, prices), (other, expected) in zip(quotes, indicators, strict=True):
        if code != other:
            raise ValueError(f"Misaligned series {code} and {other}")
        if len(prices) != required.get(code) or (code in covered) != (h is not None and h[0] == code):
            raise ValueError(f"Incomplete or unexpected coverage for {code}")
        processed.add(code)
        data = prices.to_pylist()
        if h and h[0] == code:
            adjusted.add(code)
            result = adjusted_price_rows(data, **inputs.adjustments(code))
            price_cells += compare_history(code, prices, result, h[1])
            h = next(history, None)
        result = share_indicators(data, **inputs.indicators(code))
        indicator_cells += compare_indicators(code, prices, result, expected)
        if len(processed) % 50 == 0:
            print(f"Checked {len(processed)} share codes", flush=True)
    if h or not processed or processed != (subset or set(required)) or adjusted != (processed & set(covered)):
        raise ValueError("Missing or unmatched share codes")
    counts = (len(processed), len(adjusted), indicator_cells, price_cells)
    if not subset and counts != (723, 454, 108876840, 88444917):
        raise ValueError(f"Incomplete comparison {counts}")
    print(f"Checked {indicator_cells:,} indicator values for {len(processed)} codes")
    print(f"Checked {price_cells:,} adjusted history values for {len(adjusted)} codes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, nargs="?", default=Path("dataset"))
    parser.add_argument("--symbol", action="append", default=[])
    args = parser.parse_args()
    check(args.dataset, args.symbol)
