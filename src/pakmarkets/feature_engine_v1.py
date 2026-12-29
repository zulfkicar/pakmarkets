"""Calculate indicators for ordered observations in PakMarkets V1.

Pass observations in order and supply a segment ID for each row.
Rolling and lagged calculations require finite inputs within one segment.
Begin a new segment at a missing session, a change in security or a price reset.
Weekends and holidays do not begin a segment.

Choose eligible rows before calling these functions. For share prices,
share_indicators.py does this and calculates all share measures.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TypeAlias


ENGINE_VERSION = "V1"
Number: TypeAlias = int | float
MaybeFloat: TypeAlias = float | None


class FeatureEngineError(ValueError):
    """Invalid input to an indicator calculation."""


@dataclass(frozen=True)
class SegmentResult:
    """Result of assigning continuity segments to ordered observations."""

    segment_ids: tuple[int, ...]
    boundary_reasons: tuple[tuple[str, ...], ...]


def _finite(value: Number | None) -> bool:
    return value is not None and math.isfinite(float(value))


def _clamp_finite_closed_interval(
    value: float, lower: float, upper: float
) -> float:
    """Clamp rounding errors to the interval after validating the inputs.
    """

    if not math.isfinite(value):
        return value
    return min(max(value, lower), upper)


def _validate_parallel(*values: Sequence[object]) -> int:
    if not values:
        raise FeatureEngineError("at least one sequence is required")
    length = len(values[0])
    if any(len(value) != length for value in values[1:]):
        raise FeatureEngineError("parallel sequences must have equal length")
    return length


def assign_segments(
    ordered_keys: Sequence[str],
    *,
    boundary_flags: Sequence[Iterable[str]],
) -> SegmentResult:
    """Assign monotonically increasing segments using predeclared boundaries.

    ``boundary_flags[i]`` describes why row ``i`` begins a new segment.  The
    first row always begins segment 1 and is labelled ``SERIES_START`` when no
    other reason was supplied.  Keys must be strictly increasing within a
    segment; a duplicate or reversal is rejected instead of silently sorted.
    """

    length = _validate_parallel(ordered_keys, boundary_flags)
    if length == 0:
        return SegmentResult((), ())

    segment = 0
    segment_ids: list[int] = []
    reasons_out: list[tuple[str, ...]] = []
    previous_key: str | None = None
    for index, (key, supplied) in enumerate(zip(ordered_keys, boundary_flags)):
        if not isinstance(key, str) or not key:
            raise FeatureEngineError(f"ordered_keys[{index}] must be non-empty text")
        reasons = tuple(sorted(set(str(item) for item in supplied if str(item))))
        if previous_key is not None and key <= previous_key and not reasons:
            raise FeatureEngineError(
                "non-increasing ordered key must be an explicit continuity boundary"
            )
        if index == 0:
            segment = 1
            if not reasons:
                reasons = ("SERIES_START",)
        elif reasons:
            segment += 1
        segment_ids.append(segment)
        reasons_out.append(reasons)
        previous_key = key
    return SegmentResult(tuple(segment_ids), tuple(reasons_out))


def _window(
    values: Sequence[Number | None],
    segments: Sequence[object],
    end: int,
    size: int,
) -> list[float] | None:
    if size < 1:
        raise FeatureEngineError("window size must be >= 1")
    start = end - size + 1
    if start < 0:
        return None
    segment = segments[end]
    if any(segments[index] != segment for index in range(start, end + 1)):
        return None
    selected = values[start : end + 1]
    if any(not _finite(value) for value in selected):
        return None
    return [float(value) for value in selected if value is not None]


def lagged_change(
    values: Sequence[Number | None],
    segments: Sequence[object],
    lag: int,
    *,
    mode: str,
) -> list[MaybeFloat]:
    """Return difference, ratio change, or log change at an observation lag."""

    _validate_parallel(values, segments)
    if lag < 1:
        raise FeatureEngineError("lag must be >= 1")
    if mode not in {"difference", "pct_change", "log_change"}:
        raise FeatureEngineError(f"unsupported lagged-change mode {mode!r}")
    result: list[MaybeFloat] = []
    for index, current in enumerate(values):
        prior_index = index - lag
        if (
            prior_index < 0
            or segments[index] != segments[prior_index]
            or not _finite(current)
            or not _finite(values[prior_index])
        ):
            result.append(None)
            continue
        current_value = float(current)
        prior_value = float(values[prior_index])
        if mode == "difference":
            result.append(current_value - prior_value)
        elif prior_value == 0.0:
            result.append(None)
        elif mode == "pct_change":
            result.append((current_value / prior_value) - 1.0)
        elif current_value <= 0.0 or prior_value <= 0.0:
            result.append(None)
        else:
            result.append(math.log(current_value / prior_value))
    return result


def rolling_mean(
    values: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    _validate_parallel(values, segments)
    return [
        None if (window := _window(values, segments, index, size)) is None else math.fsum(window) / size
        for index in range(len(values))
    ]


def rolling_sum(
    values: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    _validate_parallel(values, segments)
    return [
        None if (window := _window(values, segments, index, size)) is None else math.fsum(window)
        for index in range(len(values))
    ]


def rolling_std(
    values: Sequence[Number | None],
    segments: Sequence[object],
    size: int,
    *,
    ddof: int = 0,
) -> list[MaybeFloat]:
    _validate_parallel(values, segments)
    if ddof < 0 or size <= ddof:
        raise FeatureEngineError("rolling standard deviation requires size > ddof >= 0")
    result: list[MaybeFloat] = []
    for index in range(len(values)):
        window = _window(values, segments, index, size)
        if window is None:
            result.append(None)
            continue
        mean = math.fsum(window) / size
        variance = math.fsum((value - mean) ** 2 for value in window) / (size - ddof)
        result.append(math.sqrt(max(variance, 0.0)))
    return result


def rolling_root_mean_square(
    values: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    """Square root of the complete-window mean squared value."""

    _validate_parallel(values, segments)
    result: list[MaybeFloat] = []
    for index in range(len(values)):
        window = _window(values, segments, index, size)
        result.append(
            None
            if window is None
            else math.sqrt(max(math.fsum(value * value for value in window) / size, 0.0))
        )
    return result


def rolling_downside_deviation(
    values: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    """RMS of ``min(value, 0)`` over a complete window."""

    _validate_parallel(values, segments)
    result: list[MaybeFloat] = []
    for index in range(len(values)):
        window = _window(values, segments, index, size)
        result.append(
            None
            if window is None
            else math.sqrt(
                max(
                    math.fsum(min(value, 0.0) ** 2 for value in window) / size,
                    0.0,
                )
            )
        )
    return result


def rolling_zscore(
    values: Sequence[Number | None],
    segments: Sequence[object],
    size: int,
    *,
    ddof: int = 0,
) -> list[MaybeFloat]:
    """Subtract the window mean and divide by the standard deviation."""

    means = rolling_mean(values, segments, size)
    deviations = rolling_std(values, segments, size, ddof=ddof)
    result: list[MaybeFloat] = []
    for value, mean, deviation in zip(values, means, deviations):
        if not _finite(value) or mean is None or deviation is None or deviation == 0.0:
            result.append(None)
        else:
            result.append((float(value) - mean) / deviation)
    return result


def rolling_boolean_share(
    values: Sequence[bool | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    """Share of true values; nulls make the complete window ineligible."""

    _validate_parallel(values, segments)
    numeric: list[MaybeFloat] = [
        None if value is None else (1.0 if value else 0.0) for value in values
    ]
    return rolling_mean(numeric, segments, size)


def rolling_skew(
    values: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    """Population standardized third central moment; zero variance is null."""

    _validate_parallel(values, segments)
    result: list[MaybeFloat] = []
    for index in range(len(values)):
        window = _window(values, segments, index, size)
        if window is None:
            result.append(None)
            continue
        mean = math.fsum(window) / size
        m2 = math.fsum((value - mean) ** 2 for value in window) / size
        if m2 <= 0.0:
            result.append(None)
            continue
        m3 = math.fsum((value - mean) ** 3 for value in window) / size
        result.append(m3 / (m2 ** 1.5))
    return result


def rolling_sample_skew(
    values: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    """Bias-corrected Fisher-Pearson sample skewness."""

    _validate_parallel(values, segments)
    if size < 3:
        raise FeatureEngineError("sample skew requires a window of at least 3")
    result: list[MaybeFloat] = []
    for index in range(len(values)):
        window = _window(values, segments, index, size)
        if window is None:
            result.append(None)
            continue
        mean = math.fsum(window) / size
        variance = math.fsum((value - mean) ** 2 for value in window) / (size - 1)
        if variance <= 0.0:
            result.append(None)
            continue
        standard_deviation = math.sqrt(variance)
        cube_sum = math.fsum(
            ((value - mean) / standard_deviation) ** 3 for value in window
        )
        result.append(size * cube_sum / ((size - 1) * (size - 2)))
    return result


def rolling_excess_kurtosis(
    values: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    """Population standardized fourth moment less three; zero variance is null."""

    _validate_parallel(values, segments)
    result: list[MaybeFloat] = []
    for index in range(len(values)):
        window = _window(values, segments, index, size)
        if window is None:
            result.append(None)
            continue
        mean = math.fsum(window) / size
        m2 = math.fsum((value - mean) ** 2 for value in window) / size
        if m2 <= 0.0:
            result.append(None)
            continue
        m4 = math.fsum((value - mean) ** 4 for value in window) / size
        result.append((m4 / (m2 * m2)) - 3.0)
    return result


def rolling_sample_excess_kurtosis(
    values: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    """Bias-corrected Fisher sample excess kurtosis."""

    _validate_parallel(values, segments)
    if size < 4:
        raise FeatureEngineError("sample excess kurtosis requires a window of at least 4")
    result: list[MaybeFloat] = []
    for index in range(len(values)):
        window = _window(values, segments, index, size)
        if window is None:
            result.append(None)
            continue
        mean = math.fsum(window) / size
        m2 = math.fsum((value - mean) ** 2 for value in window) / size
        if m2 <= 0.0:
            result.append(None)
            continue
        m4 = math.fsum((value - mean) ** 4 for value in window) / size
        biased_excess = (m4 / (m2 * m2)) - 3.0
        result.append(
            ((size - 1) / ((size - 2) * (size - 3)))
            * ((size + 1) * biased_excess + 6.0)
        )
    return result


def seeded_ema(
    values: Sequence[Number | None],
    segments: Sequence[object],
    span: int,
) -> list[MaybeFloat]:
    """EMA seeded by the first complete simple mean in each segment."""

    _validate_parallel(values, segments)
    if span < 1:
        raise FeatureEngineError("EMA span must be >= 1")
    alpha = 2.0 / (span + 1.0)
    result: list[MaybeFloat] = [None] * len(values)
    state: float | None = None
    active_segment: object | None = None
    for index, value in enumerate(values):
        segment = segments[index]
        if segment != active_segment:
            state = None
            active_segment = segment
        if not _finite(value):
            state = None
            continue
        if state is None:
            seed = _window(values, segments, index, span)
            if seed is None:
                continue
            state = math.fsum(seed) / span
        else:
            state = alpha * float(value) + (1.0 - alpha) * state
        result[index] = state
    return result


def wilder_smooth(
    values: Sequence[Number | None],
    segments: Sequence[object],
    period: int,
) -> list[MaybeFloat]:
    """Wilder moving average seeded by a complete arithmetic mean."""

    _validate_parallel(values, segments)
    if period < 1:
        raise FeatureEngineError("Wilder period must be >= 1")
    result: list[MaybeFloat] = [None] * len(values)
    state: float | None = None
    active_segment: object | None = None
    for index, value in enumerate(values):
        segment = segments[index]
        if segment != active_segment:
            state = None
            active_segment = segment
        if not _finite(value):
            state = None
            continue
        if state is None:
            seed = _window(values, segments, index, period)
            if seed is None:
                continue
            state = math.fsum(seed) / period
        else:
            state = ((period - 1.0) * state + float(value)) / period
        result[index] = state
    return result


def rsi_wilder(
    closes: Sequence[Number | None],
    segments: Sequence[object],
    period: int = 14,
) -> list[MaybeFloat]:
    _validate_parallel(closes, segments)
    changes = lagged_change(closes, segments, 1, mode="difference")
    gains = [None if change is None else max(change, 0.0) for change in changes]
    losses = [None if change is None else max(-change, 0.0) for change in changes]
    avg_gain = wilder_smooth(gains, segments, period)
    avg_loss = wilder_smooth(losses, segments, period)
    result: list[MaybeFloat] = []
    for gain, loss in zip(avg_gain, avg_loss):
        if gain is None or loss is None:
            result.append(None)
        elif loss == 0.0 and gain == 0.0:
            result.append(50.0)
        elif loss == 0.0:
            result.append(100.0)
        else:
            result.append(100.0 - (100.0 / (1.0 + gain / loss)))
    return result


def stochastic_k(
    highs: Sequence[Number | None],
    lows: Sequence[Number | None],
    closes: Sequence[Number | None],
    segments: Sequence[object],
    period: int = 14,
) -> list[MaybeFloat]:
    _validate_parallel(highs, lows, closes, segments)
    result: list[MaybeFloat] = []
    for index, close in enumerate(closes):
        high_window = _window(highs, segments, index, period)
        low_window = _window(lows, segments, index, period)
        if high_window is None or low_window is None or not _finite(close):
            result.append(None)
            continue
        highest = max(high_window)
        lowest = min(low_window)
        denominator = highest - lowest
        if denominator <= 0.0:
            result.append(None)
            continue
        close_value = float(close)
        value = 100.0 * (close_value - lowest) / denominator
        result.append(
            _clamp_finite_closed_interval(value, 0.0, 100.0)
            if lowest <= close_value <= highest
            else value
        )
    return result


def true_range(
    highs: Sequence[Number | None],
    lows: Sequence[Number | None],
    closes: Sequence[Number | None],
    segments: Sequence[object],
) -> list[MaybeFloat]:
    _validate_parallel(highs, lows, closes, segments)
    result: list[MaybeFloat] = []
    for index, (high, low) in enumerate(zip(highs, lows)):
        if (not _finite(high) or not _finite(low) or float(high) <= 0
                or float(low) <= 0 or float(high) < float(low)):
            result.append(None)
            continue
        if index == 0 or segments[index] != segments[index - 1] or not _finite(closes[index - 1]) or float(closes[index - 1]) <= 0:
            # True range needs a previous close within this segment.
            result.append(None)
            continue
        prior_close = float(closes[index - 1])
        result.append(
            max(
                float(high) - float(low),
                abs(float(high) - prior_close),
                abs(float(low) - prior_close),
            )
        )
    return result


def adx_wilder(
    highs: Sequence[Number | None],
    lows: Sequence[Number | None],
    closes: Sequence[Number | None],
    segments: Sequence[object],
    period: int = 14,
) -> list[MaybeFloat]:
    _validate_parallel(highs, lows, closes, segments)
    tr = true_range(highs, lows, closes, segments)
    plus_dm: list[MaybeFloat] = [None]
    minus_dm: list[MaybeFloat] = [None]
    for index in range(1, len(highs)):
        if (
            segments[index] != segments[index - 1]
            or not _finite(highs[index])
            or not _finite(highs[index - 1])
            or not _finite(lows[index])
            or not _finite(lows[index - 1])
        ):
            plus_dm.append(None)
            minus_dm.append(None)
            continue
        up = float(highs[index]) - float(highs[index - 1])
        down = float(lows[index - 1]) - float(lows[index])
        plus_dm.append(up if up > down and up > 0.0 else 0.0)
        minus_dm.append(down if down > up and down > 0.0 else 0.0)
    smoothed_tr = wilder_smooth(tr, segments, period)
    smoothed_plus = wilder_smooth(plus_dm, segments, period)
    smoothed_minus = wilder_smooth(minus_dm, segments, period)
    dx: list[MaybeFloat] = []
    for tr_value, plus_value, minus_value in zip(smoothed_tr, smoothed_plus, smoothed_minus):
        if tr_value is None or plus_value is None or minus_value is None or tr_value <= 0.0:
            dx.append(None)
            continue
        plus_di = 100.0 * plus_value / tr_value
        minus_di = 100.0 * minus_value / tr_value
        denominator = plus_di + minus_di
        value = (
            0.0
            if denominator == 0.0
            else 100.0 * abs(plus_di - minus_di) / denominator
        )
        dx.append(_clamp_finite_closed_interval(value, 0.0, 100.0))
    return [
        None
        if value is None
        else _clamp_finite_closed_interval(value, 0.0, 100.0)
        for value in wilder_smooth(dx, segments, period)
    ]


def rolling_drawdown(
    closes: Sequence[Number | None], segments: Sequence[object], size: int
) -> list[MaybeFloat]:
    """Current close divided by the trailing peak less one."""

    _validate_parallel(closes, segments)
    result: list[MaybeFloat] = []
    for index in range(len(closes)):
        window = _window(closes, segments, index, size)
        if window is None or (peak := max(window)) <= 0.0:
            result.append(None)
        else:
            result.append(window[-1] / peak - 1.0)
    return result


def parkinson_volatility(
    highs: Sequence[Number | None],
    lows: Sequence[Number | None],
    segments: Sequence[object],
    size: int,
) -> list[MaybeFloat]:
    _validate_parallel(highs, lows, segments)
    terms: list[MaybeFloat] = []
    for high, low in zip(highs, lows):
        if not _finite(high) or not _finite(low) or float(high) <= 0.0 or float(low) <= 0.0 or float(high) < float(low):
            terms.append(None)
        else:
            terms.append(math.log(float(high) / float(low)) ** 2)
    means = rolling_mean(terms, segments, size)
    scale = 1.0 / (4.0 * math.log(2.0))
    return [None if value is None else math.sqrt(max(scale * value, 0.0)) for value in means]


def garman_klass_volatility(
    opens: Sequence[Number | None],
    highs: Sequence[Number | None],
    lows: Sequence[Number | None],
    closes: Sequence[Number | None],
    segments: Sequence[object],
    size: int,
) -> list[MaybeFloat]:
    _validate_parallel(opens, highs, lows, closes, segments)
    terms: list[MaybeFloat] = []
    coefficient = 2.0 * math.log(2.0) - 1.0
    for open_value, high, low, close in zip(opens, highs, lows, closes):
        if (
            not _finite(open_value)
            or not _finite(high)
            or not _finite(low)
            or not _finite(close)
            or min(float(open_value), float(high), float(low), float(close)) <= 0.0
            or float(high) < float(low)
        ):
            terms.append(None)
            continue
        range_term = 0.5 * math.log(float(high) / float(low)) ** 2
        close_term = coefficient * math.log(float(close) / float(open_value)) ** 2
        terms.append(range_term - close_term)
    means = rolling_mean(terms, segments, size)
    return [None if value is None or value < 0.0 else math.sqrt(value) for value in means]


def amihud_illiquidity(
    returns: Sequence[Number | None],
    turnovers: Sequence[Number | None],
    segments: Sequence[object],
    size: int = 20,
    minimum: int = 10,
) -> list[MaybeFloat]:
    """Mean of abs(return) / turnover over the traded days of each window."""

    _validate_parallel(returns, turnovers, segments)
    result: list[MaybeFloat] = []
    for index in range(len(returns)):
        window = _window(returns, segments, index, size)
        if window is None:
            result.append(None)
            continue
        traded = turnovers[index - size + 1 : index + 1]
        terms = [abs(change) / float(value) for change, value in zip(window, traded) if _finite(value) and value > 0]
        result.append(math.fsum(terms) / len(terms) if len(terms) >= minimum else None)
    return result


def close_location_value(
    highs: Sequence[Number | None],
    lows: Sequence[Number | None],
    closes: Sequence[Number | None],
) -> list[MaybeFloat]:
    _validate_parallel(highs, lows, closes)
    result: list[MaybeFloat] = []
    for high, low, close in zip(highs, lows, closes):
        if not _finite(high) or not _finite(low) or not _finite(close):
            result.append(None)
            continue
        high_value = float(high)
        low_value = float(low)
        close_value = float(close)
        denominator = high_value - low_value
        if denominator <= 0.0:
            result.append(None)
            continue
        value = (2.0 * close_value - high_value - low_value) / denominator
        result.append(
            _clamp_finite_closed_interval(value, -1.0, 1.0)
            if low_value <= close_value <= high_value
            else value
        )
    return result


def percentile_rank(values: Sequence[Number | None]) -> list[MaybeFloat]:
    """Midrank percentile in [0, 1], with smallest 0 and largest 1."""

    finite = [(index, float(value)) for index, value in enumerate(values) if _finite(value)]
    result: list[MaybeFloat] = [None] * len(values)
    if len(finite) < 2:
        return result
    ordered = sorted(finite, key=lambda item: (item[1], item[0]))
    count = len(ordered)
    cursor = 0
    while cursor < count:
        end = cursor + 1
        while end < count and ordered[end][1] == ordered[cursor][1]:
            end += 1
        # Average one-based rank normalized so the extrema are exactly 0/1.
        midrank = ((cursor + 1) + end) / 2.0
        percentile = (midrank - 1.0) / (count - 1.0)
        for position in range(cursor, end):
            result[ordered[position][0]] = percentile
        cursor = end
    return result


def require_finite_outputs(values: Sequence[Number | None], *, label: str) -> None:
    """Reject nonfinite results."""

    for index, value in enumerate(values):
        if value is not None and not math.isfinite(float(value)):
            raise FeatureEngineError(f"{label}[{index}] is non-finite")
