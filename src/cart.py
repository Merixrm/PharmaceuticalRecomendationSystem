"""Keep each pharmacy's shopping cart on the website across page reloads and restarts.

The cart lives in the same local SQLite file as the feedback log
(FEEDBACK_DB, Data/feedback.sqlite): the users' own data, which is never
rebuilt from the sales database. One row per pharmacy: its items as JSON
(product ID, quantity and the product snapshot the website shows) and when
it was last saved. The website saves the whole cart after every change.
"""

from datetime import datetime
import json
from pathlib import Path
import sqlite3
from threading import Lock

from config import FEEDBACK_DB

MAX_CART_BYTES = 1_000_000   # a cart of hundreds of products stays far below this


# The carts in their SQLite file, safe to use from the API's threads.
class CartStore:
    def __init__(self, path=FEEDBACK_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._db = sqlite3.connect(str(self.path), check_same_thread=False)
        with self._lock, self._db:
            self._db.execute("""CREATE TABLE IF NOT EXISTS carts (
                pharmacy_id INTEGER PRIMARY KEY, items TEXT NOT NULL, updated_at TEXT NOT NULL)""")

    # Return a pharmacy's cart: {"items": [...], "updatedAt": ...}; empty when none.
    def get(self, pharmacy_id):
        with self._lock:
            row = self._db.execute("SELECT items, updated_at FROM carts WHERE pharmacy_id = ?",
                                   (int(pharmacy_id),)).fetchone()
        if row is None:
            return {"items": [], "updatedAt": None}
        return {"items": json.loads(row[0]), "updatedAt": row[1]}

    # Replace a pharmacy's cart with items (a list of JSON-ready dicts); an
    # empty list removes it. Return the saved cart.
    def save(self, pharmacy_id, items, now=None):
        text = json.dumps(items, ensure_ascii=False)
        if len(text.encode()) > MAX_CART_BYTES:
            raise ValueError("The cart is too large.")
        updated = (now or datetime.now()).isoformat(timespec="seconds")
        with self._lock, self._db:
            if items:
                self._db.execute("INSERT OR REPLACE INTO carts VALUES (?, ?, ?)",
                                 (int(pharmacy_id), text, updated))
            else:
                self._db.execute("DELETE FROM carts WHERE pharmacy_id = ?", (int(pharmacy_id),))
        return {"items": items, "updatedAt": updated if items else None}
