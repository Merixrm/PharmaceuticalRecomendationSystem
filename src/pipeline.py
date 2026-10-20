"""Store shared model artifacts and assemble the training pipeline."""

from dataclasses import dataclass, field
import gc
from typing import Optional

import numpy as np
import pandas as pd

from association_rules import (
    build_rule_lookup,
    build_transaction_matrix,
    generate_rules,
    mine_frequent_itemsets,
    print_transaction_preview,
)
from config import CUSTOMERS_CSV, GENERIC_MAPPING_PATH, PRODUCTS_CSV, SALES_CSV, USE_PURCHASE_MODEL
from cross_selling import CrossSellingRecommender
from data_preparation import (
    build_baskets,
    temporal_split,
    load_and_merge,
    plot_long_tail,
    plot_product_sales_distribution,
    print_basket_size_stats,
    print_customer_product_sparsity,
    print_invoice_counts_per_customer,
    print_invoice_item_distribution,
    print_invoice_product_sparsity,
    print_long_tail_analysis,
    print_products_per_customer,
    print_raw_overview,
    print_top_selling_products,
)
from geospatial import (
    build_neighbor_df,
    build_neighbor_dict,
    build_pharmacy_locations,
    print_geospatial_summary,
    print_neighbor_example,
    print_neighbor_summary,
)
from homepage import HomepageRecommender
from products import (
    build_generic_mapping,
    load_blocked_products,
    ProductGraphRanker,
    recommendable_groups,
)
from cooccurrence import CooccurrenceIndex
from purchase_model import PurchaseModel, PurchaseScores
from temporal import build_reorder_stats, LiveReorderHistory


# Hold the shared data, training statistics and product resolver.
@dataclass
class RecommenderContext:

    # data
    train_data: pd.DataFrame          # train invoices
    merged_data: pd.DataFrame         # full cleaned data

    # neighbours
    neighbor_dict: dict

    # association rules
    rules_list: list                  # rules as dict records
    rules_by_product: dict            # product -> set of rule indices
    max_rule_score: float

    # purchase history / frequencies
    pharmacy_history: dict            # pharmacy -> set of bought products
    product_frequency: dict           # product -> global purchase count (train)
    max_product_frequency: int
    pharmacy_product_frequency: dict  # (pharmacy, product) -> count (train)
    pharmacy_max_frequency: dict      # pharmacy -> count of its top product (train)

    # temporal / reorder
    reorder_stats: dict = field(default_factory=dict)
    reference_date: Optional[pd.Timestamp] = None
    live_reorder_history: object = None  # Current CSV cache, separate from training statistics.

    # generic-level recommendation and product resolution
    product_to_generic: dict = field(default_factory=dict)
    generic_to_products: dict = field(default_factory=dict)
    product_graph_ranker: object = None

    # purchase model predictions (purchase_model.PurchaseScores) at the
    # reference date, or None to use the history-based engines
    purchase_scores: object = None
    # generic co-purchase counts (cooccurrence.CooccurrenceIndex) that score
    # basket additions together with the purchase model
    cooccurrence: object = None


# Bundle training statistics and model components into a shared context.
def build_context(
    merged_data,
    train_data,
    neighbor_dict,
    rules,
    rules_list,
    rules_by_product,
    reorder_stats=None,
    reference_date=None,
    product_to_generic=None,
    generic_to_products=None,
    product_graph_ranker=None,
):
    purchases = train_data.drop_duplicates(["SalesOrders_ID", "MainAccount_ID", "Generic_ID"])
    product_frequency = purchases["Generic_ID"].value_counts().to_dict()

    return RecommenderContext(
        train_data=train_data,
        merged_data=merged_data,
        neighbor_dict=neighbor_dict,
        rules_list=rules_list,
        rules_by_product=rules_by_product,
        max_rule_score=float((rules["confidence"] * np.log1p(rules["lift"])).max()) if not rules.empty else 1.0,
        pharmacy_history=(
            train_data.groupby("MainAccount_ID")["Generic_ID"].apply(set).to_dict()
        ),
        product_frequency=product_frequency,
        max_product_frequency=max(product_frequency.values(), default=1),
        pharmacy_product_frequency=(
            purchases.groupby(["MainAccount_ID", "Generic_ID"]).size().to_dict()
        ),
        pharmacy_max_frequency=(
            purchases.groupby("MainAccount_ID")["Generic_ID"]
            .value_counts()
            .groupby(level=0)
            .max()
            .to_dict()
        ),
        reorder_stats=reorder_stats if reorder_stats is not None else {},
        reference_date=reference_date,
        product_to_generic=product_to_generic or {},
        generic_to_products=generic_to_products or {},
        product_graph_ranker=product_graph_ranker,
    )


