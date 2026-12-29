from datetime import date, timedelta
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pakmarkets.price_eligibility import flat_range, observed_range, reference_changed
from pakmarkets.share_indicators import series_breaks, share_indicators

# Weekdays only, so each week ends with two closed days.
SESSIONS = [d for d in (date(2024, 1, 1) + timedelta(i) for i in range(60)) if d.weekday() < 5]


def history(count=30, idle=()):
    rows = []
    for i in range(count):
        close = rows[-1]["close"] if i in idle else 100. + i % 3
        rows.append(dict(symbol="ABC", trading_date=SESSIONS[i], open=close, high=close + (i not in idle),
                         low=close - (i not in idle), close=close, volume=0. if i in idle else 10.,
                         reference_price=rows[-1]["close"] if rows else None, price_basis="reported"))
    return rows


def test_closed_days_do_not_break_a_series():
    prices, volumes = series_breaks(history(), SESSIONS)
    assert prices == volumes == [True] + [False] * 29


def test_indicator_inputs_require_one_calendar_and_an_ordered_code():
    a, b = history(2)
    for quotes, days in (([a, b], SESSIONS[1:]), ([a], []), ([a, b], SESSIONS + [SESSIONS[0]]),
                         ([a, a], SESSIONS), ([b, a], SESSIONS), ([a, dict(b, symbol="Z")], SESSIONS)):
        with pytest.raises(ValueError):
            share_indicators(quotes, days)


def test_breaks():
    rows = history()
    del rows[5]
    rows[10]["reference_price"] -= .02
    rows[12]["reference_price"] -= .01
    rows[15]["price_basis"] = "placeholder price"
    rows[20]["close"] = 0.
    prices, volumes = series_breaks(rows, SESSIONS, reviewed_breaks=[rows[25]["trading_date"]])
    assert [i for i, x in enumerate(prices) if x] == [0, 5, 10, 15, 16, 20, 21, 25]
    assert [i for i, x in enumerate(volumes) if x] == [0, 5]


def test_untraded_day_is_flat_but_has_no_observed_range():
    idle, traded = history(6, idle=[5])[5], history(6)[5]
    idle["high"] = 0.
    assert flat_range(idle) == (idle["close"], idle["close"]) and not observed_range(idle)
    assert flat_range(traded) == (traded["high"], traded["low"]) and observed_range(traded)
    traded["high"] = 0.
    assert flat_range(traded) == (None, None) and not observed_range(traded)
    assert not reference_changed(None, 10.) and not reference_changed(10.01, 10.)


def test_measures_on_untraded_days():
    x = share_indicators(history(idle=[25]), SESSIONS)
    assert x["return_1"][25] == 0 and x["estimated_turnover"][25] == 0
    assert x["true_range"][25] == 0 and x["average_true_range_14"][25] is not None
    assert x["stochastic_k_14"][29] is not None and x["zero_volume_share_20"][29] == .05
    assert x["parkinson_volatility_20"][24] is not None and x["parkinson_volatility_20"][29] is None
    assert x["amihud_illiquidity_20"][29] is not None
    # Fewer than 10 of the last 20 days with a trade are too few.
    assert share_indicators(history(idle=range(8, 20)), SESSIONS)["amihud_illiquidity_20"][20] is None
