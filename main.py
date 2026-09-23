"""Run the training pipeline and display sample recommendations."""

import random
import sys
from pathlib import Path

import pandas as pd

# Make the src/ modules importable regardless of the current working directory.
SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import config
from evaluation import (
    evaluate_global,
    evaluate_homepage,
    evaluate_neighbor,
    evaluate_self,
)
from pipeline import build_pipeline


# ======================================================================
# Pipeline
# ======================================================================

# Build the model once and run all recommendation demos.
def main():
    # Build all recommendation artifacts from the historical training split.
    artifacts = build_pipeline(verbose=True)

    recommender = artifacts["recommender"]
    homepage = artifacts["homepage"]
    train_data = artifacts["train_data"]
    neighbor_dict = artifacts["neighbor_dict"]

    # ==========================================================
    # Recommendation demos
    # ==========================================================
    demo_fp_growth(recommender)
    demo_global(recommender)
    demo_sample_test_cases(train_data, neighbor_dict)
    demo_neighbor(recommender)
    demo_self(recommender)
    demo_cross_selling(recommender)
    demo_homepage(homepage)


# ======================================================================
# Recommendation demos
# ======================================================================

# Print a heading to separate demo outputs.
def print_section(title):
    print("\n" + "=" * 90)
    print(title)
    print("=" * 90)


# Display recommendations from association rules alone.
def demo_fp_growth(recommender):
    print_section("Demo 1 - FP-Growth Based Recommendations (rules only)")
    recommendations = recommender.fp_growth_based_recommendations(
        config.DEMO_BASKET,
        top_n=10,
    )
    print(recommendations)


# Display global recommendations and their strongest matching rules.
def demo_global(recommender):
    print_section("Global Recommendations + Explanation")
    recommendations, explanation = evaluate_global(recommender, config.DEMO_PHARMACY_ID, config.DEMO_BASKET, top_n=5)
    print(explanation.to_string(index=False))
    return recommendations, explanation


# Print sample invoice baskets and the purchase histories of their neighbors.
def demo_sample_test_cases(train_data, neighbor_dict, num_cases=10):
    print_section("Demo 3 - Sample Test Cases (random train baskets)")

    sample_baskets = random.sample(
        list(train_data["SalesOrders_ID"].unique()),
        min(num_cases, train_data["SalesOrders_ID"].nunique()),
    )

    for i, basket_id in enumerate(sample_baskets, start=1):
        basket_df = train_data[train_data["SalesOrders_ID"] == basket_id]
        pharmacy_id = basket_df["MainAccount_ID"].iloc[0]
        pharmacy_products = sorted(basket_df["ProductMain_ID"].unique().tolist())
        neighbor_ids = neighbor_dict.get(pharmacy_id, [])
        neighbor_products = sorted(
            train_data.loc[
                train_data["MainAccount_ID"].isin(neighbor_ids),
                "ProductMain_ID",
            ].unique().tolist()
        )

        print("=" * 120)
        print(f"Test Case       : {i}")
        print(f"Basket ID       : {basket_id}")
        print(f"Pharmacy ID     : {pharmacy_id}")
        print(f"Neighbor IDs    : {neighbor_ids}")
        print()
        print(f"Pharmacy Products ({len(pharmacy_products)}):")
        print(pharmacy_products)
        print()
        print(f"Neighbor Products ({len(neighbor_products)}):")
        print(neighbor_products)
        print()


# Display recommendations based on nearby pharmacies' purchases.
def demo_neighbor(recommender):
    print_section("Neighbor Recommendations + Explanation")
    recommendations, explanation = evaluate_neighbor(recommender, config.DEMO_PHARMACY_ID, config.DEMO_BASKET, top_n=5)
    print(explanation.to_string(index=False))
    return recommendations, explanation


# Display recommendations based on the pharmacy's own purchases.
def demo_self(recommender):
    print_section("Self Recommendations + Explanation")
    recommendations, explanation = evaluate_self(recommender, config.DEMO_PHARMACY_ID, config.DEMO_BASKET, top_n=5)
    print(explanation.to_string(index=False))
    return recommendations, explanation


# Display mandatory reminders separately from the normal recommendation ranking.
def print_recommendation_sections(recommendations):
    for kind, title in (("reorder", "Due reorder reminders (all displayed)"),
                        ("regular", "Regular recommendations")):
        print(title)
        rows = [row for row in recommendations if row["recommendation_type"] == kind]
        print(pd.DataFrame(rows).to_string(index=False) if rows else "No items.")


# Display combined basket recommendations with selected products and scores.
def demo_cross_selling(recommender):
    print_section("Demo 6 - Cross-Selling (Mandatory Reorders + Regular Suggestions)")
    recommendations = recommender.cross_selling_recommend_products(
        pharmacy_id=config.DEMO_PHARMACY_ID,
        current_basket=config.DEMO_BASKET,
        top_n=10,
    )

    print_recommendation_sections(recommendations)


# Display final homepage recommendations and individual source scores.
def demo_homepage(homepage):
    print_section("Demo 7 - Homepage Recommendations")
    recommendations = homepage.homepage_recommend_products(
        pharmacy_id=config.DEMO_PHARMACY_ID,
        top_n=10,
    )
    print_recommendation_sections(recommendations)
    print()

    print("Homepage Evaluation - each source separately:")
    homepage_eval = evaluate_homepage(
        homepage,
        pharmacy_id=config.DEMO_PHARMACY_ID,
        top_n=10,
    )
    for source, df in homepage_eval.items():
        print(f"\n--- {source} source ---")
        print(df.to_string(index=False))


if __name__ == "__main__":
    main()
