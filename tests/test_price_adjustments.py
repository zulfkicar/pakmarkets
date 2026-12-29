from datetime import date, datetime
from decimal import Decimal as D
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pakmarkets.price_adjustments import ActionEvent, adjusted_price_rows, gross_wealth_factor


def event(**changes):
    fields = dict(event_id="split", symbol="ABC", effective_date=date(2024, 1, 3),
                  cum_date=date(2024, 1, 2), cum_close=D(100), share_multiplier=D(2),
                  source_basis="quoted_unadjusted")
    fields.update(changes)
    return ActionEvent(**fields)


def row(day, close, volume=100, reference=None, **changes):
    fields = dict(symbol="ABC", trading_date=datetime(2024, 1, day), open=float(close), high=float(close),
                  low=float(close), close=float(close), volume=float(volume),
                  reference_price=float(close if reference is None else reference), price_basis="reported")
    fields.update(changes)
    return fields


class PriceAdjustmentTests(unittest.TestCase):
    def test_wealth_accepts_event_iterators_and_rejects_ambiguous_chains(self):
        cash = event(event_id="cash", share_multiplier=D(1), cash_per_old_share=D(3))
        split = event(effective_date=date(2024,1,5), cum_date=date(2024,1,4), cum_close=D(97))
        self.assertEqual(gross_wealth_factor(iter([cash,split]),D(100),D(50)),D("1.03"))
        for chain in ([split,cash], [cash,cash], [cash,event(symbol="OTHER",effective_date=date(2024,1,4))]):
            with self.assertRaises(ValueError):
                gross_wealth_factor(chain,D(100),D(50))

    def test_repeated_quote_is_not_a_second_trade_on_the_ewic_bonus(self):
        """The September 26 source repeats the September 25 prices and volume."""
        def quote(d, close, vol, ref):
            return row(2, close, vol, ref, symbol="EWIC", trading_date=date(2024, 9, d),
                       open=42.0 if d < 27 else 41.48, high=42.0 if d < 27 else 41.48,
                       low=41.95 if d < 27 else 41.48)
        quotes = [quote(25, 41.48, 65, 41.48), quote(26, 41.48, 65, 37.71),
                  quote(27, 37.71, 50, 37.71), quote(30, 37.71, 50, 37.71)]
        bonus = event(symbol="EWIC", event_id="EWIC-20240926-bonus",
                      cum_date=date(2024, 9, 25), effective_date=date(2024, 9, 26),
                      cum_close=D("41.48"), share_multiplier=D("1.1"))
        first, repeated, after, later = adjusted_price_rows(quotes, [bonus])
        self.assertEqual(repeated["return_status"], "UNRESOLVED_ACTION_BOUNDARY")
        self.assertTrue(repeated["recorded_trade_eligible"])
        self.assertFalse(repeated["gross_return_eligible"])
        self.assertEqual(repeated["volume"], 65)
        for key in ("gross_return", "gross_return_index", "conservative_action_return"):
            self.assertIsNone(repeated[key])
        self.assertEqual(after["previous_traded_date"], date(2024, 9, 25))
        self.assertEqual(after["return_status"], "GROSS_ENTITLEMENT_RETURN")
        self.assertAlmostEqual(after["gross_return"], 1.1 * 37.71 / 41.48 - 1)
        self.assertEqual(after["gross_return"], after["conservative_action_return"])
        self.assertEqual(after["adjustment_segment"], first["adjustment_segment"])
        self.assertAlmostEqual(first["close_capital_adjusted"], 41.48 / 1.1)
        self.assertEqual(later["previous_traded_date"], date(2024, 9, 27))
        self.assertEqual(later["gross_return"], 0)
        self.assertEqual(later["return_status"], "GROSS_PRICE_RETURN")

    def test_identical_prices_and_volume_are_not_a_general_exclusion(self):
        prices = [row(2, 100), row(3, 100, reference=50)]
        second = adjusted_price_rows(prices, [event()])[1]
        self.assertEqual(second["gross_return"], 1)

    def test_split_and_reverse_split(self):
        self.assertEqual(event().factors()["capital_factor"], D(".5"))
        self.assertEqual(event(share_multiplier=D(".1")).factors()["capital_factor"], D(10))

    def test_bonus_dividend_composition(self):
        e = event(cum_close=D("3536.83"), share_multiplier=D(9), cash_per_old_share=D(134))
        self.assertEqual(e.factors()["distribution_reference"].quantize(D(".01")), D("378.09"))
        self.assertAlmostEqual(float(gross_wealth_factor([e], e.cum_close, D("415.90")) - 1),
                               (9 * 415.9 + 134) / 3536.83 - 1)

    def test_rights_are_not_investor_total_returns(self):
        e = event(share_multiplier=D("1.75"), rights_per_old_share=D(".75"), subscription_price=D(10))
        self.assertEqual(e.factors()["capital_reference"].quantize(D(".000001")),
                         (D(107.5) / D(1.75)).quantize(D(".000001")))
        self.assertEqual(e.volume_factor, D(1))
        self.assertIsNone(gross_wealth_factor([e], e.cum_close, D(65)))
        result = adjusted_price_rows([row(2, 100), row(3, 65, reference="61.43")], [e])
        self.assertEqual(result[1]["return_status"], "RIGHTS_OR_SOURCE_BASIS_POLICY_REQUIRED")

    def test_volume_factor_keeps_a_bonus_beside_rights(self):
        e = event(share_multiplier=D("1.35"), rights_per_old_share=D(".25"), subscription_price=D(10))
        self.assertEqual(e.volume_factor, D("1.10"))

    def test_cash_adjustment_is_not_exact_wealth_return(self):
        e = event(share_multiplier=D(1), cash_per_old_share=D(10))
        self.assertEqual(e.factors()["distribution_factor"], D(".9"))
        self.assertEqual(gross_wealth_factor([e], e.cum_close, D(95)), D("1.05"))
        self.assertNotEqual(D(95) / D(90), D("1.05"))

    def test_own_event_does_not_scale_ex_date_row(self):
        raw = [row(2, 100), row(3, 52, reference=50)]
        adjusted = adjusted_price_rows(raw, [event()])
        self.assertEqual(adjusted[0]["close_capital_adjusted"], 50)
        self.assertEqual(adjusted[1]["close_capital_adjusted"], 52)
        self.assertEqual(adjusted[0]["adjusted_volume"], 200)
        self.assertEqual(adjusted[0]["share_unit_factor"], "0.5")
        self.assertAlmostEqual(adjusted[1]["gross_return"], .04)
        for old, new in zip(raw, adjusted):
            self.assertTrue(all(new[k] == v for k, v in old.items()))

    def test_already_split_adjusted_source_not_scaled_again(self):
        e = event(source_basis="reviewed_preprocessed", source_capital_factor=D(".5"),
                  source_distribution_factor=D(".5"))
        self.assertEqual(e.factors()["capital_factor"], D(1))

    def test_mixed_preprocessing_only_applies_missing_dividend_component(self):
        e = event(cash_per_old_share=D(10), source_basis="reviewed_preprocessed",
                  source_capital_factor=D(".5"), source_distribution_factor=D(".5"))
        self.assertEqual(e.factors()["capital_factor"], D(1))
        self.assertEqual(e.factors()["distribution_factor"], D(".9"))

    def test_future_events_cannot_change_origin_inputs(self):
        rows = [row(1, 99), row(2, 100, reference=99), row(3, 52, reference=50)]
        old = adjusted_price_rows(rows, [], anchor=date(2024, 1, 2))
        new = adjusted_price_rows(rows, [event()], anchor=date(2024, 1, 2))
        self.assertEqual(old, new)

    def test_future_unreviewed_revision_cannot_change_origin_inputs(self):
        rows = [row(1, 99), row(2, 100)]
        old = adjusted_price_rows(rows, [], anchor=date(2024, 1, 2))
        future = event(source_basis="unknown", cash_per_old_share=D("NaN"))
        self.assertEqual(old, adjusted_price_rows(rows, [future, future], anchor=date(2024, 1, 2)))

    def test_strict_availability_masks_unknown_boundary(self):
        rows = adjusted_price_rows([row(2, 100), row(3, 52, reference=50)], [event()], strict_availability=True)
        self.assertEqual(rows[0]["capital_factor"], "1")
        self.assertNotEqual(rows[0]["adjustment_segment"], rows[1]["adjustment_segment"])
        self.assertEqual(rows[1]["return_status"], "UNRESOLVED_ACTION_BOUNDARY")

    def test_change_without_terms_splits_history_without_blocking_later_segment(self):
        later = event(effective_date=date(2024, 1, 5), cum_date=date(2024, 1, 4), cum_close=D(41))
        rows = adjusted_price_rows([row(1, 100), row(2, 98, reference=100), row(3, 40, reference=39),
                                    row(4, 41, reference=40), row(5, 21, reference="20.5")], [later])
        self.assertNotEqual(rows[1]["adjustment_segment"], rows[2]["adjustment_segment"])
        self.assertEqual(rows[2]["return_status"], "UNRESOLVED_ACTION_BOUNDARY")
        self.assertIsNone(rows[2]["gross_return"])
        self.assertAlmostEqual(rows[3]["gross_return"], 41 / 40 - 1)
        # The factor of the later split still reaches the first row.
        self.assertEqual(rows[0]["close_capital_adjusted"], 50)

    def test_one_paisa_is_rounding(self):
        rows = [row(2, "10.00"), row(3, 11, reference="10.01"), row(4, 12, reference="11.02")]
        self.assertEqual([r["return_status"] for r in adjusted_price_rows(rows, [])],
                         ["NO_PREVIOUS_TRADED_PRICE", "GROSS_PRICE_RETURN", "UNRESOLVED_ACTION_BOUNDARY"])

    def test_reference_is_compared_with_the_quoted_close(self):
        # The quotation moves without a trade, and the next reference price follows it.
        rows = [row(2, 100), row(3, 105, 0, reference=100), row(4, 110, reference=105)]
        result = adjusted_price_rows(rows, [])
        self.assertEqual(result[2]["return_status"], "GROSS_PRICE_RETURN")
        self.assertAlmostEqual(result[2]["gross_return"], .1)

    def test_long_gap_does_not_interrupt_a_return(self):
        result = adjusted_price_rows([row(2, 100), row(31, 103, reference=100)], [])
        self.assertAlmostEqual(result[1]["gross_return"], .03)

    def test_reviewed_dates(self):
        rows = [row(2, 100), row(3, 101, reference=100), row(4, 99, reference=90)]
        self.assertEqual(adjusted_price_rows(rows, [], reviewed_breaks=[date(2024, 1, 3)])[1]["return_status"],
                         "UNRESOLVED_ACTION_BOUNDARY")
        self.assertEqual(adjusted_price_rows(rows, [], accepted_changes=[date(2024, 1, 4)])[2]["return_status"],
                         "GROSS_PRICE_RETURN")

    def test_notice_without_reviewed_action_blanks_only_the_conservative_return(self):
        rows = [row(2, 100), row(4, 101, reference=100), row(5, 102, reference=101)]
        result = adjusted_price_rows(rows, [], notice_dates=[date(2024, 1, 3)])
        self.assertAlmostEqual(result[1]["gross_return"], .01)
        self.assertIsNone(result[1]["conservative_action_return"])
        self.assertEqual(result[2]["conservative_action_return"], result[2]["gross_return"])

    def test_placeholder_price_carries_no_return(self):
        rows = [row(2, 100), row(3, 10, 0, reference=100, price_basis="placeholder price"),
                row(4, 10, 5, reference=10, price_basis="placeholder price"), row(5, 98, reference=10)]
        self.assertTrue(all(r["gross_return"] is None for r in adjusted_price_rows(rows, [])))

    def test_inferred_reference_is_marked(self):
        def early(day, close, volume=100, reference=None):
            return row(day, close, volume, trading_date=datetime(2012, 1, day), reference_price=reference)
        result = adjusted_price_rows([early(2, 10.), early(3, 11., reference=10.), early(4, 11., 0),
                                      early(5, 12., reference=11.), early(6, 13.)], [])
        self.assertEqual([r["return_status"] for r in result],
                         ["SOURCE_REFERENCE_UNAVAILABLE", "GROSS_PRICE_RETURN_INFERRED_REFERENCE",
                          "SOURCE_REFERENCE_UNAVAILABLE", "GROSS_PRICE_RETURN_INFERRED_REFERENCE",
                          "SOURCE_REFERENCE_UNAVAILABLE"])
        self.assertEqual(result[0]["gross_return_index"], 100)
        self.assertFalse(any(r["gross_return_eligible"] or r["retrospective_price_eligible"] for r in result))

    def test_duplicate_event_or_date_rejected(self):
        with self.assertRaises(ValueError):
            adjusted_price_rows([row(2, 100), row(3, 52, reference=50)], [event(), event(event_id="other")])
        with self.assertRaises(ValueError):
            adjusted_price_rows([row(2, 100), row(2, 100)], [])

    def test_untraded_days_carry_the_price_without_a_return(self):
        result = adjusted_price_rows([row(2, 100), row(3, 100, 0), row(4, 51, reference=50)],
                                     [event(effective_date=date(2024, 1, 4))])
        self.assertEqual(result[1]["return_status"], "NO_TRADE_PRICE_CARRIED")
        self.assertIsNone(result[1]["gross_return"])
        self.assertEqual(result[2]["previous_traded_date"], date(2024, 1, 2))
        self.assertAlmostEqual(result[2]["gross_return"], .02)

    def test_untraded_ex_date_counts_on_the_first_trade(self):
        # The close stays at the old price, and the lowered reference price is printed again.
        rows = [row(2, 100), row(3, 100, 0, reference=50), row(4, 100, 0, reference=50), row(5, 51, reference=50)]
        result = adjusted_price_rows(rows, [event()])
        self.assertEqual(result[3]["return_status"], "GROSS_ENTITLEMENT_RETURN")
        self.assertAlmostEqual(result[3]["gross_return"], .02)

    def test_invalid_terms_or_basis_rejected(self):
        for changes in [dict(cash_per_old_share=D(100)), dict(share_multiplier=D(0)),
                        dict(source_basis="unknown"), dict(subscription_price=D(-1)),
                        dict(cum_close=D("NaN"))]:
            with self.assertRaises(ValueError):
                event(**changes).factors()

    def test_separately_dated_cash_then_split_across_no_trade_rows(self):
        cash = event(event_id="cash", effective_date=date(2024,1,3), share_multiplier=D(1), cash_per_old_share=D("1.75"), cum_close=D("171.8"))
        split = event(effective_date=date(2024,1,5), cum_date=date(2024,1,4), cum_close=D("170.05"), share_multiplier=D(10))
        result = adjusted_price_rows([row(2,171.8), row(3,170.05,0), row(4,170.05,0), row(5,16.39,reference=17.005)], [cash,split])
        self.assertEqual(result[-1]["return_status"], "GROSS_ENTITLEMENT_CHAIN_RETURN")
        self.assertAlmostEqual(result[-1]["gross_return"], (10*16.39+1.75)/171.8-1)
        self.assertAlmostEqual(result[0]["close_distribution_adjusted"],17.005)
        self.assertAlmostEqual(result[0]["close_capital_adjusted"],17.18)
        self.assertIsNone(result[1]["gross_return"])
        before = adjusted_price_rows([row(2,171.8),row(3,170.05,0),row(4,170.05,0)], [cash,split], anchor=date(2024,1,4))
        self.assertEqual(before[0]["capital_factor"], "1")
        self.assertAlmostEqual(before[0]["close_distribution_adjusted"],170.05)

    def test_split_then_cash_uses_cash_per_new_share(self):
        split = event(effective_date=date(2024,1,3))
        cash = event(event_id="cash",effective_date=date(2024,1,5),cum_date=date(2024,1,4),cum_close=D(50),share_multiplier=D(1),cash_per_old_share=D(2))
        result = adjusted_price_rows([row(2,100),row(3,50,0),row(4,50,0),row(5,49,reference=48)], [split,cash])
        self.assertAlmostEqual(result[-1]["gross_return"],(2*49+2*2)/100-1)


if __name__ == "__main__":
    unittest.main()
