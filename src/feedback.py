"""Record what users do with the recommendations on the website.

Events are kept in a local SQLite file (FEEDBACK_DB, under Data/); with
DB_STORE_SCHEMA set, src/db_store.py also sends them to that schema's
UserFeedback table. Each event is one row: when, which
pharmacy and product, what happened, and where the suggestion was shown:

- "impression": the suggestion was shown;
- "click": its "why this product?" details were opened;
- "add_to_cart": it was added to the order;
- "like" / "dislike": the user voted on it; "clear" withdraws the vote.

A pharmacy's latest vote on a product counts. A disliked product is not
suggested to that pharmacy again for FEEDBACK_DISLIKE_DAYS. The events also
give the model its feedback features (src/ranker.py), once enough have
been collected (FEEDBACK_IN_MODEL).
"""

import sqlite3
from pathlib import Path
from threading import Lock

import pandas as pd

from config import FEEDBACK_DB, FEEDBACK_DISLIKE_DAYS

EVENTS = ("impression", "click", "add_to_cart", "like", "dislike", "clear")
VOTES = ("like", "dislike", "clear")
COLUMNS = ["created_at", "pharmacy_id", "product_id", "event", "page",
           "recommendation_type", "rank", "score", "reasons"]


# The event log in its SQLite file, safe to use from the API's threads.
class FeedbackStore:
    # Open (and create when missing) the event log at path.
    def __init__(self, path=FEEDBACK_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._db = sqlite3.connect(str(self.path), check_same_thread=False)
        with self._lock, self._db:
            self._db.execute("""CREATE TABLE IF NOT EXISTS events (
                created_at TEXT NOT NULL, pharmacy_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL, event TEXT NOT NULL, page TEXT,
                recommendation_type TEXT, rank INTEGER, score REAL, reasons TEXT)""")
            self._db.execute("CREATE INDEX IF NOT EXISTS events_pharmacy "
                             "ON events (pharmacy_id, product_id, event)")

    # Store events, each a dict with "event" and "product_id" and optionally
    # "page", "recommendation_type", "rank", "score" and "reasons" (codes);
    # unknown event types are rejected. Returns the number stored.
    def record(self, pharmacy_id, events, now=None):
        created = pd.Timestamp.now() if now is None else pd.Timestamp(now)
        rows = []
        for event in events:
            if event["event"] not in EVENTS:
                raise ValueError(f"Unknown event {event['event']!r}.")
            rows.append((created.isoformat(), int(pharmacy_id), int(event["product_id"]), event["event"],
                         event.get("page"), event.get("recommendation_type"), event.get("rank"),
                         event.get("score"), ",".join(event.get("reasons") or [])))
        with self._lock, self._db:
            self._db.executemany(f"INSERT INTO events VALUES ({','.join('?' * len(COLUMNS))})", rows)
        return len(rows)

    # Return the pharmacy's current votes: {product: "like" or "dislike"}.
    def votes(self, pharmacy_id):
        with self._lock:
            rows = self._db.execute(
                "SELECT product_id, event FROM events WHERE pharmacy_id = ? AND event IN "
                "('like', 'dislike', 'clear') ORDER BY created_at, rowid", (int(pharmacy_id),)).fetchall()
        votes = {}
        for product, event in rows:
            if event == "clear":
                votes.pop(product, None)
            else:
                votes[product] = event
        return votes

    # Return the products the pharmacy disliked in the last `days` days and
    # has not liked or cleared since.
    def disliked(self, pharmacy_id, days=FEEDBACK_DISLIKE_DAYS, now=None):
        since = (pd.Timestamp.now() if now is None else pd.Timestamp(now)) - pd.Timedelta(days=days)
        with self._lock:
            rows = self._db.execute(
                "SELECT product_id, event, created_at FROM events WHERE pharmacy_id = ? AND event IN "
                "('like', 'dislike', 'clear') ORDER BY created_at, rowid", (int(pharmacy_id),)).fetchall()
        latest = {}
        for product, event, created in rows:
            latest[product] = (event, created)
        return {product for product, (event, created) in latest.items()
                if event == "dislike" and pd.Timestamp(created) >= since}

    # Return all events up to `until` (default: all) as a DataFrame of COLUMNS.
    def events(self, until=None):
        query, args = "SELECT * FROM events", ()
        if until is not None:
            query, args = query + " WHERE created_at <= ?", (pd.Timestamp(until).isoformat(),)
        with self._lock:
            frame = pd.read_sql_query(query, self._db, params=args)
        frame["created_at"] = pd.to_datetime(frame["created_at"])
        return frame

    # Return the number of events of each type, for the API's summary.
    def counts(self):
        with self._lock:
            return dict(self._db.execute("SELECT event, COUNT(*) FROM events GROUP BY event").fetchall())

    def close(self):
        with self._lock:
            self._db.close()
