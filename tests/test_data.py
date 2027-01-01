"""From register rows to comparable sales and a value."""

import io
from datetime import date

import pytest
from helpers import PARCEL, TODAY, fake_services, register_xml, row, sale

from plot_scout import register
from plot_scout.parcels import ParcelNotFound, find_parcel
from plot_scout.register import IncompleteDownload, download, parse
from plot_scout.sales import Sale, clean
from plot_scout.valuation import Plot, backtest, estimate

SINCE = date(2023, 1, 1)
PLOT = Plot(364_000, 519_000, 1_000, "housing")


def test_parsing_reverses_the_axis_order_of_the_service():
    original = row()
    assert parse(register_xml([original])) == [original]


def test_download_pages_through_everything_and_counts_hidden_rows(monkeypatch):
    monkeypatch.setattr(register, "PAGE", 2)
    rows = [row(gid=n) for n in range(5)]
    result = download("3021", SINCE, fake_services(rows, hidden=3))
    assert result.rows == rows
    assert result.hidden == 3


def test_short_page_is_retried_and_then_refused():
    complete = fake_services([row(gid=1), row(gid=2)])
    calls = []

    def flaky(url: str) -> bytes:
        calls.append(url)
        return complete(url) if len(calls) != 3 else register_xml([row(gid=1)])

    assert len(download("3021", SINCE, flaky).rows) == 2

    def broken(url: str) -> bytes:
        return complete(url) if "hits" in url else register_xml([row(gid=1)])

    with pytest.raises(IncompleteDownload):
        download("3021", SINCE, broken)


def test_dropped_connection_is_retried_and_then_reported(monkeypatch):
    answers = [ConnectionResetError(), ConnectionResetError(), io.BytesIO(b"ok")]
    pauses = []

    def urlopen(*_, **__):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(register.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(register.time, "sleep", pauses.append)
    assert register.http_get("https://example.com") == b"ok"
    assert len(pauses) == 2

    answers[:] = [ConnectionResetError() for _ in range(9)]
    with pytest.raises(ConnectionResetError):
        register.http_get("https://example.com")


@pytest.mark.parametrize(
    ("rows", "reason"),
    [
        ([row(), row(property_kind="nieruchomoscLokalowa")], "includes a building or flat"),
        ([row(sale_kind="sprzedazZBonifikata")], "not an open-market sale"),
        ([row(right="uzytkowanieWieczyste")], "not freehold"),
        ([row(sold_on=date(2201, 1, 25))], "impossible date"),
        ([row(sold_on=None)], "impossible date"),
        ([row(total_price=1.0)], "token price"),
        ([row(share="1/381")], "only shares or roads"),
        ([row(plan="terenDrogWewnetrznych")], "only shares or roads"),
        ([row(parcel_id=f"302104_2.0014.{n}") for n in range(5)], "bulk purchase"),
        ([row(), row(parcel_id="302104_2.0014.8", x=366_000.0)], "parcels far apart"),
        ([row(), row(parcel_id="302104_2.0014.8", plan="terenRolniczy")], "mixed zoning"),
    ],
)
def test_transactions_that_say_nothing_about_land_prices_are_dropped(rows, reason):
    assert clean(rows, TODAY) == ([], {reason: 1})


def test_price_is_divided_by_all_the_land_it_bought_but_not_by_road_shares():
    parts = [
        row(),
        row(parcel_id="302104_2.0014.8", area_ha=0.05),
        row(parcel_id="302104_2.0014.9", area_ha=0.4, share="1/20", plan="terenDrogWewnetrznych"),
    ]
    (result,), _ = clean(parts, TODAY)
    assert isinstance(result, Sale)
    assert result.area_m2 == pytest.approx(1_500)
    assert result.price_m2 == pytest.approx(200)


def test_estimate_needs_enough_evidence():
    assert estimate(PLOT, [sale(300, days_ago=n) for n in range(1, 5)], TODAY) is None


def test_estimate_ignores_the_future_other_zones_and_distant_sales():
    good = [sale(300, days_ago=n) for n in range(1, 7)]
    noise = [
        sale(900, days_ago=-5),
        sale(900, zone="no_plan"),
        sale(900, metres_east=9_000),
        sale(900, days_ago=2_000),
        sale(900, area_m2=5_000.0),
    ]
    result = estimate(PLOT, good + noise, TODAY)
    assert result is not None
    assert (result.low, result.middle, result.high) == (300_000, 300_000, 300_000)


def test_nearer_sales_weigh_more():
    near = [sale(300, days_ago=n) for n in range(1, 7)]
    far = [sale(600, days_ago=n, metres_east=6_000) for n in range(1, 7)]
    result = estimate(PLOT, near + far, TODAY)
    assert result is not None
    assert result.middle == 300_000


def test_backtest_compares_each_sale_with_earlier_ones_only():
    history = [sale(300, days_ago=n) for n in range(200, 210)]
    result = backtest([*history, sale(330, days_ago=10)], date(2026, 11, 1), TODAY, "housing")
    assert result.tested == 1
    assert result.median_error == pytest.approx(1 - 300 / 330)
    assert result.inside_range == 0


def test_cadastre_gives_position_and_true_area():
    parcel = find_parcel(PARCEL, fake_services([]))
    assert (parcel.area_m2, parcel.x, parcel.y) == (1_000, 364_025, 519_010)
    with pytest.raises(ParcelNotFound):
        find_parcel("302104_2.0014.404", fake_services([]))
