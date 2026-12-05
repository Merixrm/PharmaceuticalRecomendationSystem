"""Check the website's event log and the feedback features built from it."""

from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from feedback import FeedbackStore
from ranker import _feedback_tables

NOW = pd.Timestamp("2026-10-31 12:00")


class FeedbackStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = FeedbackStore(Path(self.tmp.name) / "feedback.sqlite")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    # The latest vote counts, "clear" withdraws it, and old dislikes expire.
    def test_votes_and_dislikes(self):
        self.store.record(1, [{"event": "dislike", "product_id": 5}], now=NOW - pd.Timedelta(days=200))
        self.store.record(1, [{"event": "dislike", "product_id": 6}, {"event": "like", "product_id": 7}],
                          now=NOW - pd.Timedelta(days=1))
        self.store.record(1, [{"event": "like", "product_id": 6}], now=NOW)
        self.store.record(2, [{"event": "dislike", "product_id": 7}], now=NOW)
        self.assertEqual(self.store.votes(1), {5: "dislike", 6: "like", 7: "like"})
        self.assertEqual(self.store.disliked(1, days=90, now=NOW), set())
        self.assertEqual(self.store.disliked(2, days=90, now=NOW), {7})
        self.store.record(2, [{"event": "clear", "product_id": 7}], now=NOW)
        self.assertEqual(self.store.votes(2), {})

    # Unknown events are rejected and nothing of the batch is stored.
    def test_unknown_event(self):
        with self.assertRaises(ValueError):
            self.store.record(1, [{"event": "like", "product_id": 1}, {"event": "buy", "product_id": 2}])
        self.assertTrue(self.store.events().empty)

    # Feedback features use only the events up to the snapshot date.
    def test_feedback_tables(self):
        self.store.record(1, [{"event": "impression", "product_id": 5}] * 20
                          + [{"event": "add_to_cart", "product_id": 5}, {"event": "like", "product_id": 5}],
                          now=NOW - pd.Timedelta(days=10))
        self.store.record(2, [{"event": "dislike", "product_id": 5}], now=NOW)
        own, product = _feedback_tables(self.store.events(), NOW - pd.Timedelta(days=5))
        self.assertEqual(own.loc[(1, 5), "own_vote"], 1.0)
        self.assertEqual(own.loc[(1, 5), "own_impressions"], 20)
        self.assertEqual(product.loc[5, "like_share"], 1.0)
        self.assertAlmostEqual(product.loc[5, "engagement"], 1 / 20)
        _, later = _feedback_tables(self.store.events(), NOW)
        self.assertEqual(later.loc[5, "like_share"], 0.5)
        self.assertIsNone(_feedback_tables(self.store.events().iloc[0:0], NOW))


if __name__ == "__main__":
    unittest.main()
