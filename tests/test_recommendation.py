"""Check data handling, scoring, recommendations and evaluation with small fixtures."""

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from association_rules import build_rule_lookup, build_transaction_matrix, generate_rules, mine_frequent_itemsets
from cross_selling import CrossSellingRecommender
from data_preparation import clean_sales, temporal_split, build_baskets
from evaluation import evaluate_global, evaluate_holdout, ranking_metrics
from products import build_generic_mapping, ProductGraphRanker
from homepage import HomepageRecommender
from pipeline import build_context, build_pipeline
from temporal import build_reorder_stats, compute_reorder_score
from main import demo_global, demo_self, demo_neighbor


# Create a small shared dataset, model context and two recommenders for tests.
def fixture():
    data = pd.DataFrame([
        (1, 10, 1, 1, '2025-01-01', 'A'),
        (2, 10, 2, 1, '2025-01-02', 'B'),
        (3, 20, 3, 1, '2025-01-03', 'C'),
        (4, 10, 2, 1, '2025-01-04', 'B'),
        (5, 10, 2, 1, '2025-01-06', 'B'),
    ], columns=['SalesOrders_ID', 'MainAccount_ID', 'ProductMain_ID', 'Qty', 'CreateDate', 'Generic_ID'])
    data.CreateDate = pd.to_datetime(data.CreateDate)
    rules = pd.DataFrame([
        {'antecedents': frozenset({'A'}), 'consequents': frozenset({'B'}), 'support': .2, 'confidence': .8, 'lift': 2},
        {'antecedents': frozenset({'A','C'}), 'consequents': frozenset({'B'}), 'support': .1, 'confidence': .8, 'lift': 2},
    ])
    lookup, index = build_rule_lookup(rules)
    mapping = {1:'A',2:'B',3:'C'}
    reverse = {'A':[1],'B':[2],'C':[3]}
    neighbors = {10:[20],20:[10]}
    ranker = ProductGraphRanker(data, reverse, neighbors, data.CreateDate.max())
    ctx = build_context(data, data, neighbors, rules, lookup, index,
                        build_reorder_stats(data, 'Generic_ID', min_samples=2), data.CreateDate.max(), mapping, reverse, ranker)
    return ctx, CrossSellingRecommender(ctx), HomepageRecommender(ctx)


