"""Check the hold-out evaluation helpers, the time split and the suggestion diversity."""

from pathlib import Path
import sys
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data_preparation import clean_sales, temporal_split
from evaluation import holdout_cases, mean_ci, popular_products, ranking_metrics
from service import diversify


def sales():
    rows = [(1, 10, 1, 1, "2025-01-01"), (1, 10, 2, 1, "2025-01-01"), (2, 20, 2, 1, "2025-01-05"),
            (3, 10, 1, 2, "2025-02-01"), (3, 10, 3, 1, "2025-02-01"), (4, 20, 2, 1, "2025-02-03")]
    data = pd.DataFrame(rows, columns=["SalesOrders_ID", "MainAccount_ID", "ProductMain_ID", "Qty", "CreateDate"])
    data["CreateDate"] = pd.to_datetime(data["CreateDate"])
    return data


class EvaluationTests(unittest.TestCase):
    def test_known_metric_values(self):
        metrics = ranking_metrics([1, 9, 2], {1, 2}, 3)
        self.assertAlmostEqual(metrics["precision_at_k"], 2 / 3)
        self.assertEqual(metrics["recall_at_k"], 1)
        self.assertEqual(ranking_metrics([], {1}, 3)["ndcg_at_k"], 0)
        self.assertEqual(ranking_metrics([1, 1], {1}, 2)["precision_at_k"], .5)
        mean, ci = mean_ci([0, 1, 1, 0])
        self.assertAlmostEqual(mean, .5)
        self.assertAlmostEqual(ci, 1.96 * (1 / 3) ** .5 / 2)

    # Whole invoices go to one side of the cutoff; a single date is rejected.
    def test_time_split(self):
        train, test, _ = temporal_split(sales())
        self.assertEqual(set(train["SalesOrders_ID"]), {1, 2})
        self.assertEqual(set(test["SalesOrders_ID"]), {3, 4})
        same_day = sales().assign(CreateDate=pd.Timestamp("2025-01-01"))
        with self.assertRaises(ValueError):
            temporal_split(same_day)
        with self.assertRaises(ValueError):
            temporal_split(sales(), 1)

    # Basket cases keep every product on one side; each pharmacy's first
    # invoice is a suggestions case.
    def test_holdout_cases(self):
        cases = holdout_cases(sales())
        basket = [c for c in cases if c["task"] == "basket"]
        self.assertEqual(sorted(c["invoice_id"] for c in basket), [1, 3])
        for case in basket:
            self.assertEqual(len(case["visible"]) + len(case["targets"]), 2)
        self.assertEqual(sorted(c["invoice_id"] for c in cases if c["task"] == "suggestions"), [1, 2])
        self.assertEqual(popular_products(sales()), [2, 1, 3])
        self.assertEqual(popular_products(sales(), allowed={2, 3}), [2, 3])

    # Rows without a positive quantity are dropped.
    def test_cleaning(self):
        data = sales()
        data.loc[0, "Qty"] = -1
        data.loc[1, "Qty"] = float("nan")
        self.assertEqual(len(clean_sales(data)), 4)

    # Each further item of a category counts decay times less, so a slightly
    # weaker item of another category moves up; decay 1 keeps the order.
    def test_diversify(self):
        rows = [{"id": g, "score": s, "cat": c} for g, s, c in
                (("a", 1.0, "X"), ("b", 0.9, "X"), ("c", 0.85, "X"), ("d", 0.8, "Y"))]
        category = lambda row: row["cat"]
        self.assertEqual([r["id"] for r in diversify(rows, category, 1.0, 4)], ["a", "b", "c", "d"])
        self.assertEqual([r["id"] for r in diversify(rows, category, 0.8, 4)], ["a", "d", "b", "c"])
        self.assertEqual(len(diversify(rows, category, 0.8, 2)), 2)


if __name__ == "__main__":
    unittest.main()
