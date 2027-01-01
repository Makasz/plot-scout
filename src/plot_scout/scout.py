"""The operations shared by the command line and the agent."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from plot_scout.negotiation import Advice, amounts, next_move
from plot_scout.parcels import Parcel, find_parcel
from plot_scout.register import COUNTIES, Fetch, download, http_get
from plot_scout.sales import Sale, clean
from plot_scout.store import Listing, Message, Store, Terms
from plot_scout.valuation import Estimate, Plot, estimate

ZONES = ("housing", "permit", "no_plan", "other", "unknown")
STALE_DAYS = 180


class MessageRefused(ValueError):
    """The draft breaks a rule. Its text says which one."""


class Scout:
    def __init__(
        self,
        store: Store,
        *,
        fetch: Fetch = http_get,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.store = store
        self.fetch = fetch
        self.today = today
        self._sales: list[Sale] | None = None

    @property
    def sales(self) -> list[Sale]:
        if self._sales is None:
            self._sales = self.store.sales()
        return self._sales

    def refresh(self, since: date) -> None:
        """Replace each county's sales, but only once its download is complete."""
        for county in COUNTIES:
            result = download(county, since, self.fetch)
            sales, rejected = clean(result.rows, self.today())
            self.store.replace_sales(county, sales, rejected, result.hidden, self.today())
        self._sales = None

    def record_listing(
        self,
        *,
        url: str,
        title: str,
        price: int,
        area_m2: float,
        zone: str = "unknown",
        parcel_id: str | None = None,
        seller_email: str | None = None,
    ) -> int:
        """Save a listing and its price today. Seeing it again builds its price history."""
        if zone not in ZONES:
            raise ValueError(f"zone must be one of {', '.join(ZONES)}")
        if price <= 0 or area_m2 <= 0:
            raise ValueError("price and area must be positive")
        parcel: Parcel | None = find_parcel(parcel_id, self.fetch) if parcel_id else None
        listing_id = self.store.save_listing(
            url=url,
            title=title,
            claimed_area_m2=area_m2,
            zone=zone,
            parcel_id=parcel and parcel.parcel_id,
            cadastral_area_m2=parcel and parcel.area_m2,
            x=parcel and parcel.x,
            y=parcel and parcel.y,
            seller_email=seller_email,
        )
        self.store.record_price(listing_id, price, self.today())
        return listing_id

    def value(self, listing: Listing) -> Estimate | None:
        if listing.x is None or listing.y is None or listing.zone == "unknown":
            return None
        plot = Plot(listing.x, listing.y, listing.area_m2, listing.zone)
        return estimate(plot, self.sales, self.today())

    def report(self, listing_id: int) -> dict[str, object]:
        listing = self.store.listing(listing_id)
        prices = self.store.prices(listing_id)
        asking = prices[-1][1]
        value = self.value(listing)
        return {
            "id": listing.id,
            "title": listing.title,
            "url": listing.url,
            "asking_price": asking,
            "area_m2": round(listing.area_m2),
            "price_history": [{"seen_on": day, "price": price} for day, price in prices],
            "value": value
            and {
                "low": round(value.low, -3),
                "middle": round(value.middle, -3),
                "high": round(value.high, -3),
                "asking_vs_middle": f"{asking / value.middle - 1:+.0%}",
            },
            "earlier_sales_of_this_parcel": [
                {"sold_on": str(s.sold_on), "price": s.price, "parcels": len(s.parcel_ids)}
                for s in self.sales
                if listing.parcel_id in s.parcel_ids
            ],
            "comparables": [
                {
                    "sold_on": str(c.sale.sold_on),
                    "price": c.sale.price,
                    "area_m2": round(c.sale.area_m2),
                    "price_m2": round(c.sale.price_m2),
                    "distance_m": round(c.distance_m),
                }
                for c in (value.comparables[:5] if value else ())
            ],
            "to_check": self._questions(listing),
        }

    def _questions(self, listing: Listing) -> list[str]:
        """What is still unknown. Nobody should make a binding offer before these are settled."""
        questions = []
        if listing.parcel_id is None:
            questions.append("Ask for the parcel number. Without it nothing else can be verified.")
        elif abs(listing.claimed_area_m2 / listing.area_m2 - 1) > 0.03:
            questions.append(
                f"The listing claims {listing.claimed_area_m2:.0f} m², but the cadastral map "
                f"shows {listing.area_m2:.0f} m². Ask why."
            )
        if listing.zone == "unknown":
            questions.append("Check the local plan (MPZP) to learn what may be built.")
        if listing.zone == "no_plan":
            questions.append(
                "There is no local plan. Check the municipal general plan, and whether a "
                "planning permit (WZ) exists or can be issued."
            )
        county = (listing.parcel_id or "")[:4]
        for coverage in self.store.coverage():
            if coverage.county != county or coverage.newest_sale is None:
                continue
            if (self.today() - date.fromisoformat(coverage.newest_sale)).days > STALE_DAYS:
                questions.append(
                    f"The newest sale available for {COUNTIES.get(county, county)} is from "
                    f"{coverage.newest_sale}. Ask the county office for recent ones."
                )
        questions.append(
            "Before paying anything: land and mortgage register, legal access to a public road, "
            "utilities, and a notary's view on any farmland restrictions."
        )
        return questions

    def shortlist(self) -> list[dict[str, object]]:
        """Listings from the cheapest to the dearest relative to value. Unvalued ones are last."""
        ranked = []
        for listing in self.store.listings():
            asking = self.store.prices(listing.id)[-1][1]
            value = self.value(listing)
            ratio = asking / value.middle if value else float("inf")
            ranked.append((ratio, listing, asking, value))
        ranked.sort(key=lambda item: item[0])
        return [
            {
                "id": listing.id,
                "title": listing.title,
                "asking_price": asking,
                "asking_vs_value": f"{ratio - 1:+.0%}" if value else "not enough evidence",
            }
            for ratio, listing, asking, value in ranked
        ]

    def terms(self, listing_id: int) -> Terms:
        """The seller's latest price and the plot as it is recorded now, confirmed or not."""
        listing = self.store.listing(listing_id)
        price = self.store.prices(listing_id)[-1][1]
        for message in self.store.messages(listing_id=listing_id, status="received"):
            price = message.price or price
        return Terms(price, listing.area_m2, listing.zone, listing.parcel_id)

    def confirm(self, listing_id: int, terms: Terms) -> None:
        """Called only from the buyer's terminal, with the terms the buyer was shown."""
        if terms != self.terms(listing_id):
            raise ValueError("the listing changed while you were looking at it")
        self.store.confirm(listing_id, terms)

    def advise(self, listing_id: int) -> Advice:
        """The next move. It depends on the budget, so it must not depend on unconfirmed input.

        An agent that could vary the price, area or zone and watch the advice change would find
        the budget by bisection.
        """
        if self.terms(listing_id) not in self.store.confirmed(listing_id)[-1:]:
            return Advice(
                "confirm",
                None,
                "The buyer must first check the seller's price and the plot: "
                f"plot-scout confirm {listing_id}",
            )
        seller_price = self.terms(listing_id).price
        our_offers = [
            message.price
            for message in self.store.messages(listing_id=listing_id, status="sent")
            if message.price is not None
        ]
        value = self.value(self.store.listing(listing_id))
        return next_move(seller_price, value, self.store.budget, our_offers)

    def draft(self, listing_id: int, body: str, offer: int | None = None) -> int:
        """Save a message for the buyer to approve. Nothing is sent."""
        self._check(listing_id, body, offer)
        return self.store.add_message(listing_id, "draft", body, offer, self.today())

    def _check(self, listing_id: int, body: str, offer: int | None) -> None:
        advice = self.advise(listing_id)
        if offer is not None and offer != advice.offer:
            raise MessageRefused(f"the only offer allowed now is {advice.offer}")
        mentioned = amounts(body)
        if offer is not None and offer not in mentioned:
            raise MessageRefused("the message must state the offer")
        sellers_own = {terms.price for terms in self.store.confirmed(listing_id)}
        unexpected = mentioned - sellers_own - ({offer} if offer is not None else set())
        if unexpected:
            raise MessageRefused(
                f"the message mentions other amounts: {sorted(unexpected)}. Only the offer and "
                "seller's prices that the buyer has confirmed are allowed"
            )

    def record_reply(self, listing_id: int, body: str, price: int | None = None) -> int:
        self.store.listing(listing_id)
        return self.store.add_message(listing_id, "received", body, price, self.today())

    def approve(self, message_id: int) -> Message:
        """Called only from the buyer's terminal. Rules are checked again: prices may have moved."""
        message = self.pending(message_id)
        self._check(message.listing_id, message.body, message.price)
        self.store.set_status(message_id, message.status, "approved")
        return message

    def pending(self, message_id: int) -> Message:
        """A draft, or an approved message that could not be sent and may be tried again."""
        for message in self.store.messages():
            if message.id == message_id and message.status in ("draft", "approved"):
                return message
        raise LookupError(f"no message {message_id} is waiting")
