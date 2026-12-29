"""Apply explicitly reviewed source corrections without changing the raw archive."""
from decimal import Decimal
import math
from .price_eligibility import reference_changed

KEYS = ["source_row_ordinal", "source_symbol", "trading_date"]
FIELDS = {"open_price_raw", "high_price_raw", "low_price_raw", "close_price_raw",
          "average_price_raw", "traded_volume_shares_raw", "reference_price_raw"}


def apply_public_corrections(source, journal):
    """Return a corrected copy keyed by public symbol and date."""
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
    for r in changes.itertuples():
        k=r.symbol,r.trading_date
        if r.field not in allowed or k not in frame.index:
            raise ValueError('Unknown field or source key')
        if frame.at[k,r.field]!=r.original_value or not math.isfinite(r.corrected_value):
            raise ValueError('Original mismatch or invalid correction')
        frame.at[k,r.field]=r.corrected_value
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
