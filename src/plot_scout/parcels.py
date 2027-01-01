"""Look up a parcel's true position and area in the national cadastre (ULDK)."""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass

from plot_scout.register import Fetch, http_get

SERVICE = "https://uldk.gugik.gov.pl/"


class ParcelNotFound(LookupError):
    pass


@dataclass(frozen=True, slots=True)
class Parcel:
    parcel_id: str
    place: str
    x: float
    y: float
    area_m2: float


def find_parcel(parcel_id: str, fetch: Fetch = http_get) -> Parcel:
    query = {
        "request": "GetParcelById",
        "id": parcel_id,
        "result": "id,commune,region,geom_wkt",
        "srid": "2180",
    }
    answer = fetch(f"{SERVICE}?{urllib.parse.urlencode(query)}").decode()
    status, _, body = answer.partition("\n")
    if status.strip() != "0":
        raise ParcelNotFound(parcel_id)
    found_id, commune, region, shape = body.splitlines()[0].split("|")
    rings = [
        [(float(x), float(y)) for x, y in (pair.split()[:2] for pair in ring.split(","))]
        for ring in re.findall(r"\(([^()]+)\)", shape)
    ]
    outline = rings[0]
    return Parcel(
        parcel_id=found_id,
        place=f"{region}, {commune}",
        x=(min(x for x, _ in outline) + max(x for x, _ in outline)) / 2,
        y=(min(y for _, y in outline) + max(y for _, y in outline)) / 2,
        area_m2=_area(outline) - sum(_area(hole) for hole in rings[1:]),
    )


def _area(ring: list[tuple[float, float]]) -> float:
    shifted = ring[1:] + ring[:1]
    return abs(sum(a * d - b * c for (a, b), (c, d) in zip(ring, shifted, strict=True))) / 2
