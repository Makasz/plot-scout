"""A fake register and cadastre that behave like the real ones, hidden rows included."""

from __future__ import annotations

import urllib.parse
from collections.abc import Callable
from datetime import date, timedelta

from plot_scout.register import Row
from plot_scout.sales import Sale
from plot_scout.scout import Scout
from plot_scout.store import Store

TODAY = date(2026, 12, 1)
PARCEL = "302104_2.0014.7/1"


def row(**changes: object) -> Row:
    fields: dict[str, object] = {
        "gid": 1,
        "transaction_id": "T1",
        "sale_kind": "wolnyRynek",
        "total_price": 300_000.0,
        "sold_on": date(2026, 5, 4),
        "property_kind": "nieruchomoscGruntowaNiezabudowana",
        "right": "wlasnoscNieruchomosciGruntowej",
        "share": "1/1",
        "parcel_id": PARCEL,
        "plan": "budownictwoMieszkanioweJednorodzinne",
        "area_ha": 0.1,
        "land_use": "gruntyRolne",
        "x": 364_000.0,
        "y": 519_000.0,
    }
    return Row(**{**fields, **changes})  # type: ignore[arg-type]


def sale(
    price_m2: float, *, days_ago: int = 100, metres_east: float = 0, **changes: object
) -> Sale:
    fields: dict[str, object] = {
        "transaction_id": f"{price_m2}-{days_ago}-{metres_east}",
        "sold_on": TODAY - timedelta(days=days_ago),
        "price": price_m2 * 1_000,
        "area_m2": 1_000.0,
        "zone": "housing",
        "parcel_ids": ("302104_2.0014.99/9",),
        "x": 364_010.0 + metres_east,
        "y": 519_010.0,
    }
    return Sale(**{**fields, **changes})  # type: ignore[arg-type]


def register_xml(rows: list[Row]) -> bytes:
    def member(r: Row) -> str:
        values = {
            "gid": r.gid,
            "TRAN_LOKALNY_ID_IIP": r.transaction_id,
            "TRAN_RODZAJ_TRANS": r.sale_kind,
            "TRAN_CENA_BRUTTO": r.total_price,
            "NIER_RODZAJ": r.property_kind,
            "NIER_PRAWO": r.right,
            "NIER_UDZIAL": r.share,
            "DZI_ID_DZIALKI": r.parcel_id,
            "DZI_PRZEZN_WMPZP": r.plan,
            "DZI_POW_EWID": r.area_ha,
            "DZI_SPOSOB_UZYT": r.land_use,
        }
        fields = "".join(f"<ms:{k}>{v}</ms:{k}>" for k, v in values.items())
        return (
            "<wfs:member><ms:dzialki><gml:boundedBy><gml:Envelope>"
            f"<gml:lowerCorner>{r.y - 10} {r.x - 10}</gml:lowerCorner>"
            f"<gml:upperCorner>{r.y + 10} {r.x + 10}</gml:upperCorner>"
            f"</gml:Envelope></gml:boundedBy>{fields}<ms:DOK_DATA>"
            f"<gml:timePosition>{r.sold_on or ''}</gml:timePosition></ms:DOK_DATA>"
            "</ms:dzialki></wfs:member>"
        )

    return _collection("".join(member(r) for r in rows), "unknown")


def _collection(content: str, matched: object) -> bytes:
    return (
        '<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" '
        'xmlns:ms="http://mapserver.gis.umn.edu/mapserver" '
        f'xmlns:gml="http://www.opengis.net/gml/3.2" numberMatched="{matched}">'
        f"{content}</wfs:FeatureCollection>"
    ).encode()


def fake_services(rows: list[Row], hidden: int = 0) -> Callable[[str], bytes]:
    """Serves `rows` for every county, with `hidden` more that are counted but never returned.

    As in the real service, hidden rows use up places in a page unless they are filtered out.
    """

    def fetch(url: str) -> bytes:
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        if "uldk" in url:
            if query["id"] != PARCEL:
                return "-1 brak wyników\n".encode()
            shape = (
                "POLYGON((364000 519000,364050 519000,364050 519020,364000 519020,364000 519000))"
            )
            return f"0\n{PARCEL}|Czerwonak|Bolechówko|SRID=2180;{shape}\n".encode()
        mapped_only = "BBOX" in query["filter"]
        if query.get("resultType") == "hits":
            return _collection("", len(rows) + (0 if mapped_only else hidden))
        start, count = int(query["startIndex"]), int(query["count"])
        slots: list[Row | None] = list(rows) if mapped_only else [*[None] * hidden, *rows]
        return register_xml([r for r in slots[start : start + count] if r is not None])

    return fetch


def scout_with(sales: list[Sale], budget: float | None = 400_000) -> Scout:
    scout = Scout(Store(), fetch=fake_services([]), today=lambda: TODAY)
    scout.store.replace_sales("3021", sales, rejected=_none(), hidden=0, today=TODAY)
    if budget:
        scout.store.budget = budget
    return scout


def _none():  # type: ignore[no-untyped-def]
    from collections import Counter

    return Counter()
