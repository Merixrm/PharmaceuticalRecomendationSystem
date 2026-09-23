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


# Evaluate a frozen model on masked future baskets and each pharmacy's first future invoice.
def evaluate_holdout(artifacts, top_n=10, max_cases=None, seed=42):
    if top_n <= 0 or (max_cases is not None and max_cases <= 0):
        raise ValueError("top_n and max_cases must be positive.")
    test = artifacts["test_data"]
    invoices = test.groupby("SalesOrders_ID").agg(
        pharmacy=("MainAccount_ID", "first"),
        date=("CreateDate", "min"),
        products=("ProductMain_ID", lambda s: sorted(set(s))),
    ).sort_values("date", kind="stable")
    eligible_cross = invoices[invoices["products"].map(len).ge(2)]
    eligible_home = invoices.drop_duplicates("pharmacy")
    rng = random.Random(seed)
    rows = []
    summaries = []
    known = set(artifacts["product_to_generic"])
    for task, cases in (("cross_selling", eligible_cross), ("homepage", eligible_home)):
        eligible_count = len(cases)
        if max_cases is not None and len(cases) > max_cases:
            cases = cases.sample(n=max_cases, random_state=seed).sort_values("date", kind="stable")
        for invoice_id, case in cases.iterrows():
            products = list(case["products"])
            if task == "cross_selling":
                rng.shuffle(products)
                split = max(1, len(products) // 2)
                visible, targets = products[:split], products[split:]
                recommendations = artifacts["recommender"].cross_selling_recommend_products(
                    case["pharmacy"], visible, top_n, as_of_date=case["date"])
            else:
                targets = products
                recommendations = artifacts["homepage"].homepage_recommend_products(
                    case["pharmacy"], top_n, as_of_date=artifacts["homepage"].ctx.reference_date)
            # Fixed-K metrics cover the first K displayed entries; reminders may exceed K.
            predicted = [r["selected_product_id"] for r in recommendations]
            due_count = sum(r["recommendation_type"] == "reorder" for r in recommendations)
            rows.append({"task": task, "invoice_id": invoice_id,
                         "target_count": len(targets),
                         "unknown_target_count": len(set(targets) - known),
                         "recommendation_count": len(predicted),
                         "reorder_count": due_count,
                         **ranking_metrics(predicted, targets, top_n)})
        task_rows = [r for r in rows if r["task"] == task]
        metrics = {key: float(np.mean([r[key] for r in task_rows])) if task_rows else float("nan")
                   for key in ("precision_at_k", "recall_at_k", "hit_rate_at_k", "ndcg_at_k")}
        summaries.append({"task": task, "k": top_n, "eligible_cases": eligible_count,
                          "evaluated_cases": len(task_rows),
                          "skipped_singletons": len(invoices) - len(eligible_cross) if task == "cross_selling" else 0,
                          "displayed_reorders": sum(r["reorder_count"] for r in task_rows),
                          "unknown_targets": sum(r["unknown_target_count"] for r in task_rows),
                          **metrics})
    return {"summary": pd.DataFrame(summaries), "cases": pd.DataFrame(rows)}


if __name__ == "__main__":
    import argparse
    from pipeline import build_pipeline

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-cases", type=int, default=None,
                        help="Seeded sample size per task; omitted means all eligible cases.")
    parser.add_argument("--top-n", type=int, default=10)
    args = parser.parse_args()
    artifacts = build_pipeline(verbose=False)
    print(evaluate_holdout(artifacts, args.top_n, args.max_cases)["summary"].to_string(index=False))
