"""Apply explicitly reviewed source corrections without changing the raw archive."""
import csv
from decimal import Decimal
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
from .price_eligibility import reference_changed

KEYS = ["source_row_ordinal", "source_symbol", "trading_date"]
FIELDS = {"open_price_raw", "high_price_raw", "low_price_raw", "close_price_raw",
          "average_price_raw", "traded_volume_shares_raw", "reference_price_raw"}


@lru_cache(maxsize=1)
def _reviewed_groups():
    path = Path(__file__).with_name("correction_groups.csv")
    with path.open(encoding="utf8", newline="") as stream:
        return {(r["symbol"], r["trading_date"]): r["sha256"] for r in csv.DictReader(stream)}


def _check_groups(changes):
    """Validate each selected observation against its complete V1 edit set."""
    reviewed = _reviewed_groups()
    labelled = "verification_method" in changes
    for (code, stamp), part in changes.groupby(["symbol", "trading_date"], sort=False, observed=True):
        key = str(code), stamp.date().isoformat()
        if not labelled and key not in reviewed:
            # Earlier callers can still apply their own unlabelled numeric edits.
            continue
        if not labelled or key not in reviewed:
            raise ValueError(f"No matching V1 review for {key}")
        if not part.verification_method.map(lambda x: isinstance(x, str)).all():
            raise ValueError(f"Missing verification method for {key}")
        values = sorted((r.field, float(r.original_value).hex(), float(r.corrected_value).hex(),
                         r.verification_method) for r in part.itertuples())
        payload = json.dumps([*key, values], separators=(",", ":")).encode("utf8")
        if hashlib.sha256(payload).hexdigest() != reviewed[key]:
            raise ValueError(f"Incomplete or altered V1 correction group for {key}")


def apply_public_corrections(source, journal):
    """Return the corrected copy for the supplied codes, keyed by symbol and date.

    Use every journal field for each selected observation. Labelled changes
    must match the reviewed V1 entries, in any order. The copy is for share
    indicators and price comparisons only. A corrected trade
    gets a new price label in the copy. An inactive rate gets its own label and a flat
    placeholder. This does not change the original source frame.
    """
    import numpy as np
    import pandas as pd

    keys=['symbol','trading_date']
    allowed={'open','high','low','close','volume','reference_price','average_price'}
    frame=source.copy()
    changes=journal.copy()
    for data in (frame,changes):
        data['trading_date']=pd.to_datetime(data.trading_date)
        if data[keys].isnull().any().any():
            raise ValueError('Missing key')
    if changes.duplicated(keys+['field']).any():
        raise ValueError('Duplicate correction')
    frame=frame.set_index(keys)
    if not frame.index.is_unique:
        raise ValueError('Duplicate source key')
    # Validate the whole journal before assigning any values. Grouped indexing
    # keeps one price or volume field together across tickers and dates.
    if not changes['field'].isin(allowed).all():
        raise ValueError('Unknown field or source key')
    changed = []
    for field, part in changes.groupby('field', sort=False):
        loc = frame.index.get_indexer(pd.MultiIndex.from_frame(part[keys]))
        if field not in frame or (loc < 0).any():
            raise ValueError('Unknown field or source key')
        old = pd.to_numeric(part.original_value, errors='raise').to_numpy(dtype=float)
        new = pd.to_numeric(part.corrected_value, errors='raise').to_numpy(dtype=float)
        if not (np.isfinite(old).all() and np.isfinite(new).all() and (new >= 0).all()
                and np.array_equal(frame[field].to_numpy()[loc], old)):
            raise ValueError('Original mismatch or invalid correction')
        changed.append((field, loc, new))
    _check_groups(changes)
    for field, loc, new in changed:
        frame.iloc[loc, frame.columns.get_loc(field)] = new

    if 'verification_method' in changes:
        def positions(*methods):
            affected = changes.loc[changes.verification_method.isin(methods), keys]
            return frame.index.get_indexer(pd.MultiIndex.from_frame(affected.drop_duplicates()))

        trades = positions('exchange closing summary', 'exchange closing rate PDF')
        carried = positions('printed inactive rate')
        derived = positions('derived untraded reference')
        if np.intersect1d(trades, carried).size:
            raise ValueError('Conflicting trade and no-trade entries')
        if 'volume' in frame:
            if (frame.iloc[carried]['volume'] != 0).any():
                raise ValueError('An inactive rate cannot replace a traded quotation')
            if not frame.iloc[trades]['volume'].gt(0).all():
                raise ValueError('A corrected trade requires positive volume')
        if 'price_basis' in frame:
            column = frame.columns.get_loc('price_basis')
            if len(trades):
                frame.iloc[trades, column] = 'PSX corrected quote'
            if len(carried):
                frame.iloc[carried, column] = 'PSX corrected inactive rate'
        if len(derived) and 'reference_basis' in frame:
            frame.iloc[derived, frame.columns.get_loc('reference_basis')] = 'derived untraded reference'
    return frame.reset_index()[source.columns]


