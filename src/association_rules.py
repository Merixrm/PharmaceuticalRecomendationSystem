"""Mine frequent purchase patterns and index association rules."""

from collections import defaultdict

import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth
from mlxtend.preprocessing import TransactionEncoder

from config import FP_MIN_SUPPORT, RULE_MIN_CONFIDENCE, RULE_MIN_LIFT


# Encode invoice item sets as a sparse boolean transaction matrix.
def build_transaction_matrix(train_data, item_column="ProductMain_ID"):
    transactions = (
        train_data
        .groupby("SalesOrders_ID")[item_column]
        .apply(lambda x: list(set(x)))
        .tolist()
    )

    te = TransactionEncoder()
    basket_array = te.fit(transactions).transform(transactions, sparse=True)
    basket_df = pd.DataFrame.sparse.from_spmatrix(basket_array, columns=te.columns_)

    return transactions, basket_df


# Display a small sample of transactions and their encoded matrix.
def print_transaction_preview(transactions, basket_df):
    print(basket_df.shape)
    print("\nTransactions:\n", transactions[:10])
    print("\nBasket DataFrame:\n", basket_df.head())


# Find purchase item sets that meet the minimum support threshold.
def mine_frequent_itemsets(basket_df, min_support=FP_MIN_SUPPORT):
    frequent_itemsets = fpgrowth(
        basket_df,
        min_support=min_support,
        use_colnames=True,
    )
    frequent_itemsets = frequent_itemsets.sort_values(
        by=["support"],
        ascending=False,
    ).reset_index(drop=True)

    print(f"Number of Frequent Itemsets: {len(frequent_itemsets)}")
    return frequent_itemsets


# Generate association rules and retain those meeting confidence and lift thresholds.
def generate_rules(
    frequent_itemsets,
    min_confidence=RULE_MIN_CONFIDENCE,
    min_lift=RULE_MIN_LIFT,
):
    columns = ["antecedents", "consequents", "support", "confidence", "lift"]
    if frequent_itemsets.empty or not frequent_itemsets["itemsets"].map(len).ge(2).any():
        return pd.DataFrame(columns=columns)
    rules = association_rules(
        frequent_itemsets,
        metric="confidence",
        min_threshold=min_confidence,
    )
    rules = rules.sort_values(
        by=["lift", "confidence"],
        ascending=False,
    ).reset_index(drop=True)

    rules = rules[
        ["antecedents", "consequents", "support", "confidence", "lift"]
    ]

    print(f"Number of Rules {len(rules)}")

    rules = rules[
        (rules["confidence"] >= min_confidence) &
        (rules["lift"] >= min_lift)
    ].reset_index(drop=True)

    print(f"Number of Rules {len(rules)}")
    return rules


# Index rules by antecedent item for fast basket matching.
def build_rule_lookup(rules):
    rules_list = rules.to_dict("records")
    rules_by_product = defaultdict(set)

    for idx, row in enumerate(rules_list):
        for product in row["antecedents"]:
            rules_by_product[product].add(idx)

    return rules_list, rules_by_product
