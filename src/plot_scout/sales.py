"""Turn register rows into comparable land sales, and say why each of the others was dropped.

A price belongs to a transaction, not to a parcel. Dividing it by the area of the parcel on
the same row gives nonsense whenever the deed also covers a flat, a house, a share in an
access road or a second parcel.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from math import hypot

from plot_scout.register import Row

MIN_PRICE = 1_000  # shares in roads are often sold for a token 1 zł
MAX_PARCELS = 4
MAX_SPREAD_M = 300
ROADS = {"terenDrogPublicznych", "terenDrogWewnetrznych"}
SINGLE_FAMILY = "budownictwoMieszkanioweJednorodzinne"
NO_PLAN = {"", "brakMPZPLubWZ"}


@dataclass(frozen=True, slots=True)
class Sale:
    transaction_id: str
    sold_on: date
    price: float
    area_m2: float
    zone: str
    parcel_ids: tuple[str, ...]
    x: float
    y: float

    @property
    def commune(self) -> str:
        return self.parcel_ids[0].split(".")[0]

    @property
    def price_m2(self) -> float:
        return self.price / self.area_m2


def zone_of(plan: str) -> str:
    """Reduce the register's zoning list to what matters to someone building a house."""
    uses = set(plan.split(";"))
    if SINGLE_FAMILY in uses:
        return "housing"
    if plan == "decyzjaWarunkiZabudowy":
        return "permit"
    if uses <= NO_PLAN:
        return "no_plan"
    return "other"


def clean(rows: Iterable[Row], today: date) -> tuple[list[Sale], Counter[str]]:
    transactions: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        transactions[row.transaction_id].append(row)
    sales: list[Sale] = []
    rejected: Counter[str] = Counter()
    for parts in transactions.values():
        result = _sale(parts, today)
        if isinstance(result, Sale):
            sales.append(result)
        else:
            rejected[result] += 1
    return sales, rejected


def _sale(parts: list[Row], today: date) -> Sale | str:
    first = parts[0]
    if any(p.property_kind != "nieruchomoscGruntowaNiezabudowana" for p in parts):
        return "includes a building or flat"
    if first.sale_kind != "wolnyRynek":
        return "not an open-market sale"
    if any(p.right != "wlasnoscNieruchomosciGruntowej" for p in parts):
        return "not freehold"
    if first.sold_on is None or not date(2000, 1, 1) <= first.sold_on <= today:
        return "impossible date"
    if first.total_price < MIN_PRICE:
        return "token price"
    # Shares in an access road come with the plot. They are in the price, not in the area.
    land = {
        p.parcel_id: p
        for p in parts
        if p.share == "1/1" and p.area_ha > 0 and not set(p.plan.split(";")) <= ROADS
    }
    if not land:
        return "only shares or roads"
    plots = list(land.values())
    if len(plots) > MAX_PARCELS:
        return "bulk purchase"
    if any(hypot(p.x - q.x, p.y - q.y) > MAX_SPREAD_M for p in plots for q in plots):
        return "parcels far apart"
    zones = {zone_of(p.plan) for p in plots}
    if len(zones) > 1:
        return "mixed zoning"
    area_ha = sum(p.area_ha for p in plots)
    return Sale(
        transaction_id=first.transaction_id,
        sold_on=first.sold_on,
        price=first.total_price,
        area_m2=area_ha * 10_000,
        zone=zones.pop(),
        parcel_ids=tuple(sorted(land)),
        x=sum(p.x * p.area_ha for p in plots) / area_ha,
        y=sum(p.y * p.area_ha for p in plots) / area_ha,
    )
