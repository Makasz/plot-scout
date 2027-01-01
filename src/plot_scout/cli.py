"""The buyer's side: refresh data, set the budget, read reports and approve messages."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from plot_scout import mail
from plot_scout.publish import publish
from plot_scout.scout import Scout
from plot_scout.store import Store
from plot_scout.valuation import backtest


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="plot-scout", description=__doc__)
    parser.add_argument("--db", default=os.environ.get("PLOT_SCOUT_DB", "plot-scout.sqlite"))
    commands = parser.add_subparsers(dest="command", required=True)
    refresh = commands.add_parser("refresh", help="download sale prices from the register")
    refresh.add_argument("--since", type=date.fromisoformat)
    commands.add_parser("backtest", help="measure the valuation on the last year of sales")
    commands.add_parser("budget", help="set your maximum price").add_argument("amount", type=int)
    commands.add_parser("shortlist", help="rank saved listings")
    commands.add_parser("report", help="show one listing").add_argument("id", type=int)
    commands.add_parser("confirm", help="check a seller's price").add_argument("id", type=int)
    commands.add_parser("drafts", help="show messages waiting for approval")
    commands.add_parser("approve", help="approve a draft").add_argument("id", type=int)
    commands.add_parser("publish", help="write the public page and data").add_argument(
        "folder", type=Path
    )
    commands.add_parser("serve", help="start the MCP server for an AI agent")
    options = parser.parse_args(arguments)
    scout = Scout(Store(options.db))

    match options.command:
        case "refresh":
            scout.refresh(options.since or date.today() - timedelta(days=4 * 365))
            _coverage(scout)
        case "backtest":
            _backtest(scout)
        case "budget":
            scout.store.budget = options.amount
        case "shortlist":
            _show(scout.shortlist())
        case "report":
            _show(scout.report(options.id))
        case "drafts":
            for message in scout.store.messages():
                if message.status not in ("draft", "approved"):
                    continue
                print(f"[{message.id}] listing {message.listing_id}\n{message.body}\n")
        case "confirm":
            return _confirm(scout, options.id)
        case "approve":
            return _approve(scout, options.id)
        case "publish":
            print(f"{publish(scout, options.folder):,} sales written to {options.folder}")
        case "serve":
            from plot_scout.agent import build

            build(scout).run()
    return 0


def _show(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _coverage(scout: Scout) -> None:
    for c in scout.store.coverage():
        print(f"County {c.county}: newest comparable sale {c.newest_sale}")
        if c.hidden_rows:
            print(f"  {c.hidden_rows:,} registered rows cannot be downloaded (no geometry)")
        for reason, count in c.rejected.items():
            print(f"  {count:>7,} transactions dropped: {reason}")
    print(f"{len(scout.sales):,} comparable sales")


def _backtest(scout: Scout) -> None:
    end = date.today() + timedelta(days=1)
    for zone in ("housing", "no_plan"):
        result = backtest(scout.sales, end - timedelta(days=365), end, zone)
        print(f"{zone}: {result.tested} sales valued, {result.skipped} without enough evidence")
        print(f"  median error          {result.median_error:.1%}")
        print(f"  commune median error  {result.baseline_error:.1%}")
        print(f"  within 20%            {result.within_20_percent:.0%}")
        print(f"  price inside range    {result.inside_range:.0%}")


def _confirm(scout: Scout, listing_id: int) -> int:
    if not sys.stdin.isatty():
        print("Confirming needs a person at a terminal.", file=sys.stderr)
        return 1
    terms = scout.terms(listing_id)
    listing = scout.store.listing(listing_id)
    print(f"{listing.title}\n{listing.url}\n")
    print(f"Seller's price: {terms.price:,} zł")
    print(f"Area: {terms.area_m2:,.0f} m², zone: {terms.zone}, parcel: {terms.parcel_id}\n")
    if input("Type yes if this matches what the seller told you: ").strip() != "yes":
        return 1
    scout.confirm(listing_id, terms)
    return 0


def _approve(scout: Scout, message_id: int) -> int:
    if not sys.stdin.isatty():
        print("Approval needs a person at a terminal.", file=sys.stderr)
        return 1
    message = scout.pending(message_id)
    listing = scout.store.listing(message.listing_id)
    by_mail = bool(listing.seller_email and mail.configured())
    print(f"To: {listing.seller_email or listing.url}\n\n{message.body}\n")
    if input("Type yes to approve" + (" and send: " if by_mail else ": ")).strip() != "yes":
        return 1
    scout.approve(message_id)
    if by_mail and listing.seller_email:
        mail.send(listing.seller_email, listing.title, message.body)
    elif input("Copy it to the seller. Type sent once you have: ").strip() != "sent":
        return 0
    scout.store.set_status(message_id, "approved", "sent")
    return 0
