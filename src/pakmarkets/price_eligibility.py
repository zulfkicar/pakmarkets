"""Check prices, daily ranges, reported trades and changes in the reference price.

Each row is a dictionary with the columns of the daily share prices.
"""
from math import isfinite

# One paisa is rounding. A larger difference shows a dividend, bonus or other change.
REFERENCE_TOLERANCE = 0.0105
FILLED = 'high and low filled with close'
PLACEHOLDER = 'placeholder price'
REPLACED = frozenset({'placeholder replaced with PSX close', 'wrong price replaced with PSX close'})


def positive_price(value):
    return value is not None and isfinite(value) and value > 0


def recorded_trade(row):
    return positive_price(row.get('close')) and positive_price(row.get('volume'))


def reference_changed(reference, previous_close):
    """Whether the exchange changed the price from which the day is measured."""
    return (positive_price(reference) and positive_price(previous_close)
            and abs(reference - previous_close) > REFERENCE_TOLERANCE)


def range_valid(row, *, close=False, open=False):
    high, low = row.get('high'), row.get('low')
    if not positive_price(high) or not positive_price(low) or high < low:
        return False
    return all(positive_price(row.get(name)) and low <= row[name] <= high
               for name, required in [('close', close), ('open', open)] if required)


def flat_range(row, *, close=False):
    """High and low for true range, the stochastic measures and the directional index.

    A day without a trade counts as flat, with both equal to the close.
    """
    if row.get('volume') == 0:
        return (row['close'], row['close']) if positive_price(row.get('close')) else (None, None)
    return (row['high'], row['low']) if range_valid(row, close=close) else (None, None)


def observed_range(row, *, close=False, open=False):
    """Whether a trade set the high and low. Range volatility leaves out all other days."""
    return positive_price(row.get('volume')) and range_valid(row, close=close, open=open)


KIBOR_INFORMATIONAL_FLAGS = frozenset({
    'registered_overprint_glyph_collapse', 'registered_en_dash_tenor_decode',
    'non_two_decimal_bid_precision', 'non_two_decimal_offer_precision',
})
AUCTION_RATIO_INFORMATIONAL_FLAGS = frozenset({
    'formula_cached_auction_date', 'maturity_before_auction', 'maturity_before_issue',
    'maturity_tenor_mismatch', 'suspected_century_error_maturity_date',
    'source_total_label_not_stated', 'coupon_schedule_effective_date_not_stated',
})


def blocking_flags(flags, informational):
    """Block records with missing flags or warnings outside the informational list."""
    return flags is None or bool(set(flags) - informational)


def temporal_ranges(highs, lows, closes, breaks, invalid, *, period=14):
    """TR uses today's H/L and yesterday's close; ADX also uses prior H/L.

    Null terms reset recursive seeds. Invalid rows are never skipped, and no
    current-close containment test is imposed on an overnight range formula.
    """
    import numpy as np
    from .feature_engine_v1 import wilder_smooth
    h, l, c = [np.asarray(x, dtype=float) for x in (highs, lows, closes)]
    n = len(c)
    if any(len(x) != n for x in (h, l, breaks, invalid)):
        raise ValueError('Range dependency lengths differ')
    hl = np.isfinite(h) & np.isfinite(l) & (h > 0) & (l > 0) & (h >= l)
    close = np.isfinite(c) & (c > 0)
    tr, plus, minus = [None]*n, [None]*n, [None]*n
    starts = np.asarray(breaks, dtype=bool).copy()
    if n:
        starts[0] = True
    segments = np.cumsum(starts).tolist()
    for i in range(1, n):
        if starts[i] or invalid[i] or invalid[i-1] or not hl[i] or not close[i-1]:
            continue
        tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
        if hl[i-1]:
            up, down = h[i]-h[i-1], l[i-1]-l[i]
            plus[i] = float(up) if up > down and up > 0 else 0.0
            minus[i] = float(down) if down > up and down > 0 else 0.0
    atr = wilder_smooth(tr, segments, period)
    # All three ADX components must share the same complete term window.
    directional_tr = [t if p is not None else None for t, p in zip(tr, plus)]
    st = wilder_smooth(directional_tr, segments, period)
    sp = wilder_smooth(plus, segments, period)
    sm = wilder_smooth(minus, segments, period)
    dx = [None if t is None or p is None or m is None or t <= 0 else
          (0.0 if p+m == 0 else 100.0*abs(p-m)/(p+m)) for t,p,m in zip(st,sp,sm)]
    return tr, atr, wilder_smooth(dx, segments, period)
