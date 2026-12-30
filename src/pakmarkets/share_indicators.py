"""Calculate the share indicators of one stock code from its daily quotations."""
from .adjusted_history import trading_day
from .feature_engine_v1 import (
    amihud_illiquidity, close_location_value, garman_klass_volatility, lagged_change,
    parkinson_volatility, rolling_boolean_share, rolling_downside_deviation, rolling_drawdown,
    rolling_mean, rolling_sample_excess_kurtosis, rolling_sample_skew, rolling_std, rsi_wilder,
    seeded_ema, stochastic_k)
from .price_eligibility import (
    FILLED, PLACEHOLDER, flat_range, observed_range, positive_price, range_valid, reference_changed,
    temporal_ranges)


def series_breaks(rows, sessions, *, reviewed_breaks=()):
    """Return the rows that begin a new price series and a new volume series.

    ``sessions`` holds every trading day, so only a missing quotation breaks a
    series, never a weekend or a holiday. ``reviewed_breaks`` holds dates on
    which other records show a false price.
    """
    calendar = sorted(sessions)
    number = {day: i for i, day in enumerate(calendar)}
    if len(calendar) != len(number) or not rows:
        raise ValueError("Supply quotations and a calendar without duplicate dates")
    reviewed, prices, volumes = set(reviewed_breaks), [], []
    for i, row in enumerate(rows):
        day, before = trading_day(row), rows[i - 1] if i else None
        if day not in number or row["symbol"] != rows[0]["symbol"]:
            raise ValueError("Every quotation must be for the same code on a listed session")
        distance = number[day] - number[trading_day(before)] if before else None
        if distance is not None and distance <= 0:
            raise ValueError("Expected one quotation per date in increasing order")
        volumes.append(distance != 1)
        if volumes[-1]:
            prices.append(True)
            continue
        false = [r.get("price_basis") == PLACEHOLDER for r in (before, row)]
        prices.append(not positive_price(row["close"]) or not positive_price(before["close"])
                      or false[0] != false[1] or all(false) and row["close"] != before["close"]
                      or reference_changed(row.get("reference_price"), before["close"]) or day in reviewed)
    return prices, volumes


def share_indicators(rows, sessions, *, reviewed_breaks=()):
    """Return one list per column of the default share indicators."""
    breaks, volume_breaks = series_breaks(rows, sessions, reviewed_breaks=reviewed_breaks)
    series, volume_series = [], []
    for i, starts in enumerate(zip(breaks, volume_breaks)):
        for out, start in zip((series, volume_series), starts):
            out.append((out[-1] if i else 0) + start)
    close = [r["close"] if positive_price(r["close"]) else None for r in rows]
    log_return = lagged_change(close, series, 1, mode="log_change")
    x = dict(return_1=lagged_change(close, series, 1, mode="pct_change"), log_return_1=log_return)
    for lag in (5, 20, 60):
        x[f"log_return_{lag}"] = lagged_change(close, series, lag, mode="log_change")

    def ratio(top, bottom):
        return [None if a is None or b is None else a / b - 1 for a, b in zip(top, bottom)]

    for size in (5, 20, 60):
        x[f"sma_gap_{size}"] = ratio(close, rolling_mean(close, series, size))
    fast, slow = seeded_ema(close, series, 12), seeded_ema(close, series, 26)
    x["ema_gap_ratio"] = ratio(fast, slow)
    x["macd"] = [None if a is None or b is None else a - b for a, b in zip(fast, slow)]
    x["macd_signal_9"] = seeded_ema(x["macd"], series, 9)
    x["rsi_14"] = rsi_wilder(close, series)
    x["volatility_20"] = rolling_std(log_return, series, 20, ddof=1)
    x["downside_volatility_20"] = rolling_downside_deviation(log_return, series, 20)
    x["return_skew_60"] = rolling_sample_skew(log_return, series, 60)
    x["excess_kurtosis_60"] = rolling_sample_excess_kurtosis(log_return, series, 60)
    x["drawdown_60"] = rolling_drawdown(close, series, 60)
    x["unchanged_share_20"] = rolling_boolean_share([None if r is None else r == 0 for r in x["return_1"]], series, 20)

    # A day without a trade is flat in these measures.
    high, low = zip(*(flat_range(r, close=True) for r in rows))
    x["stochastic_k_14"] = stochastic_k(high, low, close, series)
    x["stochastic_d_3"] = rolling_mean(x["stochastic_k_14"], series, 3)
    high, low = zip(*(flat_range(r) for r in rows))
    x["true_range"], x["average_true_range_14"], x["adx_14"] = temporal_ranges(
        high, low, close, breaks, [False] * len(rows))

    # These need a traded range on all 20 days.
    high, low = zip(*((r["high"], r["low"]) if observed_range(r) else (None, None) for r in rows))
    x["parkinson_volatility_20"] = parkinson_volatility(high, low, series, 20)
    prices = [[r[k] if observed_range(r, close=True, open=True) else None for r in rows]
              for k in ("open", "high", "low", "close")]
    x["garman_klass_volatility_20"] = garman_klass_volatility(*prices, series, 20)
    # A high or low filled with the close says nothing about the position in the range.
    high, low, last = zip(*((r["high"], r["low"], r["close"])
                            if range_valid(r, close=True) and r.get("price_basis") not in {FILLED, "PSX corrected inactive rate"}
                            else (None, None, None) for r in rows))
    x["close_position"] = close_location_value(high, low, last)

    # Nothing is traded on a day without a trade, even when the close is missing.
    turnover = [0.0 if r["volume"] == 0 else c * r["volume"] if c else None for r, c in zip(rows, close)]
    x["estimated_turnover"] = turnover
    x["average_turnover_20"] = rolling_mean([t if c else None for t, c in zip(turnover, close)], series, 20)
    x["amihud_illiquidity_20"] = amihud_illiquidity(x["return_1"], turnover, series)
    x["zero_volume_share_20"] = rolling_boolean_share([r["volume"] == 0 for r in rows], volume_series, 20)
    return x
