"""Check the product-level engine: profiles, basket signals, ranking and reasons."""

from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from basket import BasketIndex
from engine import ProductEngine
from profiles import PharmacyProfiles
from ranker import Snapshot, purchase_days

START = pd.Timestamp("2025-01-01")


# Sixty pharmacies over 200 days. Pharmacies 0-29 buy products 1 and 2
# together every week ("chronic" buyers); 30-59 buy products 5 and 6 every
# ten days ("supplement" buyers). Every invoice of 1 and 2 on even weeks also
# holds product 3, and 3 comes with 4 whenever both 1 and 2 are there on
# even days, so "1 and 2, then 3" holds as a multi-item rule.
def sales():
    rows, invoice = [], 0
    for pharmacy in range(60):
        chronic = pharmacy < 30
        step = 7 if chronic else 10
        for day in range(pharmacy % 5, 200, step):
            invoice += 1
            products = [1, 2] if chronic else [5, 6]
            if chronic and (day // 7) % 2 == 0:
                products.append(3)
            for product in products:
                rows.append((invoice, pharmacy, product, 1, START + pd.Timedelta(days=day)))
    return pd.DataFrame(rows, columns=["SalesOrders_ID", "MainAccount_ID", "ProductMain_ID",
                                       "Qty", "CreateDate"])


class ProfileTests(unittest.TestCase):
    # Pharmacies with the same purchases are each other's most similar, and
    # each group's products fit it better than the other group's.
    def test_similar_pharmacies_and_personas(self):
        days = purchase_days(sales())
        profiles = PharmacyProfiles(days, START + pd.Timedelta(days=199), personas=2, similar=5)
        row = profiles.pharmacies.get_loc(0)
        neighbors = profiles.pharmacies[profiles.neighbors[row]]
        self.assertTrue(all(n < 30 for n in neighbors))
        fit, share = profiles.pair_scores(np.array([0, 0, 40, 40]), np.array([1, 5, 5, 1]))
        self.assertGreater(fit[0], fit[1])
        self.assertGreater(fit[2], fit[3])
        self.assertAlmostEqual(float(share[0]), 1.0, places=5)
        self.assertEqual(float(share[1]), 0.0)


class BasketTests(unittest.TestCase):
    # Pairs and the multi-item rule are found, the basket itself is never a
    # candidate, and the best partner is named for explanations.
    def test_pairs_rules_and_partners(self):
        index = BasketIndex(sales(), rule_support=0.01, rule_confidence=0.2)
        candidates = index.partners([1, 2])
        self.assertIn(3, candidates)
        self.assertNotIn(1, candidates)
        features = index.features([1, 2], [3, 5])
        self.assertGreater(features.loc[3, "pair_confidence"], 0)
        self.assertEqual(features.loc[5, "pair_confidence"], 0)
        self.assertGreater(features.loc[3, "rule_confidence"], 0)
        partner, share, lift = index.best_partner([1], 3)
        self.assertEqual(partner, 1)
        self.assertGreater(share, 0.3)
        self.assertGreater(lift, 1)
        self.assertEqual(sorted(index.best_rule([1, 2], 3)[0]), [1, 2])

    # Features are read for any pair, including pairs that are not candidates.
    def test_snapshot_features_for_any_pair(self):
        days = purchase_days(sales())
        snapshot = Snapshot(days, START + pd.Timedelta(days=150), {})
        pairs = pd.MultiIndex.from_tuples([(0, 1), (0, 5), (999, 1)],
                                          names=["MainAccount_ID", "ProductMain_ID"])
        features = snapshot.features_for(pairs)
        self.assertGreater(features.loc[(0, 1), "days"], 10)
        self.assertEqual(features.loc[(0, 5), "days"], 0)
        self.assertEqual(features.loc[(999, 1), "days"], 0)
        self.assertGreater(features.loc[(999, 1), "pharmacies_90"], 0)


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = ProductEngine(sales(), {}, snapshots=2, horizon=30)

    # A pharmacy is offered its own products first, each with at least one reason.
    def test_homepage_is_personal_and_explained(self):
        chronic = [r["product_id"] for r in self.engine.homepage(0, 2)]
        supplement = [r["product_id"] for r in self.engine.homepage(40, 2)]
        self.assertEqual(set(chronic), {1, 2})
        self.assertEqual(set(supplement), {5, 6})
        for row in self.engine.homepage(0, 4):
            self.assertTrue(row["reasons"])
            self.assertAlmostEqual(sum(r["share"] for r in row["reasons"]), 1.0, places=5)

    # Without the cycle, the products the pharmacy buys on a cycle are left
    # out and no suggestion is explained by a buying cycle.
    def test_homepage_without_cycle(self):
        rows = self.engine.homepage(0, 4, without_cycle=True)
        self.assertTrue(rows)
        self.assertFalse({1, 2, 3} & {r["product_id"] for r in rows})
        for row in rows:
            self.assertNotIn("cycle", [r["code"] for r in row["reasons"]])

    # The weekly products are coming up within a week of their last purchase,
    # soonest first, and reminders can be excluded from the list.
    def test_upcoming(self):
        reference = self.engine.reference_date
        rows = self.engine.upcoming(0, as_of=reference)
        self.assertEqual({r["product_id"] for r in rows} - {1, 2, 3}, set())
        self.assertTrue(rows)
        self.assertEqual([r["days_until_due"] for r in rows], sorted(r["days_until_due"] for r in rows))
        self.assertTrue(all(r["recommendation_type"] == "upcoming" for r in rows))
        self.assertEqual(self.engine.upcoming(0, exclude=[1, 2, 3], as_of=reference), [])

    # Excluded and unavailable products are never returned.
    def test_exclude_and_available(self):
        rows = self.engine.homepage(0, 5, available=lambda p: p != 2, exclude=[1])
        self.assertFalse({1, 2} & {r["product_id"] for r in rows})

    # The basket's products are left out and the rule's product is suggested.
    def test_cross_sell(self):
        rows = self.engine.cross_sell(0, [1, 2], 3)
        ids = [r["product_id"] for r in rows]
        self.assertNotIn(1, ids)
        self.assertNotIn(2, ids)
        self.assertEqual(ids[0], 3)

    # Reminders need a regular, due product; at the reference date the weekly
    # product of a pharmacy that bought it a week ago is due.
    def test_reminders(self):
        reference = self.engine.reference_date
        for row in self.engine.reminders(0, as_of=reference + pd.Timedelta(days=7)):
            self.assertEqual(row["recommendation_type"], "reorder")
            self.assertGreaterEqual(row["purchases"], 4)
            self.assertLessEqual(row["due_date"], reference + pd.Timedelta(days=30))
        self.assertEqual(self.engine.reminders(0, exclude=[1, 2, 3], as_of=reference), [])


if __name__ == "__main__":
    unittest.main()
