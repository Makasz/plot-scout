"""The public files: what they contain, what they leave out, and when they are refused."""

import json
import shutil
import subprocess
from collections import Counter
from importlib.resources import files

import pytest
from helpers import PARCEL, TODAY, fake_services, row, sale, scout_with

from plot_scout.parcels import find_parcel
from plot_scout.publish import PublishRefused, publish
from plot_scout.scout import Scout
from plot_scout.valuation import Plot, estimate

COUNTY = [
    sale(200 + 7 * n, days_ago=1 + 9 * n, metres_east=130 * n, area_m2=700.0 + 40 * n)
    for n in range(30)
]
# Latitude and longitude with their EPSG:2180 position, from PROJ.
PROJ_POINTS = [
    ((52.41, 16.93), (359245.35, 506913.63)),
    ((52.6, 16.5), (330742.50, 528960.59)),
    ((52.2, 17.4), (390685.64, 482753.65)),
]
CITY = [sale(900, days_ago=400, parcel_ids=("306401_1.0001.1",))]


def scout(county=COUNTY, city=CITY) -> Scout:  # type: ignore[no-untyped-def]
    result = scout_with(county)
    result.store.replace_sales("3064", city, Counter(), hidden=7, today=TODAY)
    return result


def read(folder, name):  # type: ignore[no-untyped-def]
    return json.loads((folder / "data" / name).read_text())


def test_nothing_private_or_pointing_to_one_home_is_published(tmp_path):
    buyer = scout()
    buyer.store.budget = 413_579
    buyer.record_listing(
        url="https://example.com/secret-plot", title="Secret plot", price=387_654, area_m2=1_000
    )
    publish(buyer, tmp_path)
    everything = "".join(p.read_text() for p in (tmp_path / "data").iterdir())
    for private in ("413579", "387654", "secret", "Secret", ".0014.", ".0001.", "364010"):
        assert private not in everything
    rows = read(tmp_path, "sales.json")["rows"]
    assert len(rows) == len(COUNTY) + len(CITY)
    assert all(x % 100 == 0 and y % 100 == 0 for *_, x, y in rows)


def test_only_sales_that_the_estimate_uses_are_published(tmp_path):
    old = sale(300, days_ago=3 * 365 + 1, transaction_id="old")
    last = sale(300, days_ago=3 * 365, transaction_id="last")
    publish(scout(county=[*COUNTY, old, last]), tmp_path)
    days = [r[0] for r in read(tmp_path, "sales.json")["rows"]]
    assert str(last.sold_on) in days
    assert str(old.sold_on) not in days


def test_objections_are_respected(tmp_path):
    mine = sale(300, parcel_ids=("302104_2.0014.5", "302104_2.0014.6"))
    source = scout(county=[*COUNTY, mine])
    assert publish(source, tmp_path) == len(COUNTY) + 2
    assert publish(source, tmp_path, ["302104_2.0014.6"]) == len(COUNTY) + 1


def test_page_makes_no_claim_about_worth_and_loads_no_outside_code():
    page = files("plot_scout").joinpath("site/index.html").read_text()
    assert "not a valuation" in page
    assert "privacy.html" in page
    assert '<script src="http' not in page
    for claim in ("Value this plot", "is this plot worth", "appraised"):
        assert claim not in page


def test_status_says_how_old_and_how_good_the_data_is(tmp_path):
    publish(scout(), tmp_path)
    status = read(tmp_path, "status.json")
    assert status["read_on"] == str(TODAY)
    assert status["counties"]["3064"]["hidden_rows"] == 7
    assert status["accuracy"]["housing"]["sales_tested"] > 0


@pytest.mark.parametrize(
    "broken",
    [scout(county=[]), scout(city=[]), scout(county=COUNTY[:20])],
    ids=["no county sales", "no city sales", "a third of the sales gone"],
)
def test_suspicious_data_never_replaces_what_is_published(tmp_path, broken):
    publish(scout(), tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    with pytest.raises(PublishRefused):
        publish(broken, tmp_path)
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


def in_browser_code(script: str, argument: object) -> object:
    """Run a snippet against the page's own module."""
    if shutil.which("node") is None:
        pytest.skip("needs Node.js")
    module = files("plot_scout").joinpath("site/value.js")
    code = f"""
        import {{ readFileSync }} from "node:fs";
        const page = await import("data:text/javascript;base64," +
          readFileSync({json.dumps(str(module))}).toString("base64"));
        const input = JSON.parse(readFileSync(0, "utf8"));
        console.log(JSON.stringify({script}));
    """
    done = subprocess.run(
        ["node", "--input-type=module", "-e", code],
        input=json.dumps(argument),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(done.stdout)


def test_page_and_command_line_give_the_same_values(tmp_path):
    source = scout()
    publish(source, tmp_path)
    published = read(tmp_path, "sales.json")
    plots = [
        Plot(364_000.0 + 400 * n, 519_000.0 + 900 * n, 500.0 + 150 * n, zone)
        for n in range(9)
        for zone in ("housing", "other")
    ]
    fields = [{"x": p.x, "y": p.y, "area_m2": p.area_m2, "zone": p.zone} for p in plots]
    answers = in_browser_code(
        "input.plots.map((p) => page.estimate(p, page.readSales(input.data), input.today))",
        {"plots": fields, "data": published, "today": str(TODAY)},
    )
    rounded = [
        sale(
            0,
            **{
                "sold_on": s.sold_on,
                "price": s.price,
                "area_m2": s.area_m2,
                "zone": s.zone,
                "x": round(s.x, -2),
                "y": round(s.y, -2),
            },
        )
        for s in source.sales
    ]
    valued = 0
    for plot, answer in zip(plots, answers, strict=True):  # type: ignore[call-overload]
        expected = estimate(plot, rounded, TODAY)
        if expected is None:
            assert answer is None
            continue
        valued += 1
        for name in ("low", "middle", "high"):
            assert answer[name] == pytest.approx(getattr(expected, name))
        # A range can stay the same by luck. The weights can't.
        weights = [c["weight"] for c in answer["comparables"]]
        assert weights == pytest.approx([c.weight for c in expected.comparables])
    assert 3 < valued < len(plots)


def test_page_reads_the_cadastre_like_the_command_line():
    fetch = fake_services([row()])
    answer = fetch(f"https://uldk.gugik.gov.pl/?id={PARCEL}").decode()
    parcel = find_parcel(PARCEL, fetch)
    found = in_browser_code("page.readParcel(input)", answer)
    assert found == {
        "id": parcel.parcel_id,
        "place": parcel.place,
        "x": parcel.x,
        "y": parcel.y,
        "area_m2": parcel.area_m2,
    }
    assert in_browser_code("page.readParcel(input)", "-1 brak wyników\n") is None


def test_page_places_points_on_the_national_grid():
    answer = in_browser_code(
        "input.map(([lat, lon]) => [page.toGrid(lat, lon), "
        "page.toDegrees(...Object.values(page.toGrid(lat, lon)))])",
        [point for point, _ in PROJ_POINTS],
    )
    for ((lat, lon), (x, y)), (grid, back) in zip(PROJ_POINTS, answer, strict=True):  # type: ignore[call-overload]
        assert (grid["x"], grid["y"]) == pytest.approx((x, y), abs=0.1)
        assert back == pytest.approx([lat, lon], abs=1e-6)
