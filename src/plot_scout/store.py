"""Everything the tool remembers, in one local SQLite file."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date

from plot_scout.sales import Sale

SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (county TEXT NOT NULL, sale TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS coverage (
    county TEXT PRIMARY KEY, refreshed_on TEXT NOT NULL, newest_sale TEXT,
    hidden_rows INTEGER NOT NULL, rejected TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS listings (
    id INTEGER PRIMARY KEY, url TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
    claimed_area_m2 REAL NOT NULL, zone TEXT NOT NULL, parcel_id TEXT,
    cadastral_area_m2 REAL, x REAL, y REAL, seller_email TEXT
);
CREATE TABLE IF NOT EXISTS prices (
    listing_id INTEGER NOT NULL REFERENCES listings, seen_on TEXT NOT NULL, price INTEGER NOT NULL,
    PRIMARY KEY (listing_id, seen_on)
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, listing_id INTEGER NOT NULL REFERENCES listings,
    status TEXT NOT NULL CHECK (status IN ('draft', 'approved', 'sent', 'received')),
    body TEXT NOT NULL, price INTEGER, created_on TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS confirmations (
    id INTEGER PRIMARY KEY, listing_id INTEGER NOT NULL REFERENCES listings,
    price INTEGER NOT NULL, area_m2 REAL NOT NULL, zone TEXT NOT NULL, parcel_id TEXT
);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


@dataclass(frozen=True, slots=True)
class Listing:
    id: int
    url: str
    title: str
    claimed_area_m2: float
    zone: str
    parcel_id: str | None
    cadastral_area_m2: float | None
    x: float | None
    y: float | None
    seller_email: str | None

    @property
    def area_m2(self) -> float:
        return self.cadastral_area_m2 or self.claimed_area_m2


@dataclass(frozen=True, slots=True)
class Message:
    id: int
    listing_id: int
    status: str
    body: str
    price: int | None
    created_on: str


@dataclass(frozen=True, slots=True)
class Terms:
    """What an offer is based on. The agent enters these, so the buyer has to confirm them."""

    price: int
    area_m2: float
    zone: str
    parcel_id: str | None


@dataclass(frozen=True, slots=True)
class Coverage:
    county: str
    refreshed_on: str
    newest_sale: str | None
    hidden_rows: int
    rejected: dict[str, int]


class Store:
    def __init__(self, path: str = ":memory:") -> None:
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    # -- Register -----------------------------------------------------------------------

    def replace_sales(
        self, county: str, sales: list[Sale], rejected: Counter[str], hidden: int, today: date
    ) -> None:
        """Swap in a complete download. Corrections and deletions in the register carry over."""
        newest = max((s.sold_on for s in sales), default=None)
        with self.db:
            self.db.execute("DELETE FROM sales WHERE county = ?", (county,))
            self.db.executemany(
                "INSERT INTO sales VALUES (?, ?)",
                ((county, json.dumps(asdict(sale), default=str)) for sale in sales),
            )
            self.db.execute(
                "INSERT OR REPLACE INTO coverage VALUES (?, ?, ?, ?, ?)",
                (county, str(today), newest and str(newest), hidden, json.dumps(rejected)),
            )

    def sales(self) -> list[Sale]:
        result = []
        for (text,) in self.db.execute("SELECT sale FROM sales"):
            fields = json.loads(text)
            fields["sold_on"] = date.fromisoformat(fields["sold_on"])
            fields["parcel_ids"] = tuple(fields["parcel_ids"])
            result.append(Sale(**fields))
        return result

    def coverage(self) -> list[Coverage]:
        rows = self.db.execute("SELECT * FROM coverage ORDER BY county").fetchall()
        return [Coverage(a, b, c, d, json.loads(e)) for a, b, c, d, e in rows]

    # -- Listings -----------------------------------------------------------------------

    def save_listing(self, **fields: object) -> int:
        """Insert a listing, or add to the one with the same address. Known facts are kept."""
        names = list(fields)
        updates = ", ".join(
            f"{name} = COALESCE(NULLIF(excluded.{name}, 'unknown'), {name})" for name in names
        )
        with self.db:
            (listing_id,) = self.db.execute(
                f"""INSERT INTO listings ({", ".join(names)})
                    VALUES ({", ".join("?" * len(names))})
                    ON CONFLICT (url) DO UPDATE SET {updates} RETURNING id""",
                list(fields.values()),
            ).fetchone()
        return int(listing_id)

    def listing(self, listing_id: int) -> Listing:
        row = self.db.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        if row is None:
            raise LookupError(f"no listing {listing_id}")
        return Listing(*row)

    def listings(self) -> list[Listing]:
        return [Listing(*row) for row in self.db.execute("SELECT * FROM listings ORDER BY id")]

    def record_price(self, listing_id: int, price: int, seen_on: date) -> None:
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO prices VALUES (?, ?, ?)", (listing_id, str(seen_on), price)
            )

    def prices(self, listing_id: int) -> list[tuple[str, int]]:
        return self.db.execute(
            "SELECT seen_on, price FROM prices WHERE listing_id = ? ORDER BY seen_on", (listing_id,)
        ).fetchall()

    # -- Messages -----------------------------------------------------------------------

    def add_message(
        self, listing_id: int, status: str, body: str, price: int | None, today: date
    ) -> int:
        with self.db:
            cursor = self.db.execute(
                """INSERT INTO messages (listing_id, status, body, price, created_on)
                   VALUES (?, ?, ?, ?, ?)""",
                (listing_id, status, body, price, str(today)),
            )
        return int(cursor.lastrowid or 0)

    def set_status(self, message_id: int, before: str, after: str) -> None:
        with self.db:
            changed = self.db.execute(
                "UPDATE messages SET status = ? WHERE id = ? AND status = ?",
                (after, message_id, before),
            )
        if not changed.rowcount:
            raise LookupError(f"no message {message_id} with status {before!r}")

    def messages(
        self, *, listing_id: int | None = None, status: str | None = None
    ) -> list[Message]:
        rows = self.db.execute(
            """SELECT * FROM messages WHERE listing_id = COALESCE(?, listing_id)
               AND status = COALESCE(?, status) ORDER BY id""",
            (listing_id, status),
        )
        return [Message(*row) for row in rows]

    # -- Confirmations ------------------------------------------------------------------

    def confirm(self, listing_id: int, terms: Terms) -> None:
        with self.db:
            self.db.execute(
                """INSERT INTO confirmations (listing_id, price, area_m2, zone, parcel_id)
                   VALUES (?, ?, ?, ?, ?)""",
                (listing_id, terms.price, terms.area_m2, terms.zone, terms.parcel_id),
            )

    def confirmed(self, listing_id: int) -> list[Terms]:
        """Everything the buyer has confirmed about a listing, oldest first."""
        rows = self.db.execute(
            """SELECT price, area_m2, zone, parcel_id FROM confirmations
               WHERE listing_id = ? ORDER BY id""",
            (listing_id,),
        )
        return [Terms(*row) for row in rows]

    # -- Settings -----------------------------------------------------------------------

    @property
    def budget(self) -> float | None:
        row = self.db.execute("SELECT value FROM settings WHERE name = 'budget'").fetchone()
        return float(row[0]) if row else None

    @budget.setter
    def budget(self, value: float) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('budget', ?)", (str(value),))
