"""Read the economic terms and reviewed dates accompanying the V1 calculations."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
import csv
import json
from pathlib import Path

from .price_adjustments import ActionEvent


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


class CalculationInputs:
    """Load the V1 decisions once for a complete set of quotations.

    Terms are per old share. Dated exceptions supplement the mechanical
    price rules. They were identified retrospectively and do not establish
    that the corresponding information was public on those dates.
    """

    def __init__(self, dataset):
        tables = Path(dataset) / "tables"
        data = json.loads(Path(__file__).with_name("calculation_inputs.json").read_text("utf8"))
        self.sessions = {date.fromisoformat(r["calendar_date"]) for r in
                         _rows(tables / "core.psx_session_calendar.csv")
                         if r["closure_status"] in {"observed_session", "listed_holiday_was_trading_day",
                                                   "session_missing_from_archive"}}
        by_id = data["terms"]
        self.events = defaultdict(list)
        seen = set()
        for row in _rows(tables / "prices.action_examples.csv"):
            key, code = row["event_id"], row["symbol"]
            if key in seen or key not in by_id:
                raise ValueError(f"Unexpected or duplicate event {key}")
            seen.add(key)
            terms = dict(zip(data["columns"], map(Decimal, by_id[key]), strict=True))
            self.events[code].append(ActionEvent(
                key, code, date.fromisoformat(row["effective_date"]), date.fromisoformat(row["cum_date"]),
                source_basis="quoted_unadjusted", **terms))
        if seen != by_id.keys():
            raise ValueError("Action examples and terms are from different revisions")
        self.dates = {kind: {s: frozenset(map(date.fromisoformat, days)) for s, days in data[kind].items()}
                      for kind in ("breaks", "accepted", "open_dates", "indicator_breaks")}

    def adjustments(self, code):
        """Arguments for adjusted_price_rows on one code's full V1 history."""
        events = self.events.get(code, [])
        reviewed = self.dates["breaks"].get(code, frozenset())
        return dict(events=events, reviewed_breaks=reviewed,
                    accepted_changes=self.dates["accepted"].get(code, frozenset()),
                    notice_dates=self.dates["open_dates"].get(code, frozenset()))

    def indicators(self, code):
        """Arguments for share_indicators on one code's full V1 history."""
        return dict(sessions=self.sessions,
                    reviewed_breaks=self.dates["indicator_breaks"].get(code, frozenset()))