def apply_source_corrections(source, corrections):
    """Return a corrected copy of the observations and the IDs of applied corrections.

    The row key and original value must match the correction record.
    The correction date may be later than the trading date.
    """
    import pandas as pd
    frame = source.copy().reset_index(drop=True)
    if frame.source_row_ordinal.duplicated().any():
        raise ValueError("Source ordinals are not unique")
    if frame[KEYS].isna().any().any():
        raise ValueError('Correction source keys must be complete')
    # Find adjacent dates within each symbol while preserving the input order.
    ordered = frame.assign(_date=pd.to_datetime(frame.trading_date)).sort_values(
        ['source_symbol', '_date', 'source_row_ordinal'])
    predecessors, successors = {}, {}
    for _, group in ordered.groupby('source_symbol', sort=False):
        indices = group.index.tolist()
        for prior, current in zip(indices, indices[1:]):
            if ordered.loc[prior, '_date'] < ordered.loc[current, '_date']:
                predecessors[current] = prior
                successors[prior] = current
    index = {int(v): i for i, v in enumerate(frame.source_row_ordinal)}
    ids, fields = {}, set()
    for record in corrections:
        ordinal, name = int(record["source_row_ordinal"]), record["field"]
        if name not in FIELDS or (ordinal, name) in fields:
            raise ValueError("Unknown or duplicate correction field")
        fields.add((ordinal, name))
        if ordinal not in index:
            continue
        i = index[ordinal]
        if record["review_status"] != "VERIFIED_ORIGINAL_REPORT" or not record.get("source_url"):
            raise ValueError("Correction needs verified original evidence")
        if frame.loc[i, "source_symbol"] != record["source_symbol"] or pd.Timestamp(frame.loc[i, "trading_date"]).date().isoformat() != record["trading_date"]:
            raise ValueError("Correction source key differs")
        if Decimal(str(frame.loc[i, name])) != Decimal(str(record["original_value"])):
            raise ValueError("Original value differs; do not apply a correction twice")
        value = float(Decimal(str(record["corrected_value"])))
        if not math.isfinite(value) or value < 0:
            raise ValueError("Correction value is not a finite nonnegative source value")
        frame.loc[i, name] = value
        ids.setdefault(ordinal, set()).add(record["correction_id"])
    for name in ("flag_zero_turnover", "flag_negative_turnover"):
        if name in frame:
            frame[name] = frame[name].astype("boolean")
    for ordinal in ids:
        i = index[ordinal]
        def number_or_nan(value):
            return float("nan") if pd.isna(value) else float(value)
        o,h,l,c,a,v = [number_or_nan(frame.loc[i, f]) for f in
                     ["open_price_raw","high_price_raw","low_price_raw","close_price_raw","average_price_raw","traded_volume_shares_raw"]]
        positive = all(math.isfinite(x) and x > 0 for x in [o,h,l,c])
        frame.loc[i, "flag_nonpositive_ohlc_component"] = not positive
        frame.loc[i, "flag_ohlc_containment_issue_positive_rows"] = positive and (h < max(o,l,c) or l > min(o,h,c))
        frame.loc[i, "flag_average_outside_positive_low_high"] = l > 0 and h > 0 and a > 0 and not l <= a <= h
        frame.loc[i, "flag_zero_turnover"] = (v == 0) if math.isfinite(v) else pd.NA
        frame.loc[i, "flag_negative_turnover"] = (v < 0) if math.isfinite(v) else pd.NA
        # Only the corrected row and its successor can lose a reference break.
        for j in (i, successors.get(i)):
            if j not in predecessors:
                continue
            reference, previous = frame.loc[j, "reference_price_raw"], frame.loc[predecessors[j], "close_price_raw"]
            if (pd.notna(reference) and pd.notna(previous) and reference > 0 and previous > 0
                    and not reference_changed(float(reference), float(previous))):
                frame.loc[j, "reset_break_candidate"] = False
                frame.loc[j, "reset_break_strong_gt_2pct"] = False
    return frame, {k: sorted(v) for k,v in ids.items()}