# Clean the data and fit rules and recommendation components. By default the
# model is fitted on all invoices (for serving); holdout=True fits it on the
# earlier invoices only and keeps the later ones as test_data for evaluation.
def build_pipeline(verbose=True, *, holdout=False, customers_path=CUSTOMERS_CSV,
                   sales_path=SALES_CSV, mapping_path=GENERIC_MAPPING_PATH,
                   products_path=PRODUCTS_CSV):
    # ==========================================================
    # 1) Load and merge the raw data
    # ==========================================================
    customers, sales, sales_clean, merged_data = load_and_merge(customers_path, sales_path)
    if verbose:
        print_raw_overview(customers, sales, sales_clean, merged_data)

    # ==========================================================
    # 2) Split before constructing any learned artifacts (holdout mode only).
    # Keep single-item invoices and rare products: FP-Growth support handles
    # infrequent items.
    # ==========================================================
    if holdout:
        if verbose:
            print("\n" + "=" * 90)
            print("Temporal Train / Test Split")
            print("=" * 90)
        train_data, test_data, cutoff_date = temporal_split(merged_data)
    else:
        # Serving model: every invoice is training data and nothing is held out.
        train_data = merged_data.copy()
        test_data = merged_data.iloc[0:0].copy()
        cutoff_date = None
        if verbose:
            print(f"Training on all invoices: {train_data['SalesOrders_ID'].nunique():,}")
    product_to_generic, generic_to_products = build_generic_mapping(
        train_data["ProductMain_ID"].unique(), mapping_path=mapping_path
    )
    train_data["Generic_ID"] = train_data["ProductMain_ID"].map(product_to_generic)
    test_data["Generic_ID"] = test_data["ProductMain_ID"].map(product_to_generic)
    merged_data["Generic_ID"] = merged_data["ProductMain_ID"].map(product_to_generic)
    # Inactive or deleted products stay in the purchase history, but only the
    # remaining products of each generic can be selected and recommended.
    generic_to_products = recommendable_groups(
        generic_to_products, load_blocked_products(products_path))

    # ==========================================================
    # 3) EDA
    # ==========================================================
    if verbose:
        print("\n" + "=" * 90)
        print("EDA - Distribution Of Items Per Invoice")
        print("=" * 90)
        print_invoice_item_distribution(merged_data)

        print("\n" + "=" * 90)
        print("EDA - Distribution Of Invoices Per Pharmacy")
        print("=" * 90)
        print_invoice_counts_per_customer(merged_data)

        print("\n" + "=" * 90)
        print("EDA - Product Variety Per Pharmacy")
        print("=" * 90)
        print_products_per_customer(merged_data)

        product_counts = merged_data["ProductMain_ID"].value_counts()

        print("\n" + "=" * 90)
        print("EDA - Top Selling Products")
        print("=" * 90)
        print_top_selling_products(product_counts)

        print("\n" + "=" * 90)
        print("EDA - Customer-Product Sparsity")
        print("=" * 90)
        print_customer_product_sparsity(merged_data, product_counts)

        print("\n" + "=" * 90)
        print("EDA - Invoice-Product Sparsity")
        print("=" * 90)
        print_invoice_product_sparsity(merged_data)

        print("\n" + "=" * 90)
        print("EDA - Basket Size Stats")
        print("=" * 90)
        print_basket_size_stats(merged_data)

        print("\n" + "=" * 90)
        print("EDA - Distribution Of Products Sales Amount")
        print("=" * 90)
        plot_product_sales_distribution(product_counts)

        print("\n" + "=" * 90)
        print("EDA - Long Tail Analysis")
        print("=" * 90)
        cumulative_percent = print_long_tail_analysis(product_counts)
        plot_long_tail(cumulative_percent)

    # ==========================================================
    # 4) Geospatial: neighbours within 1 km
    # ==========================================================
    if verbose:
        print("\n" + "=" * 90)
        print("Geospatial - Pharmacy Locations")
        print("=" * 90)
        print_geospatial_summary(merged_data)

    pharmacy_locations = build_pharmacy_locations(customers)

    if verbose:
        print("\n" + "=" * 90)
        print("Geospatial - Neighbours Within 1 Km")
        print("=" * 90)
    neighbor_dict = build_neighbor_dict(pharmacy_locations)
    if verbose:
        print_neighbor_example(neighbor_dict)

    neighbor_df = build_neighbor_df(neighbor_dict)
    if verbose:
        print("\nNeighbour DataFrame head:\n", neighbor_df.head())

        print("\n" + "=" * 90)
        print("Geospatial - Neighbours Distribution")
        print("=" * 90)
        print_neighbor_summary(neighbor_dict, neighbor_df)

    # ==========================================================
    # 4b) Purchase model — trained on past snapshots of TRAIN only.
    # Built before the association rules so that its training peak does not
    # add to theirs (the API must fit in the server's memory).
    # ==========================================================
    purchase_scores = cooccurrence = None
    if USE_PURCHASE_MODEL:
        if verbose:
            print("\n" + "=" * 90)
            print("Purchase Model")
            print("=" * 90)
        last_train_date = train_data["CreateDate"].max()
        purchase_model = PurchaseModel(train_data, last_train_date, product_to_generic,
                                       neighbor_dict=neighbor_dict)
        if purchase_model.classifier is not None:
            purchase_scores = PurchaseScores(purchase_model, train_data, last_train_date,
                                             generic_to_products)
            cooccurrence = CooccurrenceIndex(train_data)
        del purchase_model
        gc.collect()
        if verbose:
            print("  Trained." if purchase_scores is not None
                  else "  Too little data; using the history-based engines.")

    # ==========================================================
    # 5) Baskets
    # ==========================================================
    if verbose:
        print("\n" + "=" * 90)
        print("Basket Creation")
        print("=" * 90)
    baskets_df = build_baskets(train_data)

    # ==========================================================
    # 6) Association rules (FP-Growth) — built from TRAIN only
    # ==========================================================
    if verbose:
        print("\n" + "=" * 90)
        print("FP-Growth - Transaction Matrix")
        print("=" * 90)
    transactions, basket_df = build_transaction_matrix(
        train_data, item_column="Generic_ID"
    )
    if verbose:
        print_transaction_preview(transactions, basket_df)

    frequent_itemsets = mine_frequent_itemsets(basket_df)
    if verbose:
        print("\nTop frequent itemsets:\n", frequent_itemsets.head(10))

    rules = generate_rules(frequent_itemsets)
    if verbose:
        print("\nTop rules:\n", rules.head(20))

    rules_list, rules_by_product = build_rule_lookup(rules)

    # ==========================================================
    # 7) Reorder statistics — built from TRAIN only
    # ==========================================================
    if verbose:
        print("\n" + "=" * 90)
        print("Reorder Statistics (Temporal Patterns)")
        print("=" * 90)
    reorder_stats = build_reorder_stats(train_data, item_column="Generic_ID")
    reference_date = train_data["CreateDate"].max()
    product_graph_ranker = ProductGraphRanker(
        train_data,
        generic_to_products,
        neighbor_dict,
        reference_date,
    )
    if verbose:
        print(f"  Reorder patterns computed: {len(reorder_stats):,}")
        print(f"  Reference date (last train date): {reference_date.date()}")

    # ==========================================================
    # 8) Build the shared context + recommenders
    # ==========================================================
    ctx = build_context(
        merged_data,
        train_data,
        neighbor_dict,
        rules,
        rules_list,
        rules_by_product,
        reorder_stats=reorder_stats,
        reference_date=reference_date,
        product_to_generic=product_to_generic,
        generic_to_products=generic_to_products,
        product_graph_ranker=product_graph_ranker,
    )
    ctx.live_reorder_history = LiveReorderHistory(sales_path, product_to_generic)

    # The purchase model and co-occurrence index (step 4b) rank the engines.
    ctx.purchase_scores = purchase_scores
    ctx.cooccurrence = cooccurrence
    recommender = CrossSellingRecommender(ctx)
    homepage = HomepageRecommender(ctx)

    return {
        "customers": customers,
        "sales": sales,
        "sales_clean": sales_clean,
        "merged_data": merged_data,
        "train_data": train_data,
        "test_data": test_data,
        "cutoff_date": cutoff_date,
        "reference_date": reference_date,
        "pharmacy_locations": pharmacy_locations,
        "neighbor_dict": neighbor_dict,
        "neighbor_df": neighbor_df,
        "baskets_df": baskets_df,
        "transactions": transactions,
        "basket_df": basket_df,
        "frequent_itemsets": frequent_itemsets,
        "rules": rules,
        "rules_list": rules_list,
        "rules_by_product": rules_by_product,
        "reorder_stats": reorder_stats,
        "product_to_generic": product_to_generic,
        "generic_to_products": generic_to_products,
        "ctx": ctx,
        "recommender": recommender,
        "homepage": homepage,
    }
