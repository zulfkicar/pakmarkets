"""Explicit PSX price bases and gross entitlement returns.

This module calculates reviewed terms; it does not discover or certify events.
Quoted columns are preserved. No market movement is forced to match a reference.
"""
from __future__ import annotations

from dataclasses import dataclass
from bisect import bisect_left, bisect_right
from datetime import date, datetime
from decimal import Decimal, localcontext
from math import isfinite
from .price_eligibility import positive_price, recorded_trade


def _date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else date.fromisoformat(value)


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

    def gross_wealth_factor(self, post_close: Decimal) -> Decimal | None:
        """Gross entitlement value, not a rights subscription strategy or net P&L."""
        self.factors()
        _positive(post_close, "post-event close")
        if self.rights_per_old_share or self.source_basis != "quoted_unadjusted":
            return None
        with localcontext() as ctx:
            ctx.prec = 40
            return (self.share_multiplier * post_close + self.cash_per_old_share) / self.cum_close


def gross_entitlement_chain(events, previous_date, previous_close, post_close):
    """Value ordered reviewed entitlements across a suspension, not fake trades.

    Each later cum basis must equal the preceding theoretical distribution
    reference. Cash stays in cash; a later split never multiplies an earlier
    dividend. Rights and preprocessed sources still require a separate policy.
    """
    if not events or events[0].cum_date != previous_date or events[0].cum_close != previous_close:
        return None
    with localcontext() as ctx:
        ctx.prec = 40
        shares, cash, basis, last_effective = Decimal(1), Decimal(0), previous_close, previous_date
        for event in events:
            if (event.source_basis != "quoted_unadjusted" or event.rights_per_old_share
                    or event.cum_date < last_effective or event.cum_close != basis):
                return None
            factors = event.factors()
            cash += shares * event.cash_per_old_share
            shares *= event.share_multiplier
            basis = factors["distribution_reference"]
            last_effective = event.effective_date
        _positive(post_close, "post-event close")
        return (shares * post_close + cash) / previous_close


