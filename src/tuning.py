"""Tune the recommendation blend weights on held-out validation pharmacies."""

import itertools
import math
import random

import pandas as pd

from evaluation import holdout_cases, mean_metrics, ranking_metrics
from temporal import resolve_request_date


# Config names of each tuned weight, used to print the suggested settings.
CONFIG_NAMES = {
    "cross_selling": {"rule": "RULE_WEIGHT", "self": "SELF_WEIGHT", "neighbor": "NEIGHBOR_WEIGHT"},
    "homepage": {"self": "SELF_HOME_WEIGHT", "neighbor": "NEIGHBOR_HOME_WEIGHT",
                 "global": "POPULARITY_HOME_WEIGHT"},
    "product": {"pharmacy_preference": "PHARMACY_PREFERENCE_WEIGHT",
                "recent_preference": "RECENT_PREFERENCE_WEIGHT",
                "local_popularity": "LOCAL_POPULARITY_WEIGHT",
                "global_popularity": "GLOBAL_POPULARITY_WEIGHT"},
}


# Enumerate every weight combination on a grid of the given step that sums to 1.
def simplex_grid(names, step):
    parts = round(1 / step)
    if parts < 1 or not math.isclose(parts * step, 1):
        raise ValueError("step must divide 1 evenly, e.g. 0.1 or 0.05.")
    for counts in itertools.product(range(parts + 1), repeat=len(names) - 1):
        if sum(counts) <= parts:
            yield dict(zip(names, [c / parts for c in counts] + [(parts - sum(counts)) / parts]))


