"""Measure the engine on future invoices it has not seen (a time hold-out).

The engine is trained on the invoices before the cutoff (TEMPORAL_SPLIT_RATIO
of the date range) and judged on the later ones, against simple reference
lists built from the same training data:

- suggestions: each sampled pharmacy's first later invoice against its
  homepage suggestions (without its cyclic products, as on the website),
  against the most popular products ("popular") and the most popular
  products without the pharmacy's cyclic ones ("popular_no_cyclic");
- basket: half of a later invoice as the basket and the rest as targets,
  against the most popular products not in the basket;
- reorders: the share of the reorder page's products (reminders and those
  coming up) bought within window_days of the cutoff;
- system: the share of the suggestion cases where the reorder page or the
  suggestions held a product of the invoice.

Every metric has a "_ci" column, the half-width of its 95% interval, and
"model minus reference" rows give paired differences: "better" is true only
when the whole interval is above 0.

Run from the project root:
    ./myenv/bin/python src/evaluation.py --max-cases 2000
"""

import random

import numpy as np
import pandas as pd

from config import REMINDER_MIN_PURCHASES

METRICS = ("precision_at_k", "recall_at_k", "hit_rate_at_k", "ndcg_at_k")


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


# Build seeded held-out cases from the test invoices: "basket" cases (an
# invoice of 2+ products split at random into a visible basket and targets)
# and "suggestions" cases (each pharmacy's first test invoice), at most
# max_cases of each.
def holdout_cases(test_data, max_cases=None, seed=42):
    if max_cases is not None and max_cases <= 0:
        raise ValueError("max_cases must be positive.")
    if test_data.empty:
        raise ValueError("No held-out invoices.")
    invoices = test_data.groupby("SalesOrders_ID").agg(
        pharmacy=("MainAccount_ID", "first"),
        date=("CreateDate", "min"),
        products=("ProductMain_ID", lambda s: sorted(set(s))),
    ).sort_values("date", kind="stable")
    rng = random.Random(seed)
    cases = []
    for task, task_cases in (("basket", invoices[invoices["products"].map(len).ge(2)]),
                             ("suggestions", invoices.drop_duplicates("pharmacy"))):
        if max_cases is not None and len(task_cases) > max_cases:
            task_cases = task_cases.sample(n=max_cases, random_state=seed).sort_values("date", kind="stable")
        for invoice_id, case in task_cases.iterrows():
            products = list(case["products"])
            if task == "basket":
                rng.shuffle(products)
                split = max(1, len(products) // 2)
                visible, targets = products[:split], products[split:]
            else:
                visible, targets = [], products
            cases.append({"task": task, "invoice_id": invoice_id, "pharmacy": case["pharmacy"],
                          "date": case["date"], "visible": visible, "targets": targets})
    return cases


# Return the allowed products in the most training invoices, most first.
def popular_products(train_data, allowed=None):
    lines = train_data.drop_duplicates(["SalesOrders_ID", "ProductMain_ID"])
    if allowed is not None:
        lines = lines[lines["ProductMain_ID"].isin(allowed)]
    counts = lines.groupby("ProductMain_ID").size().reset_index(name="n")
    return counts.sort_values(["n", "ProductMain_ID"], ascending=[False, True])["ProductMain_ID"].tolist()


# Return the products a pharmacy buys on a cycle (REMINDER_MIN_PURCHASES
# purchase days), as the engine sees them.
def cyclic_products(engine, pharmacy_id):
    start, end = engine.by_pharmacy.get(pharmacy_id, (0, 0))
    own = engine.features.iloc[start:end]
    return set(own.index.get_level_values("ProductMain_ID")[own["days"].to_numpy() >= REMINDER_MIN_PURCHASES])


# Return the engine's reorder page at its reference date: reminders, then the
# products coming up.
def reorder_page(engine, pharmacy_id):
    reminders = engine.reminders(pharmacy_id, as_of=engine.reference_date)
    upcoming = engine.upcoming(pharmacy_id, as_of=engine.reference_date,
                               exclude=[r["product_id"] for r in reminders])
    return reminders + upcoming


# Summarize case rows per method, and the paired difference of the model
# against each reference method.
def _tables(rows, model, references):
    summary = pd.DataFrame([{"method": method, "cases": len(rows[method]), **metric_summary(rows[method])}
                            for method in [model] + references])
    differences = []
    for method in references:
        row = {"model minus": method}
        for key in ("hit_rate_at_k", "ndcg_at_k"):
            diff, ci = mean_ci([a[key] - b[key] for a, b in zip(rows[model], rows[method])])
            row.update({f"{key}_diff": diff, f"{key}_diff_ci": ci,
                        f"{key}_better": bool(diff - ci > 0) if ci == ci else False})
        differences.append(row)
    return summary, pd.DataFrame(differences)


# Evaluate a ProductEngine trained on train_data on the later test_data.
# Returns DataFrames: "suggestions", "suggestions_vs", "basket", "basket_vs"
# and "reorders" (with the whole system's share in "system").
def evaluate(engine, train_data, test_data, top_n=10, max_cases=None, window_days=30, seed=42):
    reference = engine.reference_date
    popular = popular_products(train_data, engine.allowed)
    cases = holdout_cases(test_data, max_cases, seed)
    suggestions = {"model": [], "popular": [], "popular_no_cyclic": []}
    basket = {"model": [], "popular": []}
    system = []
    for case in cases:
        pharmacy, targets = case["pharmacy"], case["targets"]
        if case["task"] == "basket":
            rows = engine.cross_sell(pharmacy, case["visible"], top_n, as_of=reference)
            seen = set(case["visible"])
            basket["model"].append(ranking_metrics([r["product_id"] for r in rows], targets, top_n))
            basket["popular"].append(ranking_metrics([p for p in popular if p not in seen][:top_n],
                                                     targets, top_n))
            continue
        page = [r["product_id"] for r in reorder_page(engine, pharmacy)]
        rows = engine.homepage(pharmacy, top_n, exclude=page, as_of=reference, without_cycle=True)
        shown = [r["product_id"] for r in rows]
        cyclic = cyclic_products(engine, pharmacy)
        suggestions["model"].append(ranking_metrics(shown, targets, top_n))
        suggestions["popular"].append(ranking_metrics(popular[:top_n], targets, top_n))
        suggestions["popular_no_cyclic"].append(ranking_metrics(
            [p for p in popular if p not in cyclic][:top_n], targets, top_n))
        system.append(bool(set(targets) & (set(page) | set(shown))))

    window = test_data[(test_data["CreateDate"] > reference)
                       & (test_data["CreateDate"] <= reference + pd.Timedelta(days=window_days))]
    bought = window.groupby("MainAccount_ID")["ProductMain_ID"].agg(set).to_dict()
    pharmacies = sorted(engine.by_pharmacy)
    if max_cases is not None and len(pharmacies) > max_cases:
        pharmacies = sorted(random.Random(seed).sample(pharmacies, max_cases))
    hits, listed = [], 0
    for pharmacy in pharmacies:
        page = reorder_page(engine, pharmacy)
        listed += bool(page)
        hits += [r["product_id"] in bought.get(pharmacy, ()) for r in page]
    share, ci = mean_ci(hits)
    system_share, system_ci = mean_ci(system)
    result = {}
    result["suggestions"], result["suggestions_vs"] = _tables(suggestions, "model", ["popular", "popular_no_cyclic"])
    result["basket"], result["basket_vs"] = _tables(basket, "model", ["popular"])
    result["reorders"] = pd.DataFrame([{
        "pharmacies": len(pharmacies), "with_reorders": listed, "products": len(hits),
        "bought_within_window": share, "bought_within_window_ci": ci, "window_days": window_days,
        "window_complete": bool(test_data["CreateDate"].max() >= reference + pd.Timedelta(days=window_days)),
        "system": system_share, "system_ci": system_ci}])
    return result


if __name__ == "__main__":
    import argparse
    import contextlib
    import io

    from data_preparation import load_and_merge, temporal_split
    from data_source import load_data
    from engine import ProductEngine
    from geospatial import build_neighbor_dict, build_pharmacy_locations
    from products import load_blocked_products

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--max-cases", type=int, default=None,
                        help="Seeded sample size per task (and of pharmacies for the reorder page); "
                             "omitted means all.")
    parser.add_argument("--top-n", type=int, default=10)
    parser.add_argument("--window", type=int, default=30,
                        help="Days after the cutoff in which a reorder product must be bought.")
    args = parser.parse_args()
    source = load_data()
    with contextlib.redirect_stdout(io.StringIO()):
        customers, _, _, merged = load_and_merge(source.customers, source.sales)
        train, test, _ = temporal_split(merged)
        neighbors = build_neighbor_dict(build_pharmacy_locations(customers))
    allowed = set(merged["ProductMain_ID"].unique()) - load_blocked_products(source.products)
    del source
    del merged
    engine = ProductEngine(train, neighbors, allowed)
    result = evaluate(engine, train, test, args.top_n, args.max_cases, args.window)
    with pd.option_context("display.width", 200, "display.precision", 4):
        for name, table in result.items():
            print(f"\n{name}\n{table.to_string(index=False)}")
