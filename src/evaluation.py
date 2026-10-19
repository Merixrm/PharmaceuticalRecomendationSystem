"""Explain recommendation sources and measure accuracy on future invoices."""

import random

import numpy as np
import pandas as pd


# Build a consistently shaped explanation table, including when no results exist.
def _source_table(recommendations, score_column, reason):
    rows = [{"Consequent": generic, score_column: score, "Reason": reason}
            for generic, score in recommendations]
    return pd.DataFrame(rows, columns=["Consequent", score_column, "Reason"])


# Explain returned global generics using their strongest matching rules.
def evaluate_global(recommender, pharmacy_id, current_basket, top_n=5):
    recommendations = recommender.global_recommend_products(current_basket, top_n)
    best_rules = {}
    for rule in recommender._iter_applicable_rules(current_basket):
        for generic in rule["consequents"]:
            previous = best_rules.get(generic)
            if previous is None or recommender._global_score(rule) > recommender._global_score(previous):
                best_rules[generic] = rule
    rows = []
    for generic, score in recommendations:
        rule = best_rules[generic]
        rows.append({"Consequent": generic, "Antecedent": sorted(rule["antecedents"]),
                     "Support": rule["support"], "Confidence": rule["confidence"],
                     "Lift": rule["lift"], "globalScore": score,
                     "Reason": "قوی‌ترین قانون مرتبط"})
    columns = ["Consequent", "Antecedent", "Support", "Confidence", "Lift", "globalScore", "Reason"]
    return recommendations, pd.DataFrame(rows, columns=columns)


# Explain top generic recommendations from the pharmacy's purchase history.
def evaluate_self(recommender, pharmacy_id, current_basket, top_n=5):
    recommendations = recommender.self_recommend_products(pharmacy_id, current_basket, top_n)
    return recommendations, _source_table(recommendations, "Selfscore", "سابقه خرید خود داروخانه")


# Explain top generic recommendations from nearby pharmacies' histories.
def evaluate_neighbor(recommender, pharmacy_id, current_basket, top_n=5):
    recommendations = recommender.neighbor_recommend_products(pharmacy_id, current_basket, top_n)
    return recommendations, _source_table(recommendations, "NeighborScore", "سابقه خرید همسایه‌ها")


# Show the ranked generic scores of each homepage source separately.
def evaluate_homepage(homepage, pharmacy_id, top_n=10):
    tables = {}
    for name, scores in zip(("self", "neighbor", "global"), homepage.source_scores(pharmacy_id)):
        ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:max(0, top_n)]
        df = pd.DataFrame(ranked, columns=["Generic_ID", "Score"])
        df.insert(0, "Rank", range(1, len(df) + 1))
        tables[name] = df
    return tables


# Compute product-level Precision, Recall, Hit Rate and NDCG at K; precision uses K slots.
def ranking_metrics(predicted, relevant, k):
    if k <= 0:
        raise ValueError("k must be positive.")
    predicted = list(dict.fromkeys(predicted))[:k]
    relevant = set(relevant)
    hits = [int(product in relevant) for product in predicted]
    dcg = sum(hit / np.log2(rank + 2) for rank, hit in enumerate(hits))
    ideal = sum(1 / np.log2(rank + 2) for rank in range(min(k, len(relevant))))
    return {"precision_at_k": sum(hits) / k,
            "recall_at_k": sum(hits) / len(relevant) if relevant else 0.0,
            "hit_rate_at_k": float(any(hits)),
            "ndcg_at_k": dcg / ideal if ideal else 0.0}


