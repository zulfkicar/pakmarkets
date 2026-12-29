from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from pakmarkets.feature_engine_v1 import (
    FeatureEngineError,
    adx_wilder,
    amihud_illiquidity,
    assign_segments,
    close_location_value,
    garman_klass_volatility,
    lagged_change,
    parkinson_volatility,
    percentile_rank,
    rolling_drawdown,
    rolling_downside_deviation,
    rolling_excess_kurtosis,
    rolling_sample_excess_kurtosis,
    rolling_sample_skew,
    rolling_boolean_share,
    rolling_mean,
    rolling_root_mean_square,
    rolling_skew,
    rolling_std,
    rolling_zscore,
    rsi_wilder,
    seeded_ema,
    stochastic_k,
    true_range,
    wilder_smooth,
)


class FeatureEngineV1Tests(unittest.TestCase):
    def test_segment_boundaries_restart_lags_and_windows(self) -> None:
        assigned = assign_segments(
            ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
            boundary_flags=[[], [], ["RESET_CANDIDATE"], []],
        )
        self.assertEqual(assigned.segment_ids, (1, 1, 2, 2))
        self.assertEqual(assigned.boundary_reasons[0], ("SERIES_START",))
        changes = lagged_change(
            [10, 11, 100, 110], assigned.segment_ids, 1, mode="pct_change"
        )
        self.assertIsNone(changes[0])
        self.assertAlmostEqual(changes[1], 0.1)
        self.assertIsNone(changes[2])
        self.assertAlmostEqual(changes[3], 0.1)
        self.assertEqual(
            rolling_mean([10, 11, 100, 110], assigned.segment_ids, 2),
            [None, 10.5, None, 105.0],
        )

    def test_nonincreasing_key_requires_explicit_boundary(self) -> None:
        with self.assertRaisesRegex(FeatureEngineError, "non-increasing"):
            assign_segments(["b", "a"], boundary_flags=[[], []])
        result = assign_segments(["b", "a"], boundary_flags=[[], ["DUPLICATE_OR_REVISION"]])
        self.assertEqual(result.segment_ids, (1, 2))

    def test_lagged_change_modes_and_invalid_denominators(self) -> None:
        values = [10.0, 11.0, 0.0, -2.0]
        segments = [1, 1, 1, 1]
        self.assertEqual(
            lagged_change(values, segments, 1, mode="difference"),
            [None, 1.0, -11.0, -2.0],
        )
        changes = lagged_change(values, segments, 1, mode="pct_change")
        self.assertIsNone(changes[0])
        self.assertAlmostEqual(changes[1], 0.1)
        self.assertEqual(changes[2:], [-1.0, None])
        self.assertAlmostEqual(
            lagged_change(values, segments, 1, mode="log_change")[1],
            math.log(1.1),
        )
        self.assertIsNone(lagged_change(values, segments, 1, mode="log_change")[2])

    def test_rolling_moments_use_complete_population_windows(self) -> None:
        values = [1.0, 2.0, 3.0, 4.0]
        segments = [1, 1, 1, 1]
        self.assertAlmostEqual(rolling_std(values, segments, 4)[-1], math.sqrt(1.25))
        self.assertAlmostEqual(rolling_skew(values, segments, 4)[-1], 0.0)
        self.assertAlmostEqual(rolling_excess_kurtosis(values, segments, 4)[-1], -1.36)
        self.assertAlmostEqual(
            rolling_root_mean_square(values, segments, 4)[-1], math.sqrt(7.5)
        )
        self.assertEqual(
            rolling_boolean_share([True, False, True, False], segments, 4)[-1],
            0.5,
        )

    def test_downside_deviation_and_zscore_degenerate_rules(self) -> None:
        values = [-2.0, 1.0, -1.0, 2.0]
        segments = [1, 1, 1, 1]
        self.assertAlmostEqual(
            rolling_downside_deviation(values, segments, 4)[-1], math.sqrt(1.25)
        )
        self.assertAlmostEqual(
            rolling_zscore(values, segments, 4, ddof=1)[-1],
            2 / math.sqrt(10.0 / 3.0),
        )
        self.assertIsNone(rolling_zscore([1.0, 1.0], [1, 1], 2)[-1])

    def test_bias_corrected_sample_shape_statistics(self) -> None:
        values = [1.0, 2.0, 3.0, 4.0]
        segments = [1, 1, 1, 1]
        self.assertAlmostEqual(rolling_sample_skew(values, segments, 4)[-1], 0.0)
        self.assertAlmostEqual(
            rolling_sample_excess_kurtosis(values, segments, 4)[-1], -1.2
        )

    def test_seeded_ema_and_wilder_restart_after_missing_value(self) -> None:
        values = [1.0, 2.0, 3.0, 4.0, None, 10.0, 11.0, 12.0]
        segments = [1] * len(values)
        ema = seeded_ema(values, segments, 3)
        self.assertEqual(ema[:4], [None, None, 2.0, 3.0])
        self.assertEqual(ema[4:], [None, None, None, 11.0])
        wilder = wilder_smooth(values, segments, 3)
        self.assertAlmostEqual(wilder[3], 8.0 / 3.0)
        self.assertEqual(wilder[4:], [None, None, None, 11.0])

    def test_rsi_stochastic_and_true_range_hand_vectors(self) -> None:
        closes = [1.0, 2.0, 3.0, 2.0, 4.0]
        segments = [1] * len(closes)
        rsi = rsi_wilder(closes, segments, period=2)
        self.assertIsNone(rsi[1])
        self.assertAlmostEqual(rsi[2], 100.0)
        self.assertAlmostEqual(rsi[3], 50.0)
        highs = [2.0, 3.0, 4.0, 3.0, 5.0]
        lows = [0.0, 1.0, 2.0, 1.0, 3.0]
        stochastic = stochastic_k(highs, lows, closes, segments, period=3)
        self.assertAlmostEqual(stochastic[2], 75.0)
        ranges = true_range(highs, lows, closes, segments)
        self.assertEqual(ranges, [None, 2.0, 2.0, 2.0, 3.0])

    def test_stochastic_exact_endpoints_are_closed_interval(self) -> None:
        self.assertEqual(
            stochastic_k(
                [2.0, 2.0],
                [1.0, 1.0],
                [1.0, 2.0],
                [1, 1],
                period=1,
            ),
            [0.0, 100.0],
        )

    def test_stochastic_decimal_upper_endpoint_roundoff_is_clamped(self) -> None:
        high = 87.09
        low = 40.33
        unclamped = 100.0 * (high - low) / (high - low)
        self.assertGreater(unclamped, 100.0)
        self.assertEqual(
            stochastic_k([high], [low], [high], [1], period=1),
            [100.0],
        )

    def test_bounded_roundoff_clamps_do_not_hide_invalid_ohlc_inputs(self) -> None:
        self.assertGreater(
            stochastic_k([10.0], [1.0], [11.0], [1], period=1)[0],
            100.0,
        )
        self.assertLess(close_location_value([10.0], [1.0], [0.0])[0], -1.0)

    def test_range_volatility_drawdown_and_close_location(self) -> None:
        opens = [10.0, 10.0]
        highs = [12.0, 11.0]
        lows = [9.0, 8.0]
        closes = [11.0, 9.0]
        segments = [1, 1]
        park = parkinson_volatility(highs, lows, segments, 2)[-1]
        self.assertIsNotNone(park)
        gk = garman_klass_volatility(opens, highs, lows, closes, segments, 2)[-1]
        self.assertIsNotNone(gk)
        self.assertEqual(rolling_drawdown(closes, segments, 2), [None, 9.0 / 11.0 - 1.0])
        self.assertAlmostEqual(close_location_value(highs, lows, closes)[0], 1.0 / 3.0)
        self.assertAlmostEqual(close_location_value(highs, lows, closes)[1], -1.0 / 3.0)

    def test_adx_is_bounded_and_prefix_invariant(self) -> None:
        highs = [float(value + 2) for value in range(40)]
        lows = [float(value) for value in range(40)]
        closes = [float(value + 1) for value in range(40)]
        segments = [1] * 40
        full = adx_wilder(highs, lows, closes, segments, period=5)
        prefix = adx_wilder(highs[:25], lows[:25], closes[:25], segments[:25], period=5)
        self.assertEqual(prefix, full[:25])
        self.assertTrue(all(value is None or 0.0 <= value <= 100.0 for value in full))

    def test_adx_and_close_location_endpoint_roundoff_are_clamped(self) -> None:
        adx = adx_wilder(
            [33.06, 45.15],
            [5.0, 26.52],
            [23.27, 33.33],
            [1, 1],
            period=1,
        )
        self.assertEqual(adx[-1], 100.0)

        high = 0.15
        low = 0.01
        unclamped = (2.0 * low - high - low) / (high - low)
        self.assertLess(unclamped, -1.0)
        self.assertEqual(close_location_value([high], [low], [low]), [-1.0])

    def test_amihud_averages_over_traded_days(self) -> None:
        returns, turnovers, segments = [None, .02, 0., .03], [100., 200., 0., 300.], [1] * 4
        result = amihud_illiquidity(returns, turnovers, segments, size=3, minimum=2)
        self.assertEqual(result[:3], [None] * 3)
        self.assertAlmostEqual(result[3], .0001)
        self.assertEqual(amihud_illiquidity(returns, turnovers, segments, size=3, minimum=3), [None] * 4)

    def test_percentile_midrank_is_date_local_and_missing_safe(self) -> None:
        self.assertEqual(percentile_rank([10.0, 20.0, 20.0, None]), [0.0, 0.75, 0.75, None])
        self.assertEqual(percentile_rank([10.0]), [None])


if __name__ == "__main__":
    unittest.main()
