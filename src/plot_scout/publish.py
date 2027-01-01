"""Write the public service as plain files: a page, the sales and how accurate the values are.

Any static host can serve the result. It is built from the register alone. Listings, messages
and the budget are never read here.
"""

from __future__ import annotations

import json
from collections.abc import Collection
from dataclasses import replace
from datetime import date, timedelta
from importlib.resources import files
from pathlib import Path

from plot_scout.register import COUNTIES
from plot_scout.sales import Sale
from plot_scout.scout import Scout
from plot_scout.valuation import MAX_AGE_DAYS, backtest

SOURCE = "Rejestr Cen Nieruchomości (Property Price Register), geoportal.gov.pl"
COLUMNS = ["sold_on", "price_pln", "area_m2", "zone", "commune", "x", "y"]
GRID_M = -2  # digits for round(): positions are published to the nearest 100 m
SMALLEST_SHARE = 0.8  # of the sales published last time


class PublishRefused(RuntimeError):
    """The new data looks wrong. What is already published stays."""


def publish(scout: Scout, out: Path, excluded: Collection[str] = ()) -> int:
    """Replace the files in `out` and return the number of sales, or raise and change nothing.

    `excluded` holds the parcel numbers of people who objected to being included.
    """
    # Parcel numbers stay out of the files, and positions are rounded. The valuation does not
    # need either, and together with a price they point to one family's home.
    everything = [
        replace(s, x=round(s.x, GRID_M), y=round(s.y, GRID_M))
        for s in scout.sales
        if not set(s.parcel_ids) & set(excluded)
    ]
    read_on = min(c.refreshed_on for c in scout.store.coverage())
    # Older sales only serve to measure the accuracy. The estimate never uses them.
    oldest = date.fromisoformat(read_on) - timedelta(days=MAX_AGE_DAYS)
    sales = [s for s in everything if s.sold_on >= oldest]
    _check(sales, out / "data" / "sales.json")
    documents = {
        "sales.json": {
            "source": SOURCE,
            "read_on": read_on,
            "crs": "EPSG:2180",
            "columns": COLUMNS,
            "rows": [
                [str(s.sold_on), s.price, round(s.area_m2), s.zone, s.commune, s.x, s.y]
                for s in sorted(sales, key=lambda s: (s.sold_on, s.transaction_id))
            ],
        },
        "status.json": {
            "source": SOURCE,
            "read_on": read_on,
            "sales": len(sales),
            "counties": {
                c.county: {
                    "name": COUNTIES.get(c.county, c.county),
                    "newest_sale": c.newest_sale,
                    "hidden_rows": c.hidden_rows,
                    "dropped": c.rejected,
                }
                for c in scout.store.coverage()
            },
            "accuracy": _accuracy(scout, everything),
        },
    }
    (out / "data").mkdir(parents=True, exist_ok=True)
    for name, document in documents.items():
        _write(out / "data" / name, json.dumps(document, ensure_ascii=False).encode())
    for asset in files("plot_scout").joinpath("site").iterdir():
        _write(out / asset.name, asset.read_bytes())
    return len(sales)


def _check(sales: list[Sale], published: Path) -> None:
    """A register that answers, but with little or nothing, must not empty the service."""
    for county, name in COUNTIES.items():
        if not any(s.parcel_ids[0].startswith(county) for s in sales):
            raise PublishRefused(f"no sales for {name}")
    if published.exists():
        before = len(json.loads(published.read_bytes())["rows"])
        if len(sales) < SMALLEST_SHARE * before:
            raise PublishRefused(f"only {len(sales)} sales, where {before} were published before")


def _accuracy(scout: Scout, sales: list[Sale]) -> dict[str, object]:
    """Measured on the rounded positions, because those are what the page uses."""
    end = scout.today() + timedelta(days=1)
    result: dict[str, object] = {}
    for zone in ("housing", "no_plan"):
        measured = backtest(sales, end - timedelta(days=365), end, zone)
        if measured.tested:
            result[zone] = {
                "sales_tested": measured.tested,
                "median_error": round(measured.median_error, 3),
                "within_20_percent": round(measured.within_20_percent, 3),
                "price_inside_range": round(measured.inside_range, 3),
            }
    return result


def _write(path: Path, content: bytes) -> None:
    """Swap the file in whole, so that a reader never sees half of it."""
    partial = path.with_name(path.name + ".partial")
    partial.write_bytes(content)
    partial.replace(path)
