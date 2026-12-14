from datetime import date, datetime
from decimal import Decimal as D
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pakmarkets.price_adjustments import ActionEvent, adjusted_price_rows


def event(**changes):
    fields = dict(event_id="split", symbol="ABC", effective_date=date(2024, 1, 3),
                  cum_date=date(2024, 1, 2), cum_close=D(100), share_multiplier=D(2),
                  source_basis="quoted_unadjusted")
    fields.update(changes)
    return ActionEvent(**fields)


def row(day, close, volume=100):
    return dict(source_row_ordinal=day, source_symbol="ABC", trading_date=datetime(2024, 1, day),
                open_price_raw=float(close), high_price_raw=float(close), low_price_raw=float(close),
                close_price_raw=float(close), traded_volume_shares_raw=float(volume), reference_price_raw=99.)


class PriceAdjustmentTests(unittest.TestCase):
    def test_split_and_reverse_split(self):
        self.assertEqual(event().factors()["capital_factor"], D(".5"))
        self.assertEqual(event(share_multiplier=D(".1")).factors()["capital_factor"], D(10))

    def test_bonus_dividend_composition(self):
        e = event(cum_close=D("3536.83"), share_multiplier=D(9), cash_per_old_share=D(134))
        self.assertEqual(e.factors()["distribution_reference"].quantize(D(".01")), D("378.09"))
        self.assertAlmostEqual(float(e.gross_wealth_factor(D("415.90")) - 1),
                               (9 * 415.9 + 134) / 3536.83 - 1)

    def test_rights_are_not_investor_total_returns(self):
        e = event(share_multiplier=D("1.75"), rights_per_old_share=D(".75"), subscription_price=D(10))
        self.assertEqual(e.factors()["capital_reference"].quantize(D(".000001")),
                         (D(107.5) / D(1.75)).quantize(D(".000001")))
        self.assertIsNone(e.gross_wealth_factor(D(65)))

    def test_cash_adjustment_is_not_exact_wealth_return(self):
        e = event(share_multiplier=D(1), cash_per_old_share=D(10))
        self.assertEqual(e.factors()["distribution_factor"], D(".9"))
        self.assertEqual(e.gross_wealth_factor(D(95)), D("1.05"))
        self.assertNotEqual(D(95) / D(90), D("1.05"))

    def test_own_event_does_not_scale_ex_date_row(self):
        raw = [row(2, 100), row(3, 52)]
        adjusted = adjusted_price_rows(raw, [event()])
        self.assertEqual(adjusted[0]["close_capital_adjusted"], 50)
        self.assertEqual(adjusted[1]["close_capital_adjusted"], 52)
        self.assertEqual(adjusted[0]["volume_share_basis"], 200)
        self.assertEqual(adjusted[1]["reference_price_raw"], 99)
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
        rows = [row(1, 99), row(2, 100), row(3, 52)]
        old = adjusted_price_rows(rows, [], anchor=date(2024, 1, 2))
        new = adjusted_price_rows(rows, [event()], anchor=date(2024, 1, 2))
        self.assertEqual(old, new)

    def test_future_unreviewed_revision_cannot_change_origin_inputs(self):
        rows = [row(1, 99), row(2, 100)]
        old = adjusted_price_rows(rows, [], anchor=date(2024, 1, 2))
        future = event(source_basis="unknown", cash_per_old_share=D("NaN"))
        self.assertEqual(old, adjusted_price_rows(rows, [future, future], anchor=date(2024, 1, 2)))

    def test_strict_availability_masks_unknown_boundary(self):
        rows = adjusted_price_rows([row(2, 100), row(3, 52)], [event()], strict_availability=True)
        self.assertEqual(rows[0]["capital_factor"], "1")
        self.assertNotEqual(rows[0]["adjustment_segment"], rows[1]["adjustment_segment"])
        self.assertEqual(rows[1]["return_status"], "UNRESOLVED_ACTION_BOUNDARY")

    def test_unresolved_event_splits_history_without_blocking_later_segment(self):
        rows = adjusted_price_rows([row(1, 100), row(2, 98), row(3, 40), row(4, 41)], [],
                                   unresolved_boundaries=[("ABC", date(2024, 1, 3))])
        self.assertEqual(rows[0]["adjustment_anchor"], "2024-01-02")
        self.assertEqual(rows[2]["return_status"], "UNRESOLVED_ACTION_BOUNDARY")
        self.assertAlmostEqual(rows[3]["gross_return"], 41 / 40 - 1)

    def test_duplicate_event_or_date_rejected(self):
        with self.assertRaises(ValueError):
            adjusted_price_rows([row(2, 100), row(3, 52)], [event(), event(event_id="other")])
        with self.assertRaises(ValueError):
            adjusted_price_rows([row(2, 100), row(2, 100)], [])

    def test_placeholder_rows_not_execution_returns(self):
        result = adjusted_price_rows([row(2, 100), row(3, 100, 0), row(4, 51)],
                                    [event(effective_date=date(2024, 1, 4))])
        self.assertEqual(result[1]["return_status"], "NO_VALID_RECORDED_TRADE")
        self.assertEqual(result[2]["intervening_source_rows"], 1)
        self.assertAlmostEqual(result[2]["gross_return"], .02)

    def test_invalid_terms_or_basis_rejected(self):
        for changes in [dict(cash_per_old_share=D(100)), dict(share_multiplier=D(0)),
                        dict(source_basis="unknown"), dict(subscription_price=D(-1)),
                        dict(cum_close=D("NaN"))]:
            with self.assertRaises(ValueError):
                event(**changes).factors()

    def test_separately_dated_cash_then_split_across_no_trade_rows(self):
        cash = event(event_id="cash", effective_date=date(2024,1,3), share_multiplier=D(1), cash_per_old_share=D("1.75"), cum_close=D("171.8"))
        split = event(effective_date=date(2024,1,5), cum_date=date(2024,1,4), cum_close=D("170.05"), share_multiplier=D(10))
        result = adjusted_price_rows([row(2,171.8), row(3,170.05,0), row(4,170.05,0), row(5,16.39)], [cash,split])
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
        result = adjusted_price_rows([row(2,100),row(3,50,0),row(4,50,0),row(5,49)], [split,cash])
        self.assertAlmostEqual(result[-1]["gross_return"],(2*49+2*2)/100-1)

    def test_unbound_sequence_still_withholds_return(self):
        a=event()
        b=event(event_id="later",effective_date=date(2024,1,5),cum_date=date(2024,1,4),cum_close=D(51))
        result=adjusted_price_rows([row(2,100),row(3,50,0),row(4,50,0),row(5,26)],[a,b])
        self.assertEqual(result[-1]["return_status"],"MULTIPLE_EVENTS_WITHOUT_INTERMEDIATE_TRADE")
        self.assertIsNone(result[-1]["gross_return"])


if __name__ == "__main__":
    unittest.main()
