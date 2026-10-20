"""Check the purchase model and the engines that rank with it."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cross_selling import CrossSellingRecommender
from homepage import HomepageRecommender
from pipeline import build_context
from products import ProductGraphRanker
from purchase_model import PurchaseModel, PurchaseScores, build_features, purchase_days
import temporal
from temporal import build_reorder_stats


# Forty pharmacies buy product 1 (generic A) every week for 150 days; product 2
# (generic B) is bought once early on, product 3 (generic C) by everyone at the end.
def sales():
    start = pd.Timestamp("2025-01-01")
    rows, invoice = [], 0
    for pharmacy in range(10, 50):
        for day in range(0, 150, 7):
            invoice += 1
            rows.append((invoice, pharmacy, 1, 1, start + pd.Timedelta(days=day + pharmacy % 3)))
        invoice += 1
        rows.append((invoice, pharmacy, 2, 1, start + pd.Timedelta(days=5)))
        invoice += 1
        rows.append((invoice, pharmacy, 3, 1, start + pd.Timedelta(days=140)))
    data = pd.DataFrame(rows, columns=["SalesOrders_ID", "MainAccount_ID", "ProductMain_ID",
                                       "Qty", "CreateDate"])
    data["Generic_ID"] = data["ProductMain_ID"].map({1: "A", 2: "B", 3: "C"})
    return data


# Build a context with the purchase model and both engines.
def engines():
    data = sales()
    mapping, groups = {1: "A", 2: "B", 3: "C"}, {"A": [1], "B": [2], "C": [3]}
    reference = data["CreateDate"].max()
    ranker = ProductGraphRanker(data, groups, {}, reference)
    ctx = build_context(data, data, {}, pd.DataFrame(), [], {},
                        build_reorder_stats(data, "Generic_ID"), reference, mapping, groups, ranker)
    model = PurchaseModel(data, reference, mapping, snapshots=3, negative_sample=1.0)
    ctx.purchase_scores = PurchaseScores(model, data, reference, groups)
    return ctx, CrossSellingRecommender(ctx), HomepageRecommender(ctx)


class PurchaseModelTests(unittest.TestCase):
    # History features are read up to the date only, and popular products are
    # candidates even for pharmacies that never bought them.
    def test_features(self):
        days = purchase_days(sales())
        features = build_features(days, "2025-03-01", {1: "A", 2: "B", 3: "C"}, popular=1)
        row = features.loc[(10, 1)]
        self.assertEqual(row["owns_product"], 1)
        self.assertLessEqual(row["days_since_last"], 7)
        self.assertEqual(row["median_gap"], 7)
        self.assertNotIn((10, 3), features.index)

    # Of a pharmacy's neighbors that bought anything in the last 90 days, the
    # share that bought each candidate product and generic.
    def test_neighbor_features(self):
        days = purchase_days(sales())
        mapping = {1: "A", 2: "B", 3: "C"}
        # 10's neighbors: 11 and 12 (active), 99 (never bought anything).
        neighbors = {10: [11, 12, 99], 11: [10], 12: [10], 99: [10]}
        features = build_features(days, "2025-05-25", mapping, popular=3, neighbor_dict=neighbors)
        row = features.loc[(10, 1)]
        self.assertEqual(row["active_neighbors_90"], 2)
        self.assertEqual(row["neighbor_product_share_90"], 1.0)
        self.assertEqual(row["neighbor_generic_share_90"], 1.0)
        self.assertEqual(features.loc[(10, 2), "neighbor_product_share_90"], 0.0)
        self.assertTrue(pd.isna(features.loc[(15, 1), "neighbor_product_share_90"]))
        self.assertNotIn("active_neighbors_90", build_features(days, "2025-05-25", mapping).columns)

    # The weekly product is far more likely than the one-off, and reminders,
    # homepage and cross-selling all rank with the model.
    def test_engines_rank_with_the_model(self):
        ctx, cross, home = engines()
        ranked = ctx.purchase_scores.generics(10)
        self.assertEqual(ranked[0]["generic_id"], "A")
        probability = {row["generic_id"]: row["probability"] for row in ranked}
        self.assertGreater(probability["A"], probability.get("B", 0) + 0.3)
        with patch.object(temporal, "REORDER_MIN_PROBABILITY", 0.3):
            reminders = cross.reorder.recommend(10, ctx.reference_date, live=False)
        self.assertEqual([r["generic_id"] for r in reminders], ["A"])
        self.assertEqual(reminders[0]["expected_reorder_interval"], 7)
        self.assertIsNotNone(reminders[0]["due_date"])
        with patch.object(temporal, "REORDER_MIN_PROBABILITY", 0.3):
            page = home.homepage_recommend_products(10, 5, as_of_date=ctx.reference_date)
            basket = cross.cross_selling_recommend_products(10, [3], 5, as_of_date=ctx.reference_date)
        self.assertEqual(page[0]["recommendation_type"], "reorder")
        self.assertNotIn("A", [r["generic_id"] for r in page[1:]])
        self.assertNotIn("C", [r["generic_id"] for r in basket])

    # A purchase after the prediction date clears the reminder until it is due again.
    def test_new_purchase_clears_the_reminder(self):
        ctx, cross, _ = engines()
        scores = ctx.purchase_scores
        bought = {(10, "A"): {"last_purchase_date": scores.as_of + pd.Timedelta(days=1),
                              "expected_reorder_interval": 7, "regularity_score": 1.0}}
        reorder = cross.reorder
        with patch.object(temporal, "REORDER_MIN_PROBABILITY", 0.3):
            soon = reorder._predicted(10, scores.as_of + pd.Timedelta(days=3), set(), scores, bought)
            later = reorder._predicted(10, scores.as_of + pd.Timedelta(days=9), set(), scores, bought)
        self.assertEqual(soon, [])
        self.assertEqual([r["generic_id"] for r in later], ["A"])
        self.assertEqual(later[0]["last_purchase_date"], scores.as_of + pd.Timedelta(days=1))


if __name__ == "__main__":
    unittest.main()
