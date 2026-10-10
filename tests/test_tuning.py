"""Check the weight grid, the validation split and the weight tuning with small fixtures."""

from pathlib import Path
import sys
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluation import holdout_cases, recommend_case
from test_recommendation import fixture
from tuning import config_lines, predict, prepare_cases, simplex_grid, split_by_pharmacy, tune_weights


# Build artifacts with held-out invoices from both fixture pharmacies.
def artifacts_with_test():
    ctx, recommender, homepage = fixture()
    test = pd.DataFrame([(20,10,1,'2025-02-01'),(20,10,3,'2025-02-01'),
                         (21,20,1,'2025-02-02'),(21,20,2,'2025-02-02')],
                        columns=['SalesOrders_ID','MainAccount_ID','ProductMain_ID','CreateDate'])
    test.CreateDate = pd.to_datetime(test.CreateDate)
    return {'test_data': test, 'product_to_generic': ctx.product_to_generic,
            'recommender': recommender, 'homepage': homepage}


class TuningTests(unittest.TestCase):
    # Every grid point is nonnegative and sums to one, and bad steps are rejected.
    def test_simplex_grid(self):
        grid = list(simplex_grid(['a','b','c'], 0.5))
        self.assertEqual(len(grid), 6)
        for weights in grid:
            self.assertAlmostEqual(sum(weights.values()), 1)
            self.assertTrue(all(v >= 0 for v in weights.values()))
        self.assertEqual(len(list(simplex_grid(['a','b','c','d'], 0.1))), 286)
        with self.assertRaises(ValueError):
            list(simplex_grid(['a','b'], 0.3))

    # No pharmacy appears in both the validation and the test half.
    def test_split_by_pharmacy_is_disjoint(self):
        cases = [{'pharmacy': p, 'n': i} for i, p in enumerate([1,1,2,3,3,4])]
        validation, test = split_by_pharmacy(cases)
        self.assertEqual(len(validation) + len(test), len(cases))
        self.assertFalse({c['pharmacy'] for c in validation} & {c['pharmacy'] for c in test})

    # Prepared cases reproduce exactly what the recommenders display.
    def test_prepared_predictions_match_recommenders(self):
        artifacts = artifacts_with_test()
        cases, _ = holdout_cases(artifacts)
        for case, prepared in zip(cases, prepare_cases(artifacts, cases)):
            expected = [r['selected_product_id'] for r in recommend_case(artifacts, case, 2)]
            self.assertEqual(predict(prepared, 2), expected)

    # Changing an engine's weights changes its ranking without touching config.
    def test_weights_are_per_instance(self):
        _, recommender, homepage = fixture()
        candidates = {'A': {'rule': 1.0, 'self': 0.0, 'neighbor': 0.0},
                      'C': {'rule': 0.0, 'self': 1.0, 'neighbor': 0.0}}
        recommender.weights = {'rule': 1.0, 'self': 0.0, 'neighbor': 0.0}
        self.assertEqual(recommender.rank_regular(10, candidates, 1)[0]['generic_id'], 'A')
        recommender.weights = {'rule': 0.0, 'self': 1.0, 'neighbor': 0.0}
        self.assertEqual(recommender.rank_regular(10, candidates, 1)[0]['generic_id'], 'C')
        self.assertNotEqual(homepage.weights, recommender.weights)

    # Tuning returns valid weights, reports both halves and restores the engines.
    def test_tune_weights_restores_engines(self):
        artifacts = artifacts_with_test()
        before = dict(artifacts['recommender'].weights)
        result = tune_weights(artifacts, top_n=2, step=0.5)
        self.assertEqual(set(result['weights']), {'cross_selling', 'homepage', 'product'})
        for weights in result['weights'].values():
            self.assertAlmostEqual(sum(weights.values()), 1)
        self.assertEqual(set(result['metrics'].split), {'validation', 'test'})
        self.assertEqual(artifacts['recommender'].weights, before)
        self.assertIn('RULE_WEIGHT = ', '\n'.join(config_lines(result['weights'])))


if __name__ == "__main__":
    unittest.main()
