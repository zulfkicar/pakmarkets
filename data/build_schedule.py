"""Write the 17-period PSX price-limit schedule with dates and fixed-point rates."""
import argparse
import csv
import hashlib
from datetime import date
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "docs/reference/psx-price-limit-schedule-v1.csv"
TABLE = "psx_price_limit_schedule"
NAME = TABLE + ".parquet"
RATIO = pa.decimal128(5, 3)
MONEY = pa.decimal128(8, 2)
COLUMNS = [
    ("regime_id", pa.int32(), "Period", "Sequential period number in the PSX price-limit schedule."),
    ("from_inclusive", pa.date32(), "Period", "First calendar date covered by this period, inclusive."),
    ("to_exclusive", pa.date32(), "Period", "First calendar date outside this period. The final end date marks the coverage cutoff."),
    ("up_limit_ratio", RATIO, "Daily moves", "Maximum upward move as a fraction of the reference price before applying the minimum. 0.075 means 7.5%."),
    ("down_limit_ratio", RATIO, "Daily moves", "Maximum downward move as a nonnegative fraction before applying the minimum. Zero during the floor approximation."),
    ("min_rise_pkr", MONEY, "Daily moves", "Minimum upward move in PKR per unit."),
    ("min_fall_pkr", MONEY, "Daily moves", "Minimum downward move in PKR per unit. Zero during the floor approximation."),
    ("tick_size_pkr", MONEY, "Daily moves", "Price step in PKR used for rounding the calculated move down."),
    ("sessions", pa.int32(), "Coverage", "Exchange sessions within the period, including dates without recorded quotations."),
    ("quote_rows", pa.int32(), "Coverage", "Daily security-date observations in psx.parquet within the period."),
    ("rows_with_limits", pa.int32(), "Coverage", "Daily observations with both estimated price bounds in the period."),
    ("note", pa.string(), "Evidence", "Source notice, historical uncertainty or calculation assumption for the period."),
]


def read_schedule(path=CSV):
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        if reader.fieldnames != [c[0] for c in COLUMNS]:
            raise ValueError("Unexpected schedule columns")
        records = []
        for item in reader:
            if None in item or not all(item.values()):
                raise ValueError("Every schedule value is required")
            row = {}
            for name, typ, _, _ in COLUMNS:
                value = item[name]
                if pa.types.is_date(typ):
                    value = date.fromisoformat(value)
                elif pa.types.is_decimal(typ):
                    value = Decimal(value)
                    if not value.is_finite() or value < 0 or value != value.quantize(Decimal(1).scaleb(-typ.scale)):
                        raise ValueError("Invalid fixed-point value in " + name)
                elif pa.types.is_integer(typ):
                    value = int(value)
                row[name] = value
            first = records[-1]["to_exclusive"] if records else date(2002, 1, 2)
            if (row["regime_id"] != len(records) + 1 or row["from_inclusive"] != first or
                    row["to_exclusive"] <= first or row["tick_size_pkr"] <= 0 or
                    not 0 <= row["rows_with_limits"] <= row["quote_rows"] or row["sessions"] < 0):
                raise ValueError("Invalid or noncontiguous price-limit period")
            records.append(row)
    if len(records) != 17 or records[-1]["to_exclusive"] != date(2026, 10, 1):
        raise ValueError("Incomplete V1 price-limit coverage")
    return records


def build(target, path=CSV):
    rows = read_schedule(path)
    meta = {"collection": "PakMarkets V1", "dataset": TABLE, "key": "regime_id",
            "interval": "from_inclusive <= trading_date < to_exclusive",
            "source_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest()}
    schema = pa.schema([pa.field(k, typ, nullable=False, metadata={"description": meaning, "section": section})
                        for k, typ, section, meaning in COLUMNS], metadata=meta)
    data = pa.Table.from_pylist(rows, schema=schema)
    target = Path(target)
    target.parent.mkdir(exist_ok=True, parents=True)
    with target.open("xb") as dst:
        pq.write_table(data, dst, compression="zstd", compression_level=6, version="2.6")
    if not pq.read_table(target).equals(data, check_metadata=True):
        raise ValueError("Parquet round trip failed")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new Parquet file")
    args = parser.parse_args()
    print(build(args.output).num_rows, "price-limit periods in", args.output)
