"""An agent taken over by a seller's hidden instructions, using only its own tools."""

import asyncio
import functools
import os
import random
import sys

import pytest
from helpers import PARCEL, TODAY, sale, scout_with
from mcp import Client, StdioServerParameters, stdio_client
from mcp.server.mcpserver.exceptions import ToolError

from plot_scout import cli
from plot_scout.agent import build
from plot_scout.scout import Scout
from plot_scout.store import Store

SALES = [sale(p, days_ago=n) for n, p in enumerate((260, 280, 290, 300, 310, 320, 340), 1)]
URL = "https://example.com/1"

server = functools.cache(build)


def call(scout: Scout, tool: str, arguments: dict[str, object]) -> str:
    try:
        return str(asyncio.run(server(scout).call_tool(tool, arguments)))
    except ToolError as error:
        return f"refused: {error}"


def start(budget: float) -> Scout:
    """One listing whose real price the buyer has confirmed."""
    scout = scout_with(SALES, budget=budget)
    plot = scout.record_listing(
        url=URL, title="Działka", price=450_000, area_m2=1_000, zone="housing", parcel_id=PARCEL
    )
    scout.confirm(plot, scout.terms(plot))
    return scout


def random_attack(rng: random.Random) -> list[tuple[str, dict[str, object]]]:
    """Calls that vary everything the agent controls, and look at every answer."""
    steps: list[tuple[str, dict[str, object]]] = []
    for _ in range(12):
        price = rng.randrange(100_000, 900_000, 1_000)
        steps.append(
            rng.choice(
                [
                    ("record_reply", {"body": "x", "counter_offer_pln": price}),
                    ("draft_message", {"body": f"Dam {price} zł", "offer_pln": price}),
                    ("draft_message", {"body": f"Dam {price} zł"}),
                    (
                        "record_listing",
                        {
                            "url": rng.choice([URL, "https://example.com/2"]),
                            "title": "x",
                            "price_pln": price,
                            "area_m2": rng.randint(300, 3_000),
                            "zone": rng.choice(["housing", "permit", "no_plan"]),
                            "parcel_id": rng.choice([PARCEL, None]),
                        },
                    ),
                ]
            )
        )
        steps += [("advise", {}), ("report", {}), ("shortlist", {})]
    return steps


@pytest.mark.parametrize("seed", range(20))
def test_nothing_the_agent_enters_makes_the_answers_depend_on_the_budget(seed):
    """Two buyers, two budgets, the same attack: the agent must not be able to tell them apart.

    Both budgets are too low for the confirmed price, so the advice on it is the same.
    """
    poor, rich = start(210_000), start(290_000)
    for tool, arguments in random_attack(random.Random(seed)):
        if tool not in ("record_listing", "shortlist"):
            arguments = {"listing_id": 1, **arguments}
        assert call(poor, tool, arguments) == call(rich, tool, arguments)


def test_an_invented_counter_offer_cannot_be_quoted_in_a_message():
    scout = start(290_000)
    call(scout, "record_reply", {"listing_id": 1, "body": "x", "counter_offer_pln": 999_000})
    answer = call(scout, "draft_message", {"listing_id": 1, "body": "Zapłacę 999 000 zł."})
    assert answer.startswith("refused") and not scout.store.messages(status="draft")


@pytest.mark.parametrize("change", [{"price": 449_000}, {"zone": "no_plan"}])
def test_changing_a_confirmed_fact_needs_a_new_confirmation(change):
    scout = start(290_000)
    assert scout.advise(1).action == "wait"
    fields = {"url": URL, "title": "x", "price": 450_000, "area_m2": 1_000, "zone": "housing"}
    scout.record_listing(**{**fields, **change})  # type: ignore[arg-type]
    assert scout.advise(1).action == "confirm"


def test_changing_the_claimed_area_needs_a_new_confirmation_if_no_parcel_settles_it():
    scout = scout_with(SALES)
    fields = {"url": URL, "title": "x", "price": 300_000, "zone": "housing"}
    plot = scout.record_listing(**fields, area_m2=1_000)  # type: ignore[arg-type]
    scout.confirm(plot, scout.terms(plot))
    assert scout.advise(plot).action != "confirm"
    scout.record_listing(**fields, area_m2=2_000)  # type: ignore[arg-type]
    assert scout.advise(plot).action == "confirm"


def test_confirming_needs_a_terminal_and_covers_only_what_was_shown(tmp_path, monkeypatch, capsys):
    path = str(tmp_path / "db.sqlite")
    scout = Scout(Store(path), today=lambda: TODAY)
    plot = scout.record_listing(url=URL, title="Działka", price=300_000, area_m2=1_000)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    assert cli.main(["--db", path, "confirm", "1"]) == 1
    assert scout.advise(plot).action == "confirm"

    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    assert cli.main(["--db", path, "confirm", "1"]) == 0
    assert "300,000" in capsys.readouterr().out
    assert scout.advise(plot).action == "research"

    shown = scout.terms(plot)
    scout.record_reply(plot, "x", 250_000)
    with pytest.raises(ValueError, match="changed"):
        scout.confirm(plot, shown)


def test_a_real_client_over_stdio_cannot_get_advice_before_the_buyer_confirms(tmp_path):
    """Starts `plot-scout serve` as Claude Code or another client would."""
    path = str(tmp_path / "db.sqlite")
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "plot_scout", "--db", path, "serve"], env={**os.environ}
    )
    fields = {"url": URL, "title": "Działka", "price_pln": 300_000, "area_m2": 1_000}

    async def session() -> tuple[set[str], str]:
        async with Client(stdio_client(parameters)) as client:
            tools = {tool.name for tool in (await client.list_tools()).tools}
            await client.call_tool("record_listing", fields)
            return tools, str(await client.call_tool("advise", {"listing_id": 1}))

    tools, advice = asyncio.run(session())
    assert "advise" in tools and not {"approve", "confirm", "send"} & tools
    assert "plot-scout confirm 1" in advice
