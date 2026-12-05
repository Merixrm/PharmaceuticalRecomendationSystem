"""Mine frequent purchase patterns and index association rules."""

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
    return pd.DataFrame.sparse.from_spmatrix(basket_array, columns=te.columns_)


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


# Generate association rules and retain those meeting confidence and lift
# thresholds (association_rules keeps only those reaching min_confidence).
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
    ).reset_index(drop=True)[columns]
    rules = rules[rules["lift"] >= min_lift].reset_index(drop=True)

    print(f"Number of Rules {len(rules)}")
    return rules

