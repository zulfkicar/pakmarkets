"""Explicit PSX price bases and gross entitlement returns.

This module calculates reviewed terms; it does not discover or certify events.
Quoted columns are preserved. No market movement is forced to match a reference.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from .adjusted_history import (FIRST_REPORTED_REFERENCE, assess_history, repeated_cum_quote,
                               return_reference, trading_day)
from .price_eligibility import positive_price, recorded_trade, reference_changed


def _positive(value, name):
    if not value.is_finite() or value <= 0:
        raise ValueError(f"{name} must be finite and positive")


@dataclass(frozen=True)
class ActionEvent:
    event_id: str
    symbol: str
    effective_date: date
    cum_date: date
    cum_close: Decimal
    share_multiplier: Decimal = Decimal(1)
    cash_per_old_share: Decimal = Decimal(0)
    rights_per_old_share: Decimal = Decimal(0)
    subscription_price: Decimal = Decimal(0)
    # Source preprocessing factors must be reviewed, not inferred from a jump.
    source_capital_factor: Decimal = Decimal(1)
    source_distribution_factor: Decimal = Decimal(1)
    source_basis: str = "unknown"
    availability_date: date | None = None

    def factors(self) -> dict[str, Decimal]:
        if not self.event_id or not self.symbol:
            raise ValueError("An event needs an ID and a symbol")
        if self.effective_date <= self.cum_date:
            raise ValueError("Effective session must follow the cum-entitlement session")
        if self.source_basis not in {"quoted_unadjusted", "reviewed_preprocessed"}:
            raise ValueError("Source price basis has not been reviewed")
        for name in ["cum_close", "share_multiplier", "source_capital_factor", "source_distribution_factor"]:
            _positive(getattr(self, name), name)
        for name in ["cash_per_old_share", "rights_per_old_share", "subscription_price"]:
            value = getattr(self, name)
            if not value.is_finite() or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        if self.source_basis == "quoted_unadjusted" and (
                self.source_capital_factor != 1 or self.source_distribution_factor != 1):
            raise ValueError("Quoted-source basis cannot have pre-applied factors")
        if self.rights_per_old_share > 0 and self.share_multiplier < 1 + self.rights_per_old_share:
            raise ValueError("Post-event shares do not include the declared rights")
        with localcontext() as ctx:
            ctx.prec = 40
            capital_reference = (self.cum_close + self.rights_per_old_share * self.subscription_price) / self.share_multiplier
            distribution_reference = (self.cum_close - self.cash_per_old_share
                                      + self.rights_per_old_share * self.subscription_price) / self.share_multiplier
            _positive(distribution_reference, "ex-distribution reference")
            return dict(capital_reference=capital_reference,
                        distribution_reference=distribution_reference,
                        capital_factor=capital_reference / self.cum_close / self.source_capital_factor,
                        distribution_factor=distribution_reference / self.cum_close / self.source_distribution_factor)

    @property
    def volume_factor(self) -> Decimal:
        """Shares after the event per old share, without the rights."""
        if self.source_basis != "quoted_unadjusted":
            return Decimal(1)
        return self.share_multiplier - self.rights_per_old_share


def gross_wealth_factor(events, previous_close: Decimal, post_close: Decimal) -> Decimal | None:
    """Value on one trade of a holding bought at the trade before it.

    Events between the two trades count in order, also when nobody traded on
    the ex-date. Cash stays in cash, so a later split never multiplies an
    earlier dividend. The value of a right depends on whether it is taken up,
    so a rights issue gives no result.
    """
    _positive(previous_close, "previous close")
    _positive(post_close, "post-event close")
    with localcontext() as ctx:
        ctx.prec = 40
        shares, cash = Decimal(1), Decimal(0)
        previous = None
        seen = set()
        needs_policy = False
        for event in events:
            if event.event_id in seen or (previous is not None and (
                    previous.symbol != event.symbol or previous.effective_date >= event.effective_date)):
                raise ValueError("Expected distinct events for one code in date order")
            event.factors()
            previous = event
            seen.add(event.event_id)
            if event.rights_per_old_share or event.source_basis != "quoted_unadjusted":
                needs_policy = True
            cash += shares * event.cash_per_old_share
            shares *= event.share_multiplier
        return None if needs_policy else (shares * post_close + cash) / previous_close


def adjusted_price_rows(rows: list[dict], events: list[ActionEvent], *, anchor=None, reviewed_breaks=(),
                        accepted_changes=(), notice_dates=(), strict_availability=False) -> list[dict]:
    """Add adjusted prices and gross returns to the quotations of one stock code.

    Input rows and results use the column names of the published tables.
    ``anchor`` leaves out later rows and events. ``reviewed_breaks`` and
    ``accepted_changes`` are described in ``assess_history``. ``notice_dates``
    are ex-dates of notices without a reviewed action. ``strict_availability``
    treats an event as a break unless it was known to be public by the anchor.

    Factors of later events reach every earlier row, also across breaks. A
    return runs from one trade to the next and stays blank across a break.
    """
    anchor = date.fromisoformat(anchor) if isinstance(anchor, str) else anchor
    rows = sorted((r for r in rows if anchor is None or trading_day(r) <= anchor), key=trading_day)
    if not rows:
        return []
    if any(r.get("price_basis") in {"PSX corrected quote", "PSX corrected inactive rate"}
           or r.get("reference_basis") == "derived untraded reference" for r in rows):
        raise ValueError("Use original V1 quotations for adjusted returns. "
                         "Corrected copies are for indicators and price comparisons.")
    symbol, days = rows[0]["symbol"], [trading_day(r) for r in rows]
    anchor = anchor or days[-1]
    # Future records, including unreviewed revisions, must not affect earlier inputs.
    events = sorted((e for e in events if e.effective_date <= anchor), key=lambda e: e.effective_date)
    if strict_availability:
        public = [e for e in events if e.availability_date is not None and e.availability_date <= anchor]
        reviewed_breaks = {*reviewed_breaks, *(e.effective_date for e in events if e not in public)}
        events = public
    event_dates = [e.effective_date for e in events]
    if len(set(event_dates)) != len(events) or len({e.event_id for e in events}) != len(events):
        raise ValueError("Duplicate economic event: compose same-date actions once")
    if any(e.symbol != symbol for e in events) or not set(event_dates) <= set(days):
        raise ValueError("Each event needs a quotation of the same code on its date")
    history = assess_history(rows, events, reviewed_breaks=reviewed_breaks, accepted_changes=accepted_changes)
    break_dates, notices = list(history["breaks"]), sorted(set(notice_dates))
    notice_days = set(notices)
    curves = dict(capital_factor=[Decimal(1)], distribution_factor=[Decimal(1)], volume_factor=[Decimal(1)])
    with localcontext() as ctx:
        ctx.prec = 40
        for event in events:
            factors = dict(event.factors(), volume_factor=event.volume_factor)
            for name, curve in curves.items():
                curve.append(curve[-1] * factors[name])
    steps = []
    with localcontext() as ctx:
        ctx.prec = 40
        for i in range(len(events) + 1):
            step = {name: curve[-1] / curve[i] for name, curve in curves.items()}
            steps.append(dict(step, share_unit_factor=1 / step["volume_factor"]))
    result, previous, index, segment = [], None, None, 0
    crossed, broken, unknown, inferred = [], False, False, False
    scope = f"{symbol}:history:{days[0]}:{days[-1]}:{symbol}"
    for row, day, link in zip(rows, days, history["links"]):
        first = bisect_right(event_dates, day)
        factors = steps[first]
        with localcontext() as ctx:
            ctx.prec = 40
            out = dict(row, **{name: str(value) for name, value in factors.items()})
            for kind, factor in (("capital", factors["capital_factor"]),
                                 ("distribution", factors["distribution_factor"]),
                                 ("share", factors["share_unit_factor"])):
                for name in ("open", "high", "low", "close"):
                    out[f"{name}_{kind}_adjusted"] = (float(Decimal(str(row[name])) * factor)
                                                      if positive_price(row[name]) else None)
            out["adjusted_volume"] = (float(Decimal(str(row["volume"])) * factors["volume_factor"])
                                      if row["volume"] is not None and row["volume"] >= 0 else None)
        reference, close = return_reference(row, day), row["close"]
        known = positive_price(reference)
        reported = known and day >= FIRST_REPORTED_REFERENCE
        if link == "event":
            crossed.append(events[first - 1])
        broken, unknown = broken or link == "break", unknown or link == "unknown"
        inferred = inferred or not reported
        wealth, trade = None, recorded_trade(row)
        repeated = repeated_cum_quote(row)
        if repeated:
            status = "UNRESOLVED_ACTION_BOUNDARY"
        elif not known:
            status = ("EXCHANGE_REFERENCE_OUTSIDE_RETURN_SCREEN" if positive_price(row.get("reference_price"))
                      else "SOURCE_REFERENCE_UNAVAILABLE")
        elif not trade:
            status = "NO_TRADE_PRICE_CARRIED" if positive_price(close) else "NO_VALID_RECORDED_TRADE"
        elif previous is None:
            status = "NO_PREVIOUS_TRADED_PRICE"
        elif broken:
            status = "UNRESOLVED_ACTION_BOUNDARY"
        elif unknown or inferred and (crossed or reported and reference_changed(reference, previous["close"])):
            status = "SOURCE_REFERENCE_UNAVAILABLE"
        else:
            wealth = gross_wealth_factor(crossed, Decimal(str(previous["close"])), Decimal(str(close)))
            status = ("RIGHTS_OR_SOURCE_BASIS_POLICY_REQUIRED" if wealth is None else
                      "GROSS_ENTITLEMENT_CHAIN_RETURN" if len(crossed) > 1 else
                      "GROSS_ENTITLEMENT_RETURN" if crossed else
                      "GROSS_PRICE_RETURN_INFERRED_REFERENCE" if inferred else "GROSS_PRICE_RETURN")
        eligible = wealth is not None and not inferred
        out.update(adjustment_segment=f"{scope}:{bisect_right(break_dates, day)}", adjustment_anchor=anchor,
                   applied_event_ids=[e.event_id for e in events[first:]], return_status=status,
                   gross_return=None if wealth is None else float(wealth - 1), gross_return_index=None,
                   previous_traded_date=trading_day(previous) if trade and previous else None,
                   gross_return_eligible=eligible, conservative_action_return=None,
                   retrospective_price_eligible=positive_price(close) and reported,
                   recorded_trade_eligible=trade)
        if row.get("price_basis") == "stale no-trade quote":
            if row["volume"] != 0:
                raise ValueError("A stale no-trade quote cannot have volume")
            out["retrospective_price_eligible"] = False
        if row.get("price_basis") == "exchange trade differs":
            out["retrospective_price_eligible"] = False
        benchmark = out["retrospective_price_eligible"] and trade and not repeated
        out.update(benchmark_price_eligible=benchmark, open_notice_lead=day in notice_days,
                   benchmark_gross_return_eligible=bool(eligible and benchmark and previous is not None
                                                       and result[last_trade]["benchmark_price_eligible"]))
        # A repeated quote does not use up the pending entitlement or advance the index.
        if trade and not repeated:
            if wealth is not None:
                if index is None:
                    # The trade before had no reference price of its own and starts the index.
                    index = Decimal(100)
                    result[last_trade]["gross_return_index"] = 100.0
                index *= wealth
                if eligible and bisect_right(notices, day) == bisect_right(notices, trading_day(previous)):
                    out["conservative_action_return"] = out["gross_return"]
            else:
                segment += known or index is not None
                index = Decimal(100) if known else None
            out["gross_return_index"] = None if index is None else float(index)
            previous, last_trade = row, len(result)
            crossed, broken, unknown, inferred = [], False, False, False
        out["gross_return_segment"] = f"{scope}:tr:{segment}"
        result.append(out)
    return result
