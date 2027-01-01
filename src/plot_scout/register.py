"""Client for the Polish Property Price Register (Rejestr Cen Nieruchomości, RCN).

The register records what buyers paid, taken from notarial deeds. One row is one parcel
within one transaction. Notaries' names, deed numbers and addresses are never read.
"""

from __future__ import annotations

import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

SERVICE = "https://mapy.geoportal.gov.pl/wss/service/rcn"
PAGE = 2000
ATTEMPTS = 4
PAUSES_S = (2, 8, 20)  # between attempts when the connection fails
FES = "http://www.opengis.net/fes/2.0"
MS = "{http://mapserver.gis.umn.edu/mapserver}"
GML = "{http://www.opengis.net/gml/3.2}"

ANYWHERE_IN_POLAND = (
    "<fes:BBOX><fes:ValueReference>GEOMETRIA</fes:ValueReference>"
    '<gml:Envelope xmlns:gml="http://www.opengis.net/gml/3.2" '
    'srsName="urn:ogc:def:crs:EPSG::2180">'
    "<gml:lowerCorner>100000 100000</gml:lowerCorner>"
    "<gml:upperCorner>900000 900000</gml:upperCorner></gml:Envelope></fes:BBOX>"
)

COUNTIES = {"3064": "Poznań", "3021": "powiat poznański"}

Fetch = Callable[[str], bytes]


class IncompleteDownload(RuntimeError):
    """Rows are missing that the service should have returned. Keep the previous data."""


@dataclass(frozen=True, slots=True)
class Download:
    rows: list[Row]
    hidden: int  # registered, but not obtainable from this service


@dataclass(frozen=True, slots=True)
class Row:
    """One parcel within one transaction, as registered."""

    gid: int
    transaction_id: str
    sale_kind: str
    total_price: float  # of the whole transaction, repeated on each of its rows
    sold_on: date | None
    property_kind: str
    right: str
    share: str
    parcel_id: str
    plan: str
    area_ha: float
    land_use: str
    x: float  # EPSG:2180 easting, metres
    y: float  # EPSG:2180 northing, metres


def http_get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "plot-scout"})
    for pause in (*PAUSES_S, None):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body: bytes = response.read()
            return body
        except OSError:
            # A refresh makes dozens of requests. One dropped connection must not end it.
            if pause is None:
                raise
            time.sleep(pause)
    raise AssertionError("unreachable")


def page_url(county: str, since: date, *, mapped_only: bool = False, **extra: object) -> str:
    def condition(operator: str, field: str, value: str) -> str:
        return (
            f"<fes:{operator}><fes:ValueReference>{field}</fes:ValueReference>"
            f"<fes:Literal>{value}</fes:Literal></fes:{operator}>"
        )

    where = condition("PropertyIsEqualTo", "TERYT", county)
    where += condition("PropertyIsGreaterThanOrEqualTo", "DOK_DATA", since.isoformat())
    if mapped_only:
        where += ANYWHERE_IN_POLAND
    query = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": "ms:dzialki",
        "filter": f'<fes:Filter xmlns:fes="{FES}"><fes:And>{where}</fes:And></fes:Filter>',
        **extra,
    }
    return f"{SERVICE}?{urllib.parse.urlencode(query)}"


def download(county: str, since: date, fetch: Fetch = http_get) -> Download:
    """Download every obtainable parcel sale in a county, or raise if any is missing.

    The service counts rows that have no geometry but never returns them, and gives no sign
    of it. They are counted here, because they can hide whole years of sales.
    """

    def count(mapped_only: bool) -> int:
        url = page_url(county, since, mapped_only=mapped_only, resultType="hits")
        return int(ET.fromstring(fetch(url)).attrib["numberMatched"])

    registered, mapped = count(mapped_only=False), count(mapped_only=True)
    rows: dict[int, Row] = {}
    for start in range(0, mapped, PAGE):
        # Unless they are filtered out, hidden rows use up places in a page: it comes back
        # short, and looks like the last one.
        url = page_url(county, since, mapped_only=True, count=PAGE, startIndex=start, sortBy="gid")
        rows.update((row.gid, row) for row in _full_page(url, min(PAGE, mapped - start), fetch))
    if len(rows) != mapped:
        raise IncompleteDownload(f"expected {mapped} rows for {county}, received {len(rows)}")
    return Download(list(rows.values()), hidden=registered - mapped)


def _full_page(url: str, expected: int, fetch: Fetch) -> list[Row]:
    """Fetch a page and check its length, asking again if the service fell short."""
    received = 0
    for _ in range(ATTEMPTS):
        page = parse(fetch(url))
        if len(page) == expected:
            return page
        received = len(page)
    raise IncompleteDownload(f"expected {expected} rows, received {received}: {url}")


def parse(document: bytes) -> list[Row]:
    return [_row(element) for element in ET.fromstring(document).iter(f"{MS}dzialki")]


def _row(element: ET.Element) -> Row:
    def text(field: str) -> str:
        return (element.findtext(f"{MS}{field}") or "").strip()

    x, y = _centre(element)
    return Row(
        gid=int(text("gid")),
        transaction_id=text("TRAN_LOKALNY_ID_IIP"),
        sale_kind=text("TRAN_RODZAJ_TRANS"),
        total_price=float(text("TRAN_CENA_BRUTTO") or 0),
        sold_on=_date(element.findtext(f"{MS}DOK_DATA/{GML}timePosition")),
        property_kind=text("NIER_RODZAJ"),
        right=text("NIER_PRAWO"),
        share=text("NIER_UDZIAL"),
        parcel_id=text("DZI_ID_DZIALKI"),
        plan=text("DZI_PRZEZN_WMPZP"),
        area_ha=float(text("DZI_POW_EWID") or 0),
        land_use=text("DZI_SPOSOB_UZYT"),
        x=x,
        y=y,
    )


def _date(value: str | None) -> date | None:
    try:
        return date.fromisoformat((value or "").strip()[:10])
    except ValueError:
        return None


def _centre(element: ET.Element) -> tuple[float, float]:
    """Centre of the bounding box. The service lists northing before easting."""
    envelope = element.find(f"{GML}boundedBy/{GML}Envelope")
    if envelope is None:
        return 0.0, 0.0
    low = [float(v) for v in envelope.findtext(f"{GML}lowerCorner", "0 0").split()]
    high = [float(v) for v in envelope.findtext(f"{GML}upperCorner", "0 0").split()]
    return (low[1] + high[1]) / 2, (low[0] + high[0]) / 2