def adjusted_price_rows(rows: list[dict], events: list[ActionEvent], *, anchor=None,
                        unresolved_boundaries: list[tuple[str, date]] = (),
                        return_boundaries: list[tuple[str, date]] = (),
                        factor_boundaries: list[tuple[str, date]] | None = None,
                        strict_availability: bool = False) -> list[dict]:
    """Compute retrospective price levels and separately gated traded returns.

    ``anchor`` prevents future effective actions from changing earlier inputs.
    Strict historical availability additionally requires reviewed timestamps.
    With the legacy default every unresolved date stops factors and returns.
    An explicit factor boundary list selects the reviewed-action methodology:
    only identity/unit changes in that list and unavailable strict events stop
    factor propagation. All original continuity breaks still block returns.
    """
    if not rows:
        return []
    anchor = _date(anchor) if anchor else max(_date(r["trading_date"]) for r in rows)
    by_symbol = {}
    ids, boundaries = set(), set()
    for event in events:
        # Future records, including unreviewed revisions, are outside this
        # origin's inputs. Do not let their terms or identifiers affect it.
        if event.effective_date > anchor:
            continue
        if event.event_id in ids or (event.symbol, event.effective_date) in boundaries:
            raise ValueError("Duplicate economic event: compose same-date actions once")
        ids.add(event.event_id)
        boundaries.add((event.symbol, event.effective_date))
        event.factors()
        by_symbol.setdefault(event.symbol, []).append(event)
    unresolved = {}
    for symbol, value in unresolved_boundaries:
        unresolved.setdefault(symbol, set()).add(_date(value))
    if any((symbol, boundary) in boundaries for symbol, dates in unresolved.items() for boundary in dates):
        raise ValueError("An event cannot be both admitted and unresolved")
    return_only = {}
    for symbol, value in return_boundaries:
        return_only.setdefault(symbol, set()).add(_date(value))
    hard = {}
    for symbol, value in factor_boundaries or ():
        day = _date(value)
        if (symbol, day) in boundaries:
            raise ValueError("A factor boundary cannot also be an admitted action")
        hard.setdefault(symbol, set()).add(day)
        unresolved.setdefault(symbol, set()).add(day)
    groups = {}
    for row in rows:
        if _date(row["trading_date"]) <= anchor:
            groups.setdefault(row["source_symbol"], []).append(row)
    result = []
    for symbol, source_rows in sorted(groups.items()):
        source_rows = sorted(source_rows, key=lambda r: (_date(r["trading_date"]), r["source_row_ordinal"]))
        dates = [_date(r["trading_date"]) for r in source_rows]
        if len(set(dates)) != len(dates):
            raise ValueError("Duplicate security/date rows need review before adjustment")
        applicable = [e for e in by_symbol.get(symbol, []) if e.effective_date <= anchor]
        if strict_availability:
            for event in applicable:
                if event.availability_date is None or event.availability_date > anchor:
                    unresolved.setdefault(symbol, set()).add(event.effective_date)
                    hard.setdefault(symbol, set()).add(event.effective_date)
            applicable = [e for e in applicable if e.availability_date is not None and e.availability_date <= anchor]
        breaks = sorted(d for d in unresolved.get(symbol, set()) if d <= anchor)
        factor_breaks = breaks if factor_boundaries is None else sorted(
            d for d in hard.get(symbol, set()) if d <= anchor)
        if factor_boundaries is not None and any(e.source_basis != "quoted_unadjusted" for e in applicable):
            raise ValueError("Full-history factors require original, unadjusted source quotations")
        return_breaks = sorted(set(breaks) | {d for d in return_only.get(symbol, set()) if d <= anchor})
        applicable.sort(key=lambda e: e.effective_date)
        event_dates = [e.effective_date for e in applicable]
        capital_curve, distribution_curve, volume_curve = [Decimal(1)], [Decimal(1)], [Decimal(1)]
        with localcontext() as ctx:
            ctx.prec = 40
            for event in applicable:
                factors = event.factors()
                capital_curve.append(capital_curve[-1] * factors["capital_factor"])
                distribution_curve.append(distribution_curve[-1] * factors["distribution_factor"])
                multiplier = (event.share_multiplier if not event.rights_per_old_share
                              and event.source_basis == "quoted_unadjusted" else Decimal(1))
                volume_curve.append(volume_curve[-1] * multiplier)
        previous = None
        index, return_segment = Decimal(100), 0
        for position, (row, t) in enumerate(zip(source_rows, dates)):
            out = dict(row)
            segment = bisect_right(breaks, t)
            next_break = breaks[segment] if segment < len(breaks) else None
            continuity_anchor = dates[bisect_left(dates, next_break) - 1] if next_break else anchor
            factor_segment = bisect_right(factor_breaks, t)
            segment_anchor = anchor
            if factor_segment < len(factor_breaks):
                segment_anchor = dates[bisect_left(dates, factor_breaks[factor_segment]) - 1]
            first, last = bisect_right(event_dates, t), bisect_right(event_dates, segment_anchor)
            active = applicable[first:last]
            with localcontext() as ctx:
                ctx.prec = 40
                capital = capital_curve[last] / capital_curve[first]
                distribution = distribution_curve[last] / distribution_curve[first]
                volume = volume_curve[last] / volume_curve[first]
                if factor_boundaries is not None:
                    share_factor = Decimal(1) / volume
            if factor_boundaries is not None:
                out.update(factor_segment=f"{symbol}:basis:{factor_segment}",
                           continuity_anchor=continuity_anchor.isoformat(),
                           share_unit_factor=str(share_factor),
                           later_continuity_breaks=bisect_right(breaks, segment_anchor) - segment,
                           factor_crosses_continuity_break=any(
                               e.effective_date > continuity_anchor for e in active))
            out.update(adjustment_segment=f"{symbol}:{segment}",
                       adjustment_anchor=segment_anchor.isoformat(), origin_anchor=anchor.isoformat(),
                       capital_factor=str(capital), distribution_factor=str(distribution),
                       volume_share_basis_factor=str(volume), applied_event_ids=[e.event_id for e in active],
                       action_availability_policy=("require_documented_availability" if strict_availability
                                                   else "retrospective_evidence"))
            positive = all(positive_price(row.get(name + "_price_raw"))
                           for name in ["open", "high", "low", "close"])
            for name in ["open", "high", "low", "close"]:
                raw = row.get(name + "_price_raw")
                if factor_boundaries is not None:
                    out[name + "_share_adjusted"] = (
                        float(Decimal(str(raw)) * share_factor) if positive_price(raw) else None)
                out[name + "_capital_adjusted"] = float(Decimal(str(raw)) * capital) if positive_price(raw) else None
                out[name + "_distribution_adjusted"] = float(Decimal(str(raw)) * distribution) if positive_price(raw) else None
            raw_volume = row.get("traded_volume_shares_raw")
            out["volume_share_basis"] = (float(Decimal(str(raw_volume)) * volume)
                                         if raw_volume is not None and isfinite(raw_volume) and raw_volume >= 0 else None)
            valid_trade = recorded_trade(row)
            close_valid = positive_price(row.get('close_price_raw'))
            out.update(price_row_status=("POSITIVE_QUOTED_OHLC" if positive else
                       "POSITIVE_REPORTED_CLOSE" if close_valid else "INVALID_REPORTED_CLOSE"),
                       close_quote_eligible=close_valid,
                       recorded_trade_eligible=valid_trade,
                       gross_return=None, gross_return_index=None, gross_return_segment=f"{symbol}:tr:{return_segment}",
                       previous_traded_date=None, return_status="NO_PREVIOUS_TRADED_PRICE",
                       intervening_source_rows=0)
            prior_row = source_rows[position - 1] if position else None
            out['reported_carried_close'] = bool(close_valid and raw_volume == 0 and prior_row
                and row['close_price_raw'] == prior_row.get('close_price_raw')
                and bisect_right(breaks, dates[position - 1]) == segment
                and bisect_right(event_dates, dates[position - 1]) == first)
            if not valid_trade:
                out["return_status"] = "NO_VALID_RECORDED_TRADE"
            elif previous is not None:
                prev, prev_position = previous
                prev_date = _date(prev["trading_date"])
                crossing = applicable[bisect_right(event_dates, prev_date):bisect_right(event_dates, t)]
                out["previous_traded_date"] = prev_date.isoformat()
                out["intervening_source_rows"] = position - prev_position - 1
                blocked = bisect_right(return_breaks, t) > bisect_right(return_breaks, prev_date)
                if blocked:
                    status = ("UNRESOLVED_ACTION_BOUNDARY" if bisect_right(breaks, t) > bisect_right(breaks, prev_date)
                              else "SOURCE_GAP_RETURN_BOUNDARY")
                    wealth = None
                elif len(crossing) > 1:
                    wealth = gross_entitlement_chain(crossing, prev_date,
                              Decimal(str(prev["close_price_raw"])), Decimal(str(row["close_price_raw"])))
                    status = ("GROSS_ENTITLEMENT_CHAIN_RETURN" if wealth is not None
                              else "MULTIPLE_EVENTS_WITHOUT_INTERMEDIATE_TRADE")
                elif crossing:
                    event = crossing[0]
                    if event.cum_date != prev_date or event.cum_close != Decimal(str(prev["close_price_raw"])):
                        status, wealth = "CUM_PRICE_BINDING_MISMATCH", None
                    else:
                        wealth = event.gross_wealth_factor(Decimal(str(row["close_price_raw"])))
                        status = "GROSS_ENTITLEMENT_RETURN" if wealth is not None else "RIGHTS_OR_SOURCE_BASIS_POLICY_REQUIRED"
                else:
                    wealth = Decimal(str(row["close_price_raw"])) / Decimal(str(prev["close_price_raw"]))
                    status = "GROSS_PRICE_RETURN"
                out["return_status"] = status
                if wealth is not None:
                    index *= wealth
                    out["gross_return"] = float(wealth - 1)
                else:
                    return_segment += 1
                    index = Decimal(100)
                    out["gross_return_segment"] = f"{symbol}:tr:{return_segment}"
            if valid_trade:
                out["gross_return_index"] = float(index)
                previous = (row, position)
            result.append(out)
    return result