# Build seeded held-out cases: masked future baskets and each pharmacy's first future invoice.
def holdout_cases(artifacts, max_cases=None, seed=42):
    if max_cases is not None and max_cases <= 0:
        raise ValueError("max_cases must be positive.")
    test = artifacts["test_data"]
    if test.empty:
        raise ValueError("No held-out invoices; build the pipeline with holdout=True.")
    invoices = test.groupby("SalesOrders_ID").agg(
        pharmacy=("MainAccount_ID", "first"),
        date=("CreateDate", "min"),
        products=("ProductMain_ID", lambda s: sorted(set(s))),
    ).sort_values("date", kind="stable")
    eligible_cross = invoices[invoices["products"].map(len).ge(2)]
    eligible_home = invoices.drop_duplicates("pharmacy")
    rng = random.Random(seed)
    cases = []
    eligible = {}
    for task, task_cases in (("cross_selling", eligible_cross), ("homepage", eligible_home)):
        eligible[task] = len(task_cases)
        if max_cases is not None and len(task_cases) > max_cases:
            task_cases = task_cases.sample(n=max_cases, random_state=seed).sort_values("date", kind="stable")
        for invoice_id, case in task_cases.iterrows():
            products = list(case["products"])
            if task == "cross_selling":
                rng.shuffle(products)
                split = max(1, len(products) // 2)
                visible, targets = products[:split], products[split:]
            else:
                visible, targets = [], products
            cases.append({"task": task, "invoice_id": invoice_id, "pharmacy": case["pharmacy"],
                          "date": case["date"], "visible": visible, "targets": targets})
    return cases, {"eligible": eligible,
                   "skipped_singletons": len(invoices) - len(eligible_cross)}


# Return a case's displayed recommendations: cross-selling at the invoice date,
# homepage at the training reference date (the model frozen at the end of training).
def recommend_case(artifacts, case, top_n):
    if case["task"] == "cross_selling":
        return artifacts["recommender"].cross_selling_recommend_products(
            case["pharmacy"], case["visible"], top_n, as_of_date=case["date"])
    return artifacts["homepage"].homepage_recommend_products(
        case["pharmacy"], top_n, as_of_date=artifacts["homepage"].ctx.reference_date)


METRICS = ("precision_at_k", "recall_at_k", "hit_rate_at_k", "ndcg_at_k")
BASELINES = ("global_popular", "pharmacy_top")


# Average the ranking metrics of a set of case result rows.
def mean_metrics(rows):
    return {key: float(np.mean([r[key] for r in rows])) if rows else float("nan")
            for key in METRICS}


# Return the mean of the values and the half-width of its 95% confidence
# interval (normal approximation; NaN when it can't be estimated).
def mean_ci(values):
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return float("nan"), float("nan")
    if len(values) < 2:
        return float(values.mean()), float("nan")
    return float(values.mean()), float(1.96 * values.std(ddof=1) / np.sqrt(len(values)))


# Average the ranking metrics of case rows, each with its 95% interval as "<metric>_ci".
def metric_summary(rows):
    summary = {}
    for key in METRICS:
        summary[key], summary[f"{key}_ci"] = mean_ci([r[key] for r in rows])
    return summary


# Simple reference recommenders built from the same training data as the model,
# limited to the products the model may recommend:
#   global_popular - the products in the most training invoices;
#   pharmacy_top   - the pharmacy's own most-bought products, then global_popular.
# A model that can't beat them adds nothing over a static list.
class Baselines:
    # Count training invoices per product, overall and per pharmacy.
    def __init__(self, ctx):
        allowed = {p for products in ctx.product_graph_ranker.generic_to_products.values()
                   for p in products}
        lines = ctx.train_data.drop_duplicates(["SalesOrders_ID", "ProductMain_ID"])
        lines = lines[lines["ProductMain_ID"].isin(allowed)]
        overall = lines.groupby("ProductMain_ID").size().reset_index(name="n")
        self.popular = overall.sort_values(["n", "ProductMain_ID"], ascending=[False, True])[
            "ProductMain_ID"].tolist()
        own = lines.groupby(["MainAccount_ID", "ProductMain_ID"]).size().reset_index(name="n")
        own = own.sort_values(["MainAccount_ID", "n", "ProductMain_ID"], ascending=[True, False, True])
        self.by_pharmacy = own.groupby("MainAccount_ID")["ProductMain_ID"].agg(list).to_dict()

    # Return up to k products of a baseline that are not already in the basket.
    def recommend(self, method, pharmacy, visible, k):
        ranked = self.popular
        if method == "pharmacy_top":
            ranked = self.by_pharmacy.get(pharmacy, []) + self.popular
        seen, result = set(visible), []
        for product in ranked:
            if len(result) >= k:
                break
            if product not in seen:
                seen.add(product)
                result.append(product)
        return result


# Compare the model with each baseline on the same cases: the mean per-case
# difference (model minus baseline) of hit rate and NDCG with its 95% interval.
# An interval that includes 0 means no measurable difference.
def compare(model_rows, baseline_rows):
    rows = []
    for task in ("cross_selling", "homepage"):
        model = [r for r in model_rows if r["task"] == task]
        for method in BASELINES:
            base = {r["invoice_id"]: r for r in baseline_rows
                    if r["task"] == task and r["method"] == method}
            row = {"task": task, "baseline": method, "cases": len(model)}
            for key in ("hit_rate_at_k", "ndcg_at_k"):
                diff, ci = mean_ci([r[key] - base[r["invoice_id"]][key] for r in model])
                row.update({f"{key}_diff": diff, f"{key}_diff_ci": ci,
                            f"{key}_better": bool(diff - ci > 0) if ci == ci else False})
            rows.append(row)
    return pd.DataFrame(rows)


# Evaluate a frozen model on masked future baskets and each pharmacy's first
# future invoice. "summary" holds the model's metrics with 95% intervals;
# with baselines=True, "baselines" holds the same metrics for the baselines on
# the same cases and "comparison" the paired model-minus-baseline differences.
def evaluate_holdout(artifacts, top_n=10, max_cases=None, seed=42, baselines=True):
    if top_n <= 0 or (max_cases is not None and max_cases <= 0):
        raise ValueError("top_n and max_cases must be positive.")
    cases, info = holdout_cases(artifacts, max_cases, seed)
    known = set(artifacts["product_to_generic"])
    reference = Baselines(artifacts["recommender"].ctx) if baselines else None
    rows, baseline_rows = [], []
    for case in cases:
        if reference is not None:
            for method in BASELINES:
                predicted = reference.recommend(method, case["pharmacy"], case["visible"], top_n)
                baseline_rows.append({"task": case["task"], "method": method,
                                      "invoice_id": case["invoice_id"],
                                      **ranking_metrics(predicted, case["targets"], top_n)})
        recommendations = recommend_case(artifacts, case, top_n)
        # Fixed-K metrics cover the first K displayed entries; reminders may exceed K.
        predicted = [r["selected_product_id"] for r in recommendations]
        rows.append({"task": case["task"], "invoice_id": case["invoice_id"],
                     "target_count": len(case["targets"]),
                     "unknown_target_count": len(set(case["targets"]) - known),
                     "recommendation_count": len(predicted),
                     "reorder_count": sum(r["recommendation_type"] == "reorder" for r in recommendations),
                     **ranking_metrics(predicted, case["targets"], top_n)})
    summaries = []
    for task in ("cross_selling", "homepage"):
        task_rows = [r for r in rows if r["task"] == task]
        summaries.append({"task": task, "k": top_n, "eligible_cases": info["eligible"][task],
                          "evaluated_cases": len(task_rows),
                          "skipped_singletons": info["skipped_singletons"] if task == "cross_selling" else 0,
                          "displayed_reorders": sum(r["reorder_count"] for r in task_rows),
                          "unknown_targets": sum(r["unknown_target_count"] for r in task_rows),
                          **metric_summary(task_rows)})
    result = {"summary": pd.DataFrame(summaries), "cases": pd.DataFrame(rows)}
    if reference is not None:
        result["baselines"] = pd.DataFrame([
            {"task": task, "method": method, "evaluated_cases": len(subset),
             **metric_summary(subset)}
            for task in ("cross_selling", "homepage") for method in BASELINES
            for subset in [[r for r in baseline_rows if r["task"] == task and r["method"] == method]]])
        result["comparison"] = compare(rows, baseline_rows)
    return result


# Measure the reorder reminders shown at the end of training: the share that is
# followed by a purchase of the generic within window_days. The baseline gives
# each pharmacy the same number of its own most-bought generics instead, so it
# shows whether the reminder timing adds anything. Seeded sample of pharmacies.
def evaluate_reorders(artifacts, max_pharmacies=None, window_days=30, seed=42):
    recommender = artifacts["recommender"]
    ctx = recommender.ctx
    start = pd.Timestamp(ctx.reference_date)
    end = start + pd.Timedelta(days=window_days)
    test = artifacts["test_data"]
    window = test[(test["CreateDate"] > start) & (test["CreateDate"] <= end)]
    bought = (window.assign(Generic_ID=window["ProductMain_ID"].map(artifacts["product_to_generic"]))
              .groupby("MainAccount_ID")["Generic_ID"].agg(set).to_dict())
    favorites = {}
    for (pharmacy, generic), count in ctx.pharmacy_product_frequency.items():
        favorites.setdefault(pharmacy, []).append((-count, str(generic), generic))
    pharmacies = sorted(ctx.pharmacy_history)
    if max_pharmacies is not None and len(pharmacies) > max_pharmacies:
        pharmacies = sorted(random.Random(seed).sample(pharmacies, max_pharmacies))
    hits = {"model": [], "pharmacy_top": []}
    with_reminders = 0
    for pharmacy in pharmacies:
        reminders = [r["generic_id"] for r in recommender.reorder.recommend(pharmacy, start, live=False)]
        if not reminders:
            continue
        with_reminders += 1
        top = [g for *_, g in sorted(favorites.get(pharmacy, []))[:len(reminders)]]
        later = bought.get(pharmacy, set())
        hits["model"] += [g in later for g in reminders]
        hits["pharmacy_top"] += [g in later for g in top]
    rows = []
    for method, values in hits.items():
        share, ci = mean_ci(values)
        rows.append({"method": method, "pharmacies": with_reminders, "reminders": len(values),
                     "bought_within_window": share, "bought_within_window_ci": ci,
                     "window_days": window_days,
                     "window_complete": bool(not test.empty and test["CreateDate"].max() >= end)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import argparse
    from pipeline import build_pipeline

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-cases", type=int, default=None,
                        help="Seeded sample size per task (and pharmacies for reminders); "
                             "omitted means all eligible cases.")
    parser.add_argument("--top-n", type=int, default=10)
    parser.add_argument("--reorder-window", type=int, default=30,
                        help="Days after the cutoff in which a reminded generic must be bought.")
    args = parser.parse_args()
    artifacts = build_pipeline(verbose=False, holdout=True)
    result = evaluate_holdout(artifacts, args.top_n, args.max_cases)
    with pd.option_context("display.width", 200, "display.precision", 4):
        print("Model\n", result["summary"].to_string(index=False), sep="")
        print("\nBaselines\n", result["baselines"].to_string(index=False), sep="")
        print("\nModel minus baseline (better = whole 95% interval above 0)\n",
              result["comparison"].to_string(index=False), sep="")
        print(f"\nReorder reminders (bought within {args.reorder_window} days)\n",
              evaluate_reorders(artifacts, args.max_cases, args.reorder_window).to_string(index=False),
              sep="")
