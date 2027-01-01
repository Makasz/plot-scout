"""Estimate what a plot would sell for from recent sales near it, with an honest range."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from math import exp, hypot, log
from statistics import median

from plot_scout.sales import Sale

MAX_DISTANCE_M = 8_000
MAX_AGE_DAYS = 3 * 365
MAX_AREA_RATIO = 3.0
NEIGHBOURS = 12
MIN_COMPARABLES = 5


@dataclass(frozen=True, slots=True)
class Plot:
    x: float
    y: float
    area_m2: float
    zone: str


@dataclass(frozen=True, slots=True)
class Comparable:
    sale: Sale
    distance_m: float
    weight: float


@dataclass(frozen=True, slots=True)
class Estimate:
    low: float  # 5th percentile of comparable prices, scaled to this plot
    fair_low: float  # 25th
    middle: float
    fair_high: float  # 75th
    high: float  # 95th
    comparables: tuple[Comparable, ...]


def estimate(plot: Plot, sales: Iterable[Sale], as_of: date) -> Estimate | None:
    """Price range for the whole plot, or None if there is too little evidence.

    Only sales before `as_of` are used, so the same function can be tested on history.
    """
    nearby = []
    for sale in sales:
        age = (as_of - sale.sold_on).days
        ratio = abs(log(sale.area_m2 / plot.area_m2))
        distance = hypot(sale.x - plot.x, sale.y - plot.y)
        if (
            sale.zone == plot.zone
            and 0 < age <= MAX_AGE_DAYS
            and ratio <= log(MAX_AREA_RATIO)
            and distance <= MAX_DISTANCE_M
        ):
            weight = exp(-distance / 1_500 - age / 700 - ratio / 0.6)
            nearby.append(Comparable(sale, distance, weight))
    if len(nearby) < MIN_COMPARABLES:
        return None
    best = sorted(nearby, key=lambda c: -c.weight)[:NEIGHBOURS]
    low, fair_low, middle, fair_high, high = (
        _quantile(best, q) * plot.area_m2 for q in (0.05, 0.25, 0.5, 0.75, 0.95)
    )
    return Estimate(low, fair_low, middle, fair_high, high, tuple(best))


def _quantile(comparables: Sequence[Comparable], q: float) -> float:
    """Weighted quantile of price per square metre."""
    ordered = sorted(comparables, key=lambda c: c.sale.price_m2)
    target = q * sum(c.weight for c in ordered)
    running = 0.0
    for comparable in ordered:
        running += comparable.weight
        if running >= target:
            return comparable.sale.price_m2
    return ordered[-1].sale.price_m2


@dataclass(frozen=True, slots=True)
class Accuracy:
    tested: int
    skipped: int
    median_error: float
    within_20_percent: float
    inside_range: float
    baseline_error: float  # median price per m² in the same commune and zone


def backtest(sales: Sequence[Sale], start: date, end: date, zone: str) -> Accuracy:
    """Value each sale in [start, end) using only earlier ones, then compare with its price."""
    errors, baseline, inside, skipped = [], [], 0, 0
    for actual in sales:
        if not start <= actual.sold_on < end or actual.zone != zone:
            continue
        plot = Plot(actual.x, actual.y, actual.area_m2, zone)
        result = estimate(plot, sales, actual.sold_on)
        peers = [
            s.price_m2
            for s in sales
            if s.commune == actual.commune
            and s.zone == zone
            and 0 < (actual.sold_on - s.sold_on).days <= MAX_AGE_DAYS
        ]
        if result is None or not peers:
            skipped += 1
            continue
        errors.append(abs(result.middle / actual.price - 1))
        baseline.append(abs(median(peers) * actual.area_m2 / actual.price - 1))
        inside += result.low <= actual.price <= result.high
    if not errors:
        return Accuracy(0, skipped, 0, 0, 0, 0)
    return Accuracy(
        tested=len(errors),
        skipped=skipped,
        median_error=median(errors),
        within_20_percent=sum(e <= 0.2 for e in errors) / len(errors),
        inside_range=inside / len(errors),
        baseline_error=median(baseline),
    )
