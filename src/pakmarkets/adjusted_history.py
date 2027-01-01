"""Find the quotations of a stock code that do not connect with the quotation before them."""
from datetime import date, datetime
from .price_eligibility import PLACEHOLDER, REPLACED, positive_price, recorded_trade, reference_changed

# V1 screens the inferred period separately from the later reported history.
FIRST_REFERENCE, FIRST_REPORTED_REFERENCE = date(2005, 5, 6), date(2013, 11, 11)
SUMMARY_START = date(2013, 11, 4)
MISSING_REFERENCES = [(date.min, FIRST_REFERENCE), (SUMMARY_START, FIRST_REPORTED_REFERENCE)]
# Too many opening prices are wrong on these dates to show the previous price.
UNRELIABLE_DATES = frozenset(map(date.fromisoformat, (
    "2007-05-04", "2007-08-24", "2007-08-27", "2008-04-16", "2008-04-17",
    "2008-05-12", "2008-08-05", "2008-09-24", "2008-12-19", "2009-05-04")))


def trading_day(row) -> date:
    value = row["trading_date"]
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else date.fromisoformat(value)


def repeated_cum_quote(row):
    """Exclude the stale EWIC trade from return endpoints, keeping the raw row.

    PSX daily sheet, 26 September 2024, page 6: the rate is 37.71 after
    a 10% bonus. The archive repeats the previous OHLC and 65 shares.
    Restrict this decision to that version of the quotation.
    """
    return (row["symbol"] == "EWIC" and trading_day(row) == date(2024, 9, 26)
            and tuple(row.get(k) for k in ("open", "high", "low", "close", "volume", "reference_price"))
            == (42, 42, 41.95, 41.48, 65, 37.71))


def return_reference(row, day):
    """An isolated PSX closing-file reference establishes price limits only.

    The transition week still lacks a full entitlement and continuity screen.
    Enforce the boundary even when a caller selects just the numeric columns.
    """
    if (SUMMARY_START <= day < FIRST_REPORTED_REFERENCE
            or row.get("reference_basis") == "derived untraded reference"):
        return None
    return row.get("reference_price")


def assess_history(rows, events, *, reviewed_breaks=(), accepted_changes=()):
    """Compare each reference price with the previous quoted close.

    Return one link per row and the reason for each break. Weekends, holidays,
    missing sessions and long gaps are not breaks. A price that never moved
    without a reason still connects.

    ``reviewed_breaks`` holds dates on which other records show a false price
    or a change without known terms. ``accepted_changes`` holds dates on which
    the reference price only corrects a wrong quotation. Neither can be found
    from the quotations alone.
    """
    if not rows or len({row["symbol"] for row in rows}) != 1:
        raise ValueError("Assess one stock code at a time")
    rows = sorted(rows, key=trading_day)
    days = [trading_day(row) for row in rows]
    if len(set(days)) != len(days):
        raise ValueError("Each date needs a single quotation")
    expected = {e.effective_date: float(e.factors()["distribution_reference"]) for e in events}
    reviewed, accepted = set(reviewed_breaks), set(accepted_changes)
    if expected.keys() & reviewed:
        raise ValueError("A date cannot be both an event and a break")
    links, breaks, previous, waiting = [], {}, None, None
    for row, day in zip(rows, days):
        reference = return_reference(row, day)
        false = row.get("price_basis") in REPLACED | {PLACEHOLDER}
        if previous is None:
            link = "first"
        elif day in expected:
            link, waiting = "event", expected[day]
        elif day in reviewed:
            link, breaks[day] = "break", "REVIEWED_BREAK"
        elif false != (previous.get("price_basis") in REPLACED | {PLACEHOLDER}):
            link, breaks[day] = "break", "PLACEHOLDER_PRICE_STARTS_OR_ENDS"
        elif false:
            link = "unknown"
        elif positive_price(reference) and positive_price(previous["close"]):
            # After an untraded ex-date the lowered reference price is printed again.
            repeated = waiting is not None and not reference_changed(reference, waiting)
            if not reference_changed(reference, previous["close"]) or repeated or day in accepted:
                link = "same"
            else:
                link, breaks[day] = "break", "REFERENCE_CHANGE_WITHOUT_REVIEWED_TERMS"
        elif (not positive_price(reference) and row["volume"] == 0 and positive_price(row["close"])
              and row["close"] == previous["close"] and day >= FIRST_REFERENCE and day not in UNRELIABLE_DATES):
            link = "same"
        else:
            link = "unknown"
        if recorded_trade(row) and not repeated_cum_quote(row):
            waiting = None
        links.append(link)
        previous = row
    for start, end in MISSING_REFERENCES:
        missing = [i for i, day in enumerate(days) if start <= day < end and links[i] in ("unknown", "first")]
        if missing:
            breaks.setdefault(days[missing[0]], "REFERENCE_PRICES_STOP")
            if missing[-1] + 1 < len(days):
                breaks.setdefault(days[missing[-1]], "LAST_DAY_WITHOUT_REFERENCE_PRICE")
    return dict(links=links, breaks=dict(sorted(breaks.items())))
