"""Identify breaks in the price history of a stock code."""
from bisect import bisect_right, bisect_left
from collections import defaultdict
from decimal import Decimal
from math import isfinite
from .price_eligibility import recorded_trade


def assess_history(rows, records, candidates, official_sessions, *, reference_tolerance=Decimal(".005")):
    """Flag possible corporate actions, reference price changes and gaps.

    The default reference tolerance is half a paisa. A reference change
    marks a break but does not establish an adjustment factor. A missing
    session or a gap over 14 days interrupts returns. Documented share
    entitlements still apply across the gap.
    """
    rows = sorted(rows, key=lambda r: (r["trading_date"], r["source_row_ordinal"]))
    if not rows or len({r["trading_date"] for r in rows}) != len(rows):
        raise ValueError("An assessed history needs unique observed dates")
    symbol = rows[0]["source_symbol"]
    if any(r["source_symbol"] != symbol for r in rows):
        raise ValueError("Assess one observed code at a time")
    start, end = rows[0]["trading_date"].date(), rows[-1]["trading_date"].date()
    own = {r["effective_date"] for r in records}
    admitted = {c for r in records for c in r["candidate_event_ids"]}
    boundaries = defaultdict(lambda: dict(reasons=set(), candidate_event_ids=set()))
    for candidate in candidates:
        day = candidate["ex_date"]
        if (candidate["symbol_code"] == symbol and start.isoformat() <= day <= end.isoformat()
                and candidate["candidate_event_id"] not in admitted and day not in own
                and candidate.get("event_status") != "RESOLVED_SUPERSEDED_SOURCE_SCHEDULE_NOT_AN_EVENT"
                and candidate["action_class"] != "non_price_observation"):
            boundaries[day]["reasons"].add("UNREVIEWED_CANDIDATE_DATE")
            boundaries[day]["candidate_event_ids"].add(candidate["candidate_event_id"])
    gaps, unavailable_runs, previous_trade, previous_date = [], [], None, None
    unavailable_start = None
    sessions = sorted(official_sessions)
    ordered = sorted(records, key=lambda e: e["effective_date"])
    aligned = {}
    for event in ordered:
        binding = event.get("reference_alignment")
        if binding:
            if (binding.get("review_status") != "VERIFIED_NONTRADING_EX_DATE_CARRY"
                    or binding.get("effective_date") != event["effective_date"]
                    or binding.get("reference_date", "") <= event["effective_date"]):
                raise ValueError("Unverified or unordered delayed-reference alignment")
            aligned[binding["reference_date"]] = event
    for row in rows:
        t = row["trading_date"].date()
        day = t.isoformat()
        ref = row.get("reference_price_raw")
        valid_ref = ref is not None and isfinite(ref) and ref > 0
        if not valid_ref and unavailable_start is None:
            unavailable_start = day
            boundaries[day]["reasons"].add("SOURCE_REFERENCE_UNAVAILABLE_RUN_START")
        elif valid_ref and unavailable_start is not None:
            unavailable_runs.append(dict(start=unavailable_start, end=previous_date.isoformat()))
            unavailable_start = None
            if day not in own:
                boundaries[day]["reasons"].add("SOURCE_REFERENCE_COVERAGE_RESUMES")
            else:
                gaps.append(dict(date=day, reasons=["SOURCE_REFERENCE_COVERAGE_RESUMES"],
                                 previous_source_date=previous_date.isoformat(), missing_official_sessions=0))
        if previous_date is not None:
            missing_sessions = bisect_left(sessions, t)-bisect_right(sessions, previous_date)
            reasons = []
            if missing_sessions:
                reasons.append("OFFICIAL_SESSION_WITHOUT_SOURCE_ROW")
            if (t-previous_date).days > 14:
                reasons.append("SOURCE_DATE_GAP_OVER_14_DAYS")
            if reasons:
                gaps.append(dict(date=day, reasons=reasons, previous_source_date=previous_date.isoformat(),
                                 missing_official_sessions=missing_sessions))
        if day not in own:
            alignment = aligned.get(day)
            aligned_match = False
            if alignment and previous_trade is not None and valid_ref:
                if (previous_trade["trading_date"].date().isoformat() != alignment["cum_date"]
                        or Decimal(str(previous_trade["close_price_raw"])) != Decimal(alignment["cum_close"])):
                    raise ValueError("Delayed-reference alignment lost its last-traded cum binding")
                between = [r for r in rows if alignment["effective_date"] <= r["trading_date"].date().isoformat() < day]
                if not between or any(
                    r.get("traded_volume_shares_raw") is None
                    or not isfinite(r["traded_volume_shares_raw"])
                    or r["traded_volume_shares_raw"] != 0 for r in between
                ):
                    raise ValueError("Delayed-reference alignment requires known zero-volume intervening rows")
                expected = (Decimal(alignment["cum_close"])-Decimal(alignment.get("cash_per_old_share", "0"))
                            +Decimal(alignment.get("rights_per_old_share", "0"))*Decimal(alignment.get("subscription_price", "0")))/Decimal(alignment["share_multiplier"])
                if abs(Decimal(str(ref))-expected) > reference_tolerance:
                    raise ValueError("Delayed-reference alignment does not explain the source reference")
                aligned_match = True
            if row["reset_break_candidate"] and not aligned_match:
                boundaries[day]["reasons"].add("UNEXPLAINED_FROZEN_REFERENCE_RESET")
            if previous_trade is not None and valid_ref:
                expected = Decimal(str(previous_trade["close_price_raw"]))
                prior_day = previous_trade["trading_date"].date().isoformat()
                for event in ordered:
                    if prior_day < event["effective_date"] <= day:
                        expected = (expected - Decimal(event.get("cash_per_old_share", "0"))
                                    + Decimal(event.get("rights_per_old_share", "0"))
                                    * Decimal(event.get("subscription_price", "0"))) / Decimal(event["share_multiplier"])
                if abs(Decimal(str(ref))-expected) > reference_tolerance:
                    boundaries[day]["reasons"].add("SOURCE_REFERENCE_DIFFERS_FROM_PREVIOUS_TRADE")
        if recorded_trade(row):
            previous_trade = row
        previous_date = t
    if unavailable_start is not None:
        unavailable_runs.append(dict(start=unavailable_start, end=end.isoformat()))
    # A reference restart may also coincide with an ordinary source gap.
    gap_dates = {}
    for gap in gaps:
        if gap["date"] not in gap_dates:
            gap_dates[gap["date"]] = dict(gap)
        else:
            gap_dates[gap["date"]]["reasons"] = sorted(set(gap_dates[gap["date"]]["reasons"]+gap["reasons"]))
            gap_dates[gap["date"]]["missing_official_sessions"] = max(gap_dates[gap["date"]]["missing_official_sessions"], gap["missing_official_sessions"])
    return dict(symbol=symbol, window_start=start.isoformat(), window_end=end.isoformat(),
                scope_id=f"{symbol}:history:{start}:{end}", event_ids=[r["event_id"] for r in records],
                price_rows=len(rows), coverage_status="REFERENCE_AND_CANDIDATE_SCREENED_HISTORY",
                reference_unavailable_intervals=unavailable_runs,
                reference_tolerance_pkr=str(reference_tolerance),
                unresolved_boundaries=[dict(date=day, reasons=sorted(v["reasons"]), candidate_event_ids=sorted(v["candidate_event_ids"]))
                                       for day, v in sorted(boundaries.items())], return_boundaries=[gap_dates[d] for d in sorted(gap_dates)])