# Split cases into validation and test halves by pharmacy, so no pharmacy is in both.
def split_by_pharmacy(cases, seed=42):
    pharmacies = sorted({case["pharmacy"] for case in cases})
    random.Random(seed).shuffle(pharmacies)
    validation = set(pharmacies[:len(pharmacies) // 2])
    return ([case for case in cases if case["pharmacy"] in validation],
            [case for case in cases if case["pharmacy"] not in validation])


# Compute once per case everything that does not depend on the weights: the due
# reminders and the source scores of every regular candidate.
def prepare_cases(artifacts, cases):
    prepared = []
    for case in cases:
        if case["task"] == "cross_selling":
            engine = artifacts["recommender"]
            basket = engine._to_generic_basket(case["visible"])
            date = resolve_request_date(engine.ctx.reference_date, case["date"])
            reorder = engine.reorder.recommend(case["pharmacy"], date, basket, live=False)
            due = {row["generic_id"] for row in reorder}
            candidates = engine.regular_candidates(case["pharmacy"], basket, due)
        else:
            engine = artifacts["homepage"]
            reorder = engine.reorder.recommend(case["pharmacy"], engine.ctx.reference_date, live=False)
            due = {row["generic_id"] for row in reorder}
            candidates = engine.regular_candidates(case["pharmacy"], due)
        prepared.append({**case, "engine": engine, "candidates": candidates,
                         "reorder_generics": [row["generic_id"] for row in reorder]})
    return prepared


# Return the displayed product IDs of a prepared case: reminders first, then regular.
def predict(case, top_n, regular_generics=None):
    engine = case["engine"]
    ranker = engine.ctx.product_graph_ranker
    if regular_generics is None:
        regular_generics = [row["generic_id"] for row in
                            engine.rank_regular(case["pharmacy"], case["candidates"], top_n)]
    products = []
    for generic in case["reorder_generics"]:
        product = ranker.select_usual_product(case["pharmacy"], generic)
        if product is not None:
            products.append(product["selected_product_id"])
    for generic in regular_generics:
        product = ranker.select_product(case["pharmacy"], generic)
        if product is not None:
            products.append(product["selected_product_id"])
    return products


# Average the ranking metrics of prepared cases under the engines' current weights.
def score_cases(cases, top_n, regular_generics=None):
    return mean_metrics([
        ranking_metrics(predict(case, top_n, None if regular_generics is None
                                else regular_generics[i]), case["targets"], top_n)
        for i, case in enumerate(cases)
    ])


# Try every weight combination on the validation cases and keep the best NDCG;
# the current weights win ties, so they only change for a real improvement.
def search(set_weights, current, step, objective):
    best, best_score = dict(current), objective(current)
    trials = 1
    for weights in simplex_grid(list(current), step):
        trials += 1
        score = objective(weights)
        if score > best_score + 1e-12:
            best, best_score = weights, score
    set_weights(best)
    return best, trials


# Tune the cross-selling, homepage and product selection weights on validation
# pharmacies and report current against tuned metrics on separate test pharmacies.
def tune_weights(artifacts, top_n=10, max_cases=None, step=0.1, seed=42):
    if top_n <= 0:
        raise ValueError("top_n must be positive.")
    cases, _ = holdout_cases(artifacts, max_cases, seed)
    validation, test = split_by_pharmacy(prepare_cases(artifacts, cases), seed)
    if not validation or not test:
        raise ValueError("Tuning needs held-out cases from at least two pharmacies.")
    engines = {"cross_selling": artifacts["recommender"], "homepage": artifacts["homepage"]}
    ranker = artifacts["recommender"].ctx.product_graph_ranker
    original = {**{task: dict(engine.weights) for task, engine in engines.items()},
                "product": dict(ranker.weights)}

    # Evaluate the given prepared cases per task with the engines' current weights.
    def per_task(prepared, regular_generics=None):
        result = {}
        for task in engines:
            index = [i for i, case in enumerate(prepared) if case["task"] == task]
            subset = [prepared[i] for i in index]
            generics = None if regular_generics is None else [regular_generics[i] for i in index]
            result[task] = score_cases(subset, top_n, generics)
        return result

    before = {"validation": per_task(validation), "test": per_task(test)}
    tuned, trials = {}, {}
    try:
        # 1) Each engine's blend, with the current product selection weights.
        for task, engine in engines.items():
            subset = [case for case in validation if case["task"] == task]

            # Score one blend on this task's validation cases.
            def objective(weights, engine=engine, subset=subset):
                engine.weights = dict(weights)
                return score_cases(subset, top_n)["ndcg_at_k"]

            tuned[task], trials[task] = search(
                lambda w, engine=engine: setattr(engine, "weights", dict(w)),
                original[task], step, objective)

        # 2) Product selection inside each generic, shared by both engines. The
        # generic ranking does not depend on these weights, so it is fixed first.
        generics = [[row["generic_id"] for row in
                     case["engine"].rank_regular(case["pharmacy"], case["candidates"], top_n)]
                    for case in validation]

        # Score product weights by the mean NDCG of both tasks on validation cases.
        def product_objective(weights):
            ranker.weights = dict(weights)
            scores = per_task(validation, generics)
            return sum(s["ndcg_at_k"] for s in scores.values()) / len(scores)

        tuned["product"], trials["product"] = search(
            lambda w: setattr(ranker, "weights", dict(w)),
            original["product"], step, product_objective)

        after = {"validation": per_task(validation), "test": per_task(test)}
    finally:
        for task, engine in engines.items():
            engine.weights = original[task]
        ranker.weights = original["product"]

    rows = []
    for split in ("validation", "test"):
        for task in engines:
            for label, metrics in (("current", before[split][task]), ("tuned", after[split][task])):
                rows.append({"split": split, "task": task, "weights": label,
                             "cases": sum(c["task"] == task for c in
                                          (validation if split == "validation" else test)),
                             **metrics})
    return {"weights": tuned, "original": original, "trials": trials,
            "metrics": pd.DataFrame(rows)}


# Format tuned weights as lines to paste into src/config.py.
def config_lines(weights):
    return [f"{CONFIG_NAMES[group][name]} = {value:g}"
            for group, values in weights.items() for name, value in values.items()]


if __name__ == "__main__":
    import argparse
    from pipeline import build_pipeline

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-cases", type=int, default=1000,
                        help="Seeded sample size per task, split into validation and test pharmacies.")
    parser.add_argument("--top-n", type=int, default=10)
    parser.add_argument("--step", type=float, default=0.1,
                        help="Grid step of the weights; smaller is finer but slower.")
    args = parser.parse_args()
    artifacts = build_pipeline(verbose=False, holdout=True)
    result = tune_weights(artifacts, args.top_n, args.max_cases, args.step)
    print(result["metrics"].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print("\nCombinations tried:", result["trials"])
    print("\nSuggested settings for src/config.py:")
    print("\n".join(config_lines(result["weights"])))
