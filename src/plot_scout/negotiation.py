"""Decide the next offer with fixed rules, and check what a message may say about money.

The language model phrases messages. It does not choose the numbers.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from plot_scout.valuation import Estimate

LOWEST_OPENING = 0.75  # of the asking price: below this a seller tends to stop answering
STEP = 1_000


@dataclass(frozen=True, slots=True)
class Advice:
    action: str  # confirm, research, wait, offer, accept or stop
    offer: int | None
    reason: str


def next_move(
    seller_price: float,
    estimate: Estimate | None,
    budget: float | None,
    our_offers: Sequence[int] = (),
) -> Advice:
    """`seller_price` is the seller's latest figure: the asking price or a counter-offer."""
    if estimate is None:
        return Advice("research", None, "Too few comparable sales to justify any offer.")
    if budget is None:
        return Advice("research", None, "No budget is set. The buyer must set one first.")
    ceiling = _round_down(min(budget, estimate.fair_high))

    if our_offers:
        last = max(our_offers)
        target = min(seller_price, ceiling)
        if seller_price <= ceiling and seller_price - last <= 0.02 * seller_price:
            return Advice(
                "accept", round(seller_price), "The gap is under 2% and the price is supported."
            )
        offer = _round_down(last + (target - last) / 2)
        if offer <= last:
            return Advice(
                "stop", None, "Recent sales do not support a higher offer. Hold or leave."
            )
        return Advice("offer", offer, "Moves half of the remaining distance, in smaller steps.")

    if seller_price * LOWEST_OPENING > ceiling:
        return Advice(
            "wait", None, "The price is far above what can be justified. Watch for a cut."
        )
    opening = max(min(estimate.fair_low, 0.95 * seller_price), LOWEST_OPENING * seller_price)
    reason = "Three in four comparable sales were more expensive than this opening."
    if estimate.fair_low < LOWEST_OPENING * seller_price:
        reason = "A quarter below the asking price, the lowest opening likely to get an answer."
    elif estimate.fair_low > 0.95 * seller_price:
        reason = "Already cheap for the area. Find out why before offering."
    return Advice("offer", min(_round_down(opening), ceiling), reason)


def _round_down(value: float) -> int:
    return int(value // STEP * STEP)


UNITS = {"tys": 1_000, "k": 1_000, "mln": 1_000_000}
AMOUNT = re.compile(
    r"(?<![\d/.,])(\d{1,3}(?:[ .\u00a0\u202f]\d{3})+|\d+)(?:,(\d+))?"
    r"\s*(tys|k\b|mln)?\.?\s*(zł|pln)?",
    re.IGNORECASE,
)


def amounts(text: str) -> set[int]:
    """Money amounts in a message, including bare numbers the size of a plot price."""
    found = set()
    for whole, fraction, unit, currency in AMOUNT.findall(text):
        value = float(re.sub(r"\D", "", whole) + "." + (fraction or "0"))
        value *= UNITS.get(unit.lower(), 1)
        if currency or unit or 10_000 <= value < 10_000_000:
            found.add(round(value))
    return found