# Verify recommendation behavior and guard against previously identified regressions.
class RecommendationTests(unittest.TestCase):
    # Verify cleaning is shared and retains singletons.
    def test_cleaning_is_shared_and_retains_singletons(self):
        ctx, _, _ = fixture()
        data = ctx.train_data.copy()
        data.loc[0,'Qty'] = -1
        data.loc[1,'Qty'] = 0
        data.loc[2,'Qty'] = float('nan')
        result = clean_sales(data)
        self.assertEqual(set(result.SalesOrders_ID), {4,5})
        transactions, _ = build_transaction_matrix(result, 'Generic_ID')
        self.assertEqual(transactions, [['B'],['B']])
        stats = build_reorder_stats(ctx.train_data, 'Generic_ID', min_samples=2)
        self.assertEqual(stats[(10,'B')]['n_purchases'],3)

    # Verify product basket and empty explanations do not crash demos.
    def test_product_basket_and_empty_explanations_do_not_crash_demos(self):
        _, recommender, _ = fixture()
        recommendations, table = evaluate_global(recommender,10,[1])
        self.assertEqual(recommendations[0][0], 'B')
        self.assertEqual(table.Consequent.tolist(), ['B'])
        _, empty = evaluate_global(recommender,10,[999])
        self.assertIn('Consequent', empty.columns)
        with contextlib.redirect_stdout(io.StringIO()):
            demo_global(recommender)
            demo_self(recommender)
            demo_neighbor(recommender)

    # Verify overlapping rules do not inflate score.
    def test_overlapping_rules_do_not_inflate_score(self):
        _, recommender, _ = fixture()
        self.assertEqual(recommender._association_candidates({'A','C'})['B'], 1)
        for row in recommender.cross_selling_recommend_products(10,[1]):
            self.assertTrue(0 <= row['generic_score'] <= 1)

    # Verify histories generate candidates without rules and exclude basket.
    def test_histories_generate_candidates_without_rules_and_exclude_basket(self):
        _, recommender, _ = fixture()
        self.assertEqual(recommender.self_recommend_products(10,[999])[0][0], 'B')
        self.assertEqual(recommender.neighbor_recommend_products(10,[999]), [('C',1)])
        rows = recommender.cross_selling_recommend_products(10,[1])
        self.assertIn(3, [r['selected_product_id'] for r in rows])
        self.assertNotIn(1, [r['selected_product_id'] for r in rows])
        self.assertEqual(recommender.neighbor_recommend_products(999,[]), [])

    # Verify homepage resolves products.
    def test_homepage_resolves_products(self):
        _, _, homepage = fixture()
        rows = homepage.homepage_recommend_products(10)
        self.assertTrue(rows)
        for row in rows:
            self.assertIn(row['selected_product_id'], {1,2,3})
            self.assertIn('generic_score',row)
        self.assertEqual(homepage.homepage_recommend_products(10,0,as_of_date=homepage.ctx.reference_date), [])

    # Verify stored groups are kept, unknown products get their own group and
    # only the requested products are returned.
    def test_mapping_uses_stored_groups_and_own_groups_for_unknown_products(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'mapping.json'
            path.write_text(json.dumps({"1": "GEN-571", "2": "GEN-571", "3": "P-3"}))
            mapping, reverse = build_generic_mapping([1, 2, 4], mapping_path=path)
            self.assertEqual(mapping, {1: "GEN-571", 2: "GEN-571", 4: "P-4"})
            self.assertEqual(reverse, {"GEN-571": [1, 2], "P-4": [4]})
            self.assertEqual(json.loads(path.read_text())["3"], "P-3")  # file is never rewritten
            alone, _ = build_generic_mapping([5, 6], mapping_path=Path(tmp)/'missing.json')
            self.assertEqual(alone, {5: "P-5", 6: "P-6"})

    # Verify sparse mining includes singletons in support.
    def test_sparse_mining_includes_singletons_in_support(self):
        data = pd.DataFrame({"SalesOrders_ID": [1,1,2,2,3,4],
                             "Generic_ID": ["A","B","A","B","A","C"]})
        with contextlib.redirect_stdout(io.StringIO()):
            _, matrix = build_transaction_matrix(data, "Generic_ID")
            itemsets = mine_frequent_itemsets(matrix, min_support=.2)
            rules = generate_rules(itemsets, min_confidence=.5, min_lift=1)
        rule = rules[(rules.antecedents == frozenset({"A"})) &
                     (rules.consequents == frozenset({"B"}))].iloc[0]
        self.assertAlmostEqual(rule.support, .5)
        self.assertAlmostEqual(rule.confidence, 2/3)
        self.assertAlmostEqual(rule.lift, 4/3)

    # Verify reorder deduplicates different timestamps on same day.
    def test_reorder_deduplicates_different_timestamps_on_same_day(self):
        data = pd.DataFrame({"MainAccount_ID": [1]*4, "ProductMain_ID": [10]*4,
                             "CreateDate": pd.to_datetime(["2025-01-01 10:00", "2025-01-01 15:00",
                                                            "2025-01-03 10:00", "2025-01-05 10:00"])})
        stats = build_reorder_stats(data, min_samples=2)[(1,10)]
        self.assertEqual(stats["n_purchases"],3)
        self.assertEqual(stats["expected_reorder_interval"],2)

    # Verify each pharmacy keeps its own reorder cycle and thin histories get none.
    def test_reorder_cycle_is_learned_per_pharmacy(self):
        data = pd.DataFrame({
            "MainAccount_ID": [1]*4 + [2]*4 + [3]*3,
            "ProductMain_ID": [10]*11,
            "CreateDate": pd.to_datetime([
                "2025-01-01","2025-01-08","2025-01-15","2025-01-22",   # pharmacy 1: weekly
                "2025-01-01","2025-01-31","2025-03-02","2025-04-01",   # pharmacy 2: monthly
                "2025-01-01","2025-01-08","2025-01-15",                # pharmacy 3: two gaps only
            ]),
        })
        stats = build_reorder_stats(data, min_samples=3)
        self.assertEqual(stats[(1,10)]["expected_reorder_interval"], 7.0)
        self.assertEqual(stats[(2,10)]["expected_reorder_interval"], 30.0)
        self.assertEqual(stats[(1,10)]["regularity_score"], 1.0)
        self.assertEqual(stats[(2,10)]["n_purchases"], 4)
        self.assertNotIn((3,10), stats)

    # Verify vectorized reorder matches gap formula, and irregular patterns are dropped.
    def test_vectorized_reorder_matches_gap_formula(self):
        import numpy as np
        min_regularity = 0.5
        rng = np.random.default_rng(42)
        rows = []
        expected = {}
        for product in range(30):
            gaps = rng.integers(1,20,size=6)
            dates = pd.Timestamp("2025-01-01") + pd.to_timedelta(np.r_[0, gaps.cumsum()], unit="D")
            rows.extend((10, product, date) for date in dates)
            expected[(10,product)] = (float(np.median(gaps)), float(np.clip(1-np.std(gaps)/np.mean(gaps),0,1)))
        stats = build_reorder_stats(pd.DataFrame(rows, columns=["MainAccount_ID","ProductMain_ID","CreateDate"]),
                                    min_regularity=min_regularity)
        reliable = {k: v for k,v in expected.items() if v[1] >= min_regularity}
        unreliable = set(expected) - set(reliable)
        self.assertTrue(reliable and unreliable)  # both groups are exercised by this seed
        for key,(interval,regularity) in reliable.items():
            self.assertEqual(stats[key]["expected_reorder_interval"],interval)
            self.assertAlmostEqual(stats[key]["regularity_score"],regularity)
        for key in unreliable:
            self.assertNotIn(key,stats)

    # Verify time split rejects degenerate dates.
    def test_time_split_rejects_degenerate_dates(self):
        ctx,_,_ = fixture()
        data = ctx.train_data.copy()
        data.CreateDate = pd.Timestamp('2025-01-01')
        with self.assertRaises(ValueError):
            temporal_split(data)
        with self.assertRaises(ValueError):
            temporal_split(ctx.train_data,1)

    # Verify main runs all demo steps.
    def test_main_runs_all_demo_steps(self):
        from unittest.mock import patch
        import main
        ctx, recommender, homepage = fixture()
        artifacts = {"recommender": recommender, "homepage": homepage,
                     "train_data": ctx.train_data, "neighbor_dict": ctx.neighbor_dict}
        with patch.object(main, "build_pipeline", return_value=artifacts), contextlib.redirect_stdout(io.StringIO()):
            main.main()

    # Verify built and serialized baskets exclude existing products.
    def test_built_and_serialized_baskets_exclude_existing_products(self):
        ctx, recommender, _ = fixture()
        with contextlib.redirect_stdout(io.StringIO()):
            basket = build_baskets(ctx.train_data).iloc[0]["products"]
        self.assertEqual(basket, [1])
        numeric = recommender.cross_selling_recommend_products(10, basket)
        serialized = recommender.cross_selling_recommend_products(10, [" 1 "])
        self.assertEqual(numeric, serialized)
        self.assertNotIn(1, [r["selected_product_id"] for r in numeric])
        self.assertEqual(recommender._to_generic_basket([1,"1","A"]), {"A"})

    # Verify prediction date validation.
    def test_prediction_date_validation(self):
        ctx, recommender, _ = fixture()
        for date in ("2024-01-01", pd.NaT, "2025-01-07T00:00:00Z"):
            with self.subTest(date=date), self.assertRaises(ValueError):
                recommender.cross_selling_recommend_products(10, [], as_of_date=date)
        expected = recommender.cross_selling_recommend_products(10, [], as_of_date=ctx.reference_date)
        self.assertEqual(expected, recommender.cross_selling_recommend_products(
            10, [], as_of_date=ctx.reference_date))
        self.assertTrue(recommender.cross_selling_recommend_products(10, [], as_of_date="2025-02-01"))

    # A reminder offers the brand the pharmacy buys, even when another brand is
    # more popular; a substitute is chosen only when its own brands can't be offered.
    def test_reorder_keeps_the_pharmacys_usual_product(self):
        data = pd.DataFrame([
            (1, 10, 1, 1, '2025-01-01'), (2, 10, 1, 1, '2025-01-08'),
            (3, 10, 1, 1, '2025-01-15'), (4, 10, 1, 1, '2025-01-22'),
        ] + [(10 + i, 20 + i, 2, 1, '2025-01-05') for i in range(20)],
            columns=['SalesOrders_ID', 'MainAccount_ID', 'ProductMain_ID', 'Qty', 'CreateDate'])
        data.CreateDate = pd.to_datetime(data.CreateDate)
        data['Generic_ID'] = 'G'
        mapping, reverse = {1: 'G', 2: 'G'}, {'G': [1, 2]}
        neighbors = {10: list(range(20, 40))}
        ranker = ProductGraphRanker(data, reverse, neighbors, data.CreateDate.max())
        ctx = build_context(data, data, neighbors, pd.DataFrame(), [], {},
                            build_reorder_stats(data, 'Generic_ID', min_samples=2),
                            data.CreateDate.max(), mapping, reverse, ranker)
        self.assertEqual(ranker.select_product(10, 'G')['selected_product_id'], 2)
        reminders = CrossSellingRecommender(ctx).reorder.recommend(10, '2025-01-29', live=False)
        self.assertEqual([r['selected_product_id'] for r in reminders], [1])
        self.assertIsNone(reminders[0]['usual_product_id'])
        ranker.is_available = lambda pharmacy, product: product != 1
        substitute = ranker.select_usual_product(10, 'G')
        self.assertEqual((substitute['selected_product_id'], substitute['usual_product_id']), (2, 1))
        self.assertIsNone(ranker.select_usual_product(25, 'G')['usual_product_id'])

    # Each further item of a category counts decay times less, so a slightly
    # weaker item of another category moves up; decay 1 keeps the order.
    def test_diversify(self):
        from homepage import diversify
        rows = [{"generic_id": g, "generic_score": s, "cat": c} for g, s, c in
                (("a", 1.0, "X"), ("b", 0.9, "X"), ("c", 0.85, "X"), ("d", 0.8, "Y"))]
        category = lambda row: row["cat"]
        self.assertEqual([r["generic_id"] for r in diversify(rows, category, 1.0, 4)], ["a", "b", "c", "d"])
        self.assertEqual([r["generic_id"] for r in diversify(rows, category, 0.8, 4)], ["a", "d", "b", "c"])
        self.assertEqual(len(diversify(rows, category, 0.8, 2)), 2)

    # Verify reorder peaks then decays and drops from candidates.
    def test_reorder_peaks_then_decays_and_drops_from_candidates(self):
        start = pd.Timestamp("2025-01-01")
        stats = {(10,"B"): {"last_purchase_date": start,
                             "expected_reorder_interval": 7, "regularity_score": .8}}
        # Calculate the test reorder score at a given number of days after purchase.
        def score(days):
            return compute_reorder_score(10,"B",start + pd.Timedelta(days=days),stats)
        for days, expected in ((-1,0),(0,0),(7,.8),(14,.4),(21,.2)):
            self.assertAlmostEqual(score(days),expected)
        self.assertLess(score(3),score(7))
        self.assertLess(score(365),.001)

    # Verify known metric values.
    def test_known_metric_values(self):
        metrics = ranking_metrics([1,9,2], {1,2},3)
        self.assertAlmostEqual(metrics['precision_at_k'], 2/3)
        self.assertEqual(metrics['recall_at_k'],1)
        self.assertEqual(ranking_metrics([], {1},3)['ndcg_at_k'],0)
        self.assertEqual(ranking_metrics([1,1], {1},2)['precision_at_k'],.5)

    # Baselines rank by training invoices, skip the basket, and the pharmacy
    # baseline falls back to overall popularity; the evaluation compares on the same cases.
    def test_baselines_and_comparison(self):
        from evaluation import Baselines, mean_ci
        ctx, recommender, homepage = fixture()
        baselines = Baselines(ctx)
        self.assertEqual(baselines.popular, [2, 1, 3])
        self.assertEqual(baselines.recommend("global_popular", 20, [2], 2), [1, 3])
        self.assertEqual(baselines.recommend("pharmacy_top", 20, [2], 2), [3, 1])
        mean, ci = mean_ci([0, 1, 1, 0])
        self.assertAlmostEqual(mean, .5)
        self.assertAlmostEqual(ci, 1.96 * (1 / 3) ** .5 / 2)
        test = pd.DataFrame([(30, 10, 1, '2025-02-01'), (30, 10, 3, '2025-02-01'),
                             (31, 20, 2, '2025-02-02')],
                            columns=['SalesOrders_ID', 'MainAccount_ID', 'ProductMain_ID', 'CreateDate'])
        test.CreateDate = pd.to_datetime(test.CreateDate)
        result = evaluate_holdout({'test_data': test, 'product_to_generic': ctx.product_to_generic,
                                   'recommender': recommender, 'homepage': homepage}, top_n=2)
        self.assertEqual(result['baselines'].shape[0], 4)
        self.assertEqual(result['comparison'].shape[0], 4)
        self.assertIn('ndcg_at_k_ci', result['summary'].columns)
        home = result['baselines'].set_index(['task', 'method'])
        self.assertEqual(home.loc[('homepage', 'pharmacy_top'), 'evaluated_cases'], 2)

    # A reminder counts when its generic is bought within the window; the
    # baseline gives the same number of the pharmacy's most-bought generics.
    def test_evaluate_reorders(self):
        from evaluation import evaluate_reorders
        ctx, recommender, _ = fixture()
        ctx.reference_date = pd.Timestamp('2025-01-08')
        test = pd.DataFrame([(40, 10, 2, '2025-01-20'), (41, 20, 3, '2025-03-30')],
                            columns=['SalesOrders_ID', 'MainAccount_ID', 'ProductMain_ID', 'CreateDate'])
        test.CreateDate = pd.to_datetime(test.CreateDate)
        result = evaluate_reorders({'test_data': test, 'product_to_generic': ctx.product_to_generic,
                                    'recommender': recommender}).set_index('method')
        self.assertEqual(result.loc['model', 'reminders'], 1)
        self.assertEqual(result.loc['model', 'pharmacies'], 1)
        self.assertEqual(result.loc['model', 'bought_within_window'], 1.0)
        self.assertEqual(result.loc['pharmacy_top', 'bought_within_window'], 1.0)
        self.assertTrue(result.loc['model', 'window_complete'])

    # Verify holdout counts unknown targets and keeps singleton homepage.
    def test_holdout_counts_unknown_targets_and_keeps_singleton_homepage(self):
        ctx, recommender, homepage = fixture()
        test = pd.DataFrame([(20,10,999,'2025-02-01'),(21,20,1,'2025-02-02'),(21,20,2,'2025-02-02')],
                            columns=['SalesOrders_ID','MainAccount_ID','ProductMain_ID','CreateDate'])
        test.CreateDate = pd.to_datetime(test.CreateDate)
        result = evaluate_holdout({'test_data':test, 'product_to_generic':ctx.product_to_generic,
                                   'recommender':recommender,'homepage':homepage}, top_n=2)
        summary = result['summary'].set_index('task')
        self.assertEqual(summary.loc['homepage','evaluated_cases'],2)
        self.assertEqual(summary.loc['homepage','unknown_targets'],1)
        self.assertEqual(summary.loc['cross_selling','skipped_singletons'],1)
        self.assertEqual(summary.loc['cross_selling','evaluated_cases'],1)

    # Verify pipeline never fits test products and runs without rules.
    def test_pipeline_never_fits_test_products_and_runs_without_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            pd.DataFrame({'MainAccount_ID':[10], 'CompanyType_ID':[1], 'DepID':[1],
                          'LatitudePoint':[35.7], 'LongitudePoint':[51.4]}).to_csv(root/'customers.csv',index=False)
            rows=[(1,10,1,1,'2025-01-01'),(2,10,1,1,'2025-01-02'),
                  (3,10,2,-1,'2025-01-03'),(4,10,999,1,'2025-02-01')]
            pd.DataFrame(rows).to_csv(root/'sales.csv',header=False,index=False)
            with contextlib.redirect_stdout(io.StringIO()):
                artifacts=build_pipeline(False, holdout=True, customers_path=root/'customers.csv',sales_path=root/'sales.csv',mapping_path=root/'mapping.json',products_path=root/'products.csv')
            self.assertEqual(set(artifacts['product_to_generic']), {1})
            self.assertTrue(artifacts['test_data'].Generic_ID.isna().all())
            self.assertEqual(set(artifacts['train_data'].SalesOrders_ID), {1,2})
            self.assertTrue(artifacts['rules'].empty)
            self.assertTrue(artifacts['homepage'].homepage_recommend_products(10))
            self.assertTrue(artifacts['recommender'].cross_selling_recommend_products(10,[]))

    # Verify inactive or deleted products stay in the history but are never recommended.
    def test_inactive_and_deleted_products_are_not_recommended(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            pd.DataFrame({'MainAccount_ID':[10], 'CompanyType_ID':[5], 'DepID':[1],
                          'LatitudePoint':[35.7], 'LongitudePoint':[51.4]}).to_csv(root/'customers.csv',index=False)
            rows=[(1,10,1,1,'2025-01-01'),(1,10,3,1,'2025-01-01'),(2,10,2,1,'2025-01-02'),
                  (3,10,4,1,'2025-01-03'),(4,10,1,1,'2025-02-01')]
            pd.DataFrame(rows).to_csv(root/'sales.csv',header=False,index=False)
            (root/'mapping.json').write_text(json.dumps({"1":"GEN-1","2":"GEN-1","3":"P-3","4":"P-4"}))
            pd.DataFrame({'ProductMain_ID':[1,2,3,4], 'is_active':[True,False,True,True],
                          'is_deleted':[False,False,True,False]}).to_csv(root/'products.csv',index=False)
            with contextlib.redirect_stdout(io.StringIO()):
                artifacts=build_pipeline(False, customers_path=root/'customers.csv',sales_path=root/'sales.csv',
                                         mapping_path=root/'mapping.json',products_path=root/'products.csv')
            self.assertEqual(artifacts['product_to_generic'][2], 'GEN-1')   # history keeps product 2
            self.assertEqual(artifacts['ctx'].generic_to_products, {'GEN-1':[1], 'P-4':[4]})
            rows = artifacts['homepage'].homepage_recommend_products(10, 10)
            self.assertTrue(rows)
            self.assertTrue({r['selected_product_id'] for r in rows} <= {1, 4})

    # Verify the default serving pipeline fits every invoice and holds nothing out.
    def test_pipeline_fits_all_invoices_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            pd.DataFrame({'MainAccount_ID':[10], 'CompanyType_ID':[1], 'DepID':[1],
                          'LatitudePoint':[35.7], 'LongitudePoint':[51.4]}).to_csv(root/'customers.csv',index=False)
            rows=[(1,10,1,1,'2025-01-01'),(2,10,1,1,'2025-01-02'),(4,10,999,1,'2025-02-01')]
            pd.DataFrame(rows).to_csv(root/'sales.csv',header=False,index=False)
            with contextlib.redirect_stdout(io.StringIO()):
                artifacts=build_pipeline(False, customers_path=root/'customers.csv',sales_path=root/'sales.csv',mapping_path=root/'mapping.json',products_path=root/'products.csv')
            self.assertEqual(set(artifacts['product_to_generic']), {1, 999})
            self.assertEqual(set(artifacts['train_data'].SalesOrders_ID), {1,2,4})
            self.assertTrue(artifacts['test_data'].empty)
            self.assertIsNone(artifacts['cutoff_date'])
            self.assertEqual(artifacts['reference_date'], pd.Timestamp('2025-02-01'))
            with self.assertRaises(ValueError):
                evaluate_holdout(artifacts)




# Verify independent mandatory reminders in both output engines.
class IndependentReorderTests(unittest.TestCase):
    # Before the due date only normal recommendations are displayed.
    def test_due_boundary_and_independent_top_n(self):
        ctx, cross, home = fixture()
        for engine in (lambda date,n: cross.cross_selling_recommend_products(10,[],n,date),
                       lambda date,n: home.homepage_recommend_products(10,n,date)):
            early = engine("2025-01-07",0)
            self.assertEqual(early,[])
            due = engine("2025-01-08",0)
            self.assertEqual([r["generic_id"] for r in due],["B"])
            self.assertTrue(due[0]["is_mandatory"])
            self.assertEqual(due[0]["due_date"],pd.Timestamp("2025-01-08"))
            later = engine("2025-01-10",1)
            self.assertEqual(later[0]["generic_id"],"B")
            self.assertEqual(later[0]["overdue_days"],2)
            self.assertEqual(len(later),2)
            self.assertEqual(sum(r["generic_id"] == "B" for r in later),1)
            self.assertNotIn("reorder",later[1]["generic_scores"])
            # More than one interval overdue: the reminder is dropped.
            expired = engine("2025-01-11",0)
            self.assertEqual(expired,[])

    # All due reminders survive a limit smaller than their number.
    def test_overflow_and_basket_exclusion(self):
        ctx,cross,home = fixture()
        pattern = dict(ctx.reorder_stats[(10,"B")])
        ctx.reorder_stats.update({(10,"A"):dict(pattern),(10,"C"):dict(pattern)})
        self.assertEqual(len(home.homepage_recommend_products(10,1,"2025-01-08")),3)
        rows=cross.cross_selling_recommend_products(10,["1"],1,"2025-01-08")
        self.assertEqual({r["generic_id"] for r in rows},{"B","C"})
        self.assertTrue(all(r["recommendation_type"] == "reorder" for r in rows))

    # Reminders are ordered by reorder score and capped at MAX_REORDER_REMINDERS.
    def test_reminders_most_due_first_and_capped(self):
        from unittest.mock import patch
        import temporal
        ctx,_,home = fixture()
        base = pd.Timestamp("2025-01-01")
        ctx.reorder_stats = {
            (10, f"G{i}"): {"last_purchase_date": base, "expected_reorder_interval": 7,
                           "regularity_score": (i + 1) / 20, "n_purchases": 5}
            for i in range(12)}
        ctx.generic_to_products.update({f"G{i}": [2] for i in range(12)})
        with patch.object(temporal, "MAX_REORDER_REMINDERS", 4):
            rows = home.reorder.recommend(10, "2025-01-08", live=False)
        self.assertEqual([r["generic_id"] for r in rows], ["G11", "G10", "G9", "G8"])
        self.assertEqual(len(home.reorder.recommend(10, "2025-01-08", live=False)), 10)

    # Live calls read the clock again instead of freezing on the training date.
    def test_clock_advances_without_retraining(self):
        from unittest.mock import patch
        import temporal
        _,cross,home=fixture()
        timestamp=pd.Timestamp
        for date,expected in (("2025-01-07",0),("2025-01-08",1)):
            with patch.object(temporal.pd,"Timestamp",wraps=timestamp) as clock:
                clock.now.return_value=timestamp(date)
                self.assertEqual(len(cross.cross_selling_recommend_products(10,[],0)),expected)
                self.assertEqual(len(home.homepage_recommend_products(10,0)),expected)

    # A newer known purchase moves the expected reminder date forward.
    def test_new_purchase_reschedules_reminder(self):
        ctx,cross,home=fixture()
        ctx.reorder_stats[(10,"B")]["last_purchase_date"]=pd.Timestamp("2025-01-09")
        self.assertEqual(home.homepage_recommend_products(10,0,"2025-01-10"),[])
        self.assertEqual(len(home.homepage_recommend_products(10,0,"2025-01-11")),1)

    # Historical evaluation must never use the live clock, including homepage calls.
    def test_holdout_uses_explicit_dates(self):
        from unittest.mock import patch
        import temporal
        ctx,cross,home=fixture()
        test=pd.DataFrame({"SalesOrders_ID":[9,9],"MainAccount_ID":[10,10],
                           "ProductMain_ID":[1,2],"CreateDate":pd.to_datetime(["2025-02-01"]*2)})
        with patch.object(temporal.pd,"Timestamp",wraps=pd.Timestamp) as clock:
            clock.now.side_effect=AssertionError("Evaluation used live clock")
            result=evaluate_holdout({"test_data":test,"product_to_generic":ctx.product_to_generic,
                                     "recommender":cross,"homepage":home})
        self.assertEqual(result["summary"].evaluated_cases.tolist(),[1,1])




# Verify that current purchases reschedule live reminders without contaminating evaluation.
class LiveReorderTests(unittest.TestCase):
    # Write the same headerless sales format used by the pipeline.
    def write_sales(self, path, extra=()):
        rows=[(0,10,2,1,"2024-12-31"),(1,10,2,1,"2025-01-02"),(2,10,2,1,"2025-01-04"),
              (3,10,2,1,"2025-01-06"),*extra]
        pd.DataFrame(rows).to_csv(path,index=False,header=False)

    # The same already-loaded engines see an appended purchase on the next live request.
    def test_appended_purchase_refreshes_both_engines(self):
        from unittest.mock import patch
        from temporal import LiveReorderHistory
        import temporal
        ctx,cross,home=fixture()
        frozen=dict(ctx.reorder_stats)
        timestamp=pd.Timestamp
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sales.csv"
            self.write_sales(path)
            ctx.live_reorder_history=LiveReorderHistory(path,ctx.product_to_generic)
            with patch.object(temporal.pd,"Timestamp",wraps=timestamp) as clock:
                clock.now.return_value=timestamp("2025-01-08 12:00")
                self.assertEqual(len(home.homepage_recommend_products(10,0)),1)
                self.write_sales(path,[(4,10,2,1,"2025-01-08")])
                self.assertEqual(cross.cross_selling_recommend_products(10,[],0),[])
                self.assertEqual(home.homepage_recommend_products(10,0),[])
                clock.now.return_value=timestamp("2025-01-10")
                rows=home.homepage_recommend_products(10,0)
                self.assertEqual(rows[0]["last_purchase_date"],timestamp("2025-01-08"))
                self.assertEqual(rows[0]["due_date"],timestamp("2025-01-10"))
            self.assertEqual(ctx.reorder_stats,frozen)
            # Explicit historical calls still use the original January 6 purchase.
            self.assertEqual(len(home.homepage_recommend_products(10,0,"2025-01-08")),1)

    # Unchanged files share a cache; future timestamps become eligible without a file rewrite.
    def test_cache_and_future_purchase_boundary(self):
        from unittest.mock import patch
        import temporal
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sales.csv"
            self.write_sales(path,[(4,10,2,1,"2025-01-08 15:00:00")])
            history=temporal.LiveReorderHistory(path,{2:"B"})
            # Use a uniform CSV date format for this test's intraday timestamps.
            data=pd.read_csv(path,header=None)
            data[4]=pd.to_datetime(data[4],format="mixed").dt.strftime("%Y-%m-%d %H:%M:%S")
            data.to_csv(path,header=False,index=False)
            with patch.object(temporal,"load_sales",wraps=temporal.load_sales) as read:
                before=history.statistics(pd.Timestamp("2025-01-08 12:00"))
                cached=history.statistics(pd.Timestamp("2025-01-08 13:00"))
                self.assertIs(before,cached)
                self.assertEqual(before[(10,"B")]["last_purchase_date"],pd.Timestamp("2025-01-06"))
                after=history.statistics(pd.Timestamp("2025-01-08 15:00"))
                self.assertEqual(after[(10,"B")]["last_purchase_date"],pd.Timestamp("2025-01-08"))
                self.assertEqual(read.call_count,1)

    # All known brands of a generic reset the same reminder; invalid purchases do not.
    def test_generic_history_and_positive_purchase_filter(self):
        from temporal import LiveReorderHistory
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"sales.csv"
            self.write_sales(path,[(4,10,4,1,"2025-01-08"),(5,10,2,-1,"2025-01-09"),
                                   (6,10,2,0,"2025-01-10"),(7,10,999,1,"2025-01-11")])
            history=LiveReorderHistory(path,{2:"B",4:"B"})
            stats=history.statistics(pd.Timestamp("2025-01-12"))
            self.assertEqual(set(stats),{(10,"B")})
            self.assertEqual(stats[(10,"B")]["last_purchase_date"],pd.Timestamp("2025-01-08"))
            self.assertEqual(stats[(10,"B")]["n_purchases"],5)

    # Historical evaluation never attempts to load a live sales source.
    def test_evaluation_ignores_live_source(self):
        from temporal import LiveReorderHistory
        ctx,cross,home=fixture()
        ctx.live_reorder_history=LiveReorderHistory("/tmp/nonexistent-reorder-source.csv",ctx.product_to_generic)
        test=pd.DataFrame({"SalesOrders_ID":[9,9],"MainAccount_ID":[10,10],
                           "ProductMain_ID":[1,2],"CreateDate":pd.to_datetime(["2025-02-01"]*2)})
        result=evaluate_holdout({"test_data":test,"product_to_generic":ctx.product_to_generic,
                                "recommender":cross,"homepage":home})
        self.assertEqual(result["summary"].evaluated_cases.tolist(),[1,1])
        with self.assertRaises(FileNotFoundError):
            home.homepage_recommend_products(10,0)


if __name__ == '__main__':
    unittest.main()
