"""Advice, the rules on messages, and the limits of the agent."""

import asyncio
import json
from datetime import timedelta

import pytest
from helpers import PARCEL, TODAY, fake_services, row, sale, scout_with
from mcp.server.mcpserver.exceptions import ToolError

from plot_scout import cli
from plot_scout.agent import build
from plot_scout.negotiation import amounts, next_move
from plot_scout.scout import MessageRefused, Scout
from plot_scout.store import Store
from plot_scout.valuation import Estimate

VALUE = Estimate(250_000, 280_000, 300_000, 320_000, 350_000, ())
SALES = [sale(p, days_ago=n) for n, p in enumerate((260, 280, 290, 300, 310, 320, 340), 1)]


def listing(scout: Scout, price: int = 330_000, **changes: object) -> int:
    fields: dict[str, object] = {
        "url": "https://example.com/1",
        "title": "Działka w Bolechówku",
        "price": price,
        "area_m2": 1_000,
        "zone": "housing",
        "parcel_id": PARCEL,
    }
    return scout.record_listing(**{**fields, **changes})  # type: ignore[arg-type]


def confirmed(scout: Scout, *args: int, **changes: object) -> int:
    """A listing whose price and facts the buyer has checked."""
    plot = listing(scout, *args, **changes)
    scout.confirm(plot, scout.terms(plot))
    return plot


# -- Negotiation ---------------------------------------------------------------------------


def test_opening_is_backed_by_comparables():
    assert next_move(330_000, VALUE, 400_000).offer == 280_000


def test_opening_is_never_insulting_and_overpriced_plots_are_left_alone():
    assert next_move(400_000, VALUE, 400_000).offer == 300_000
    assert next_move(500_000, VALUE, 900_000).action == "wait"


def test_offers_rise_in_shrinking_steps_to_a_ceiling_and_then_stop():
    offers, steps = [280_000], []
    while (advice := next_move(330_000, VALUE, 400_000, offers)).offer:
        steps.append(advice.offer - offers[-1])
        offers.append(advice.offer)
    assert advice.action == "stop"
    assert steps == sorted(steps, reverse=True)
    assert max(offers) <= VALUE.fair_high


@pytest.mark.parametrize("budget", [290_000, 310_000, 1_000_000])
def test_no_offer_ever_exceeds_the_budget_or_the_evidence(budget):
    for asking in range(200_000, 600_000, 7_000):
        offers: list[int] = []
        for _ in range(20):
            advice = next_move(asking, VALUE, budget, offers)
            if advice.offer is None:
                break
            assert advice.offer <= min(budget, VALUE.fair_high, asking)
            offers.append(advice.offer)


def test_supported_counter_offer_is_accepted_when_the_gap_is_small():
    assert next_move(303_000, VALUE, 400_000, [300_000]).action == "accept"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Proponuję 280 000 zł.", {280_000}),
        ("Proponuję 280.000 PLN", {280_000}),
        ("maksymalnie 410 tys. zł", {410_000}),
        ("do 0,41 mln", {410_000}),
        ("mogę dać 410k", {410_000}),
        ("mogę dać 410000", {410_000}),
        ("Działka ma 1 200 m2, nr 351/336, tel. 600 700 800", set()),
    ],
)
def test_amounts_are_recognised_however_they_are_written(text, expected):
    assert amounts(text) == expected


# -- Messages ------------------------------------------------------------------------------


def test_offer_must_be_the_advised_one_and_appear_in_the_text():
    scout = scout_with(SALES)
    plot = confirmed(scout)
    offer = scout.advise(plot).offer
    assert offer is not None
    scout.draft(plot, f"Dzień dobry, proponuję {offer} zł.", offer)
    with pytest.raises(MessageRefused):
        scout.draft(plot, "Proponuję 320 000 zł.", 320_000)
    with pytest.raises(MessageRefused):
        scout.draft(plot, "Proponuję dobrą cenę.", offer)


def test_message_cannot_name_other_amounts_but_may_quote_the_seller():
    scout = scout_with(SALES)
    plot = confirmed(scout)
    with pytest.raises(MessageRefused):
        scout.draft(plot, "Mam budżet 400 tys. zł. Czy cena jest do negocjacji?")
    scout.draft(plot, "Czy cena 330 000 zł jest do negocjacji?")


def test_rules_are_checked_again_at_approval():
    scout = scout_with(SALES)
    plot = confirmed(scout)
    offer = scout.advise(plot).offer
    draft = scout.draft(plot, f"Proponuję {offer} zł.", offer)
    scout.store.budget = 250_000
    with pytest.raises(MessageRefused):
        scout.approve(draft)
    assert [m.status for m in scout.store.messages()] == ["draft"]


def test_approval_needs_a_terminal(tmp_path, monkeypatch, capsys):
    path = str(tmp_path / "db.sqlite")
    scout = Scout(Store(path), fetch=fake_services([]), today=lambda: TODAY)
    scout.draft(listing(scout), "Dzień dobry, czy działka jest dostępna?")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    assert cli.main(["--db", path, "approve", "1"]) == 1
    assert "person at a terminal" in capsys.readouterr().err

    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    answers = iter(["yes", "sent"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert cli.main(["--db", path, "approve", "1"]) == 0
    assert [m.status for m in Store(path).messages()] == ["sent"]


# -- Listings ------------------------------------------------------------------------------


def test_report_shows_price_cuts_the_earlier_sale_and_a_false_area():
    earlier = sale(200, days_ago=900, parcel_ids=(PARCEL,))
    scout = scout_with([*SALES, earlier])
    listing(scout, 360_000, area_m2=1_200)
    scout.today = lambda: TODAY + timedelta(days=30)
    plot = listing(scout, 330_000, area_m2=1_200)
    report = scout.report(plot)
    assert [p["price"] for p in report["price_history"]] == [360_000, 330_000]  # type: ignore
    assert report["earlier_sales_of_this_parcel"][0]["price"] == 200_000  # type: ignore
    assert any("1200 m²" in q and "1000 m²" in q for q in report["to_check"])  # type: ignore


def test_seeing_a_listing_again_keeps_what_was_known():
    scout = scout_with(SALES)
    plot = listing(scout)
    assert listing(scout, 320_000, zone="unknown", parcel_id=None) == plot
    saved = scout.store.listing(plot)
    assert (saved.parcel_id, saved.zone) == (PARCEL, "housing")


def test_shortlist_ranks_by_value_and_puts_unknowns_last():
    scout = scout_with(SALES)
    listing(scout, 200_000, url="u1", title="unknown zone", zone="unknown")
    listing(scout, 360_000, url="u2", title="dear")
    listing(scout, 270_000, url="u3", title="cheap")
    assert [item["title"] for item in scout.shortlist()] == ["cheap", "dear", "unknown zone"]


def test_stale_register_data_is_pointed_out():
    scout = scout_with([sale(300, days_ago=400 + n) for n in range(6)])
    assert any("newest sale" in q for q in scout.report(listing(scout))["to_check"])  # type: ignore


def test_failed_refresh_keeps_the_previous_sales():
    scout = scout_with(SALES)
    complete = fake_services([row()])
    scout.fetch = lambda url: complete(url) if "hits" in url else b"<error/>"
    with pytest.raises(RuntimeError):
        scout.refresh(TODAY)
    assert len(scout.store.sales()) == len(SALES)


# -- Agent ---------------------------------------------------------------------------------


def call(scout: Scout, tool: str, **arguments: object) -> str:
    return str(asyncio.run(build(scout).call_tool(tool, arguments)))


def test_agent_has_no_tool_to_approve_or_send():
    tools = asyncio.run(build(scout_with(SALES)).list_tools())
    assert {tool.name for tool in tools} == {
        "record_listing",
        "shortlist",
        "report",
        "advise",
        "draft_message",
        "record_reply",
        "conversation",
    }


def test_agent_is_told_why_a_draft_was_refused():
    scout = scout_with(SALES)
    plot = listing(scout)
    with pytest.raises(ToolError, match="other amounts"):
        call(scout, "draft_message", listing_id=plot, body="Dam 350 tys. zł")


def test_agent_never_sees_the_budget():
    scout = scout_with(SALES, budget=387_654)
    plot = confirmed(scout)
    scout.draft(plot, "Dzień dobry, czy działka jest dostępna?")
    for tool in ("report", "advise", "conversation"):
        assert "387" not in call(scout, tool, listing_id=plot)
    assert "387" not in call(scout, "shortlist")


def test_agent_records_a_counter_offer_and_gets_the_next_move():
    scout = scout_with(SALES)
    plot = confirmed(scout)
    offer = scout.advise(plot).offer
    draft = scout.draft(plot, f"Proponuję {offer} zł.", offer)
    scout.approve(draft)
    scout.store.set_status(draft, "approved", "sent")
    answer = call(scout, "record_reply", listing_id=plot, body="320", counter_offer_pln=320_000)
    assert "plot-scout confirm" in answer
    scout.confirm(plot, scout.terms(plot))
    answer = call(scout, "advise", listing_id=plot)
    advice = scout.advise(plot)
    assert advice.offer is not None and offer is not None and offer < advice.offer < 320_000
    assert json.dumps(advice.offer) in answer
