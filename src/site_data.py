"""Load the website's data apart from the recommendation engine.

The website's pages beside the recommendations (pharmacy profile, history,
product pages, nearby trends and the generic rules of the knowledge graph)
need the sales rows, the pharmacy neighbors, the generic grouping of the
products and the generic-level association rules. load_site_data builds only
these, without the older generic-level engine, so that the server has room
for the product-level engine's training (src/engine.py).
"""

from dataclasses import dataclass

import pandas as pd

from association_rules import build_rule_lookup, build_transaction_matrix, generate_rules, mine_frequent_itemsets
from config import CUSTOMERS_CSV, GENERIC_MAPPING_PATH, PRODUCTS_CSV, SALES_CSV
from data_preparation import load_and_merge
from engine import release_memory
from geospatial import build_neighbor_dict, build_pharmacy_locations
from products import build_generic_mapping, load_blocked_products, recommendable_groups

SALES_COLUMNS = ["SalesOrders_ID", "MainAccount_ID", "ProductMain_ID", "Qty", "CreateDate", "Generic_ID"]


# The data behind the website's pages.
@dataclass
class SiteData:
    sales: pd.DataFrame        # cleaned sales rows (SALES_COLUMNS)
    customers: pd.DataFrame    # pharmacy locations
    neighbor_dict: dict        # pharmacy -> pharmacies within NEIGHBOR_RADIUS_KM
    product_to_generic: dict   # product -> generic group
    generic_to_products: dict  # generic group -> its recommendable products
    rules_list: list           # generic-level association rules as dict records
    popularity: dict           # product -> number of invoices with it
    blocked: set               # inactive or deleted products
    reference_date: pd.Timestamp  # the last sale


# Read the sales, customers and product grouping, and mine the generic rules.
def load_site_data(customers_path=CUSTOMERS_CSV, sales_path=SALES_CSV,
                   mapping_path=GENERIC_MAPPING_PATH, products_path=PRODUCTS_CSV):
    customers, _, _, merged = load_and_merge(customers_path, sales_path)
    product_to_generic, generic_to_products = build_generic_mapping(
        merged["ProductMain_ID"].unique(), mapping_path=mapping_path)
    blocked = load_blocked_products(products_path)
    sales = merged.assign(Generic_ID=merged["ProductMain_ID"].map(product_to_generic)
                          .astype("category"))[SALES_COLUMNS].reset_index(drop=True)
    del merged
    release_memory()

    # The rules' intermediate tables are large: only the rule records are kept.
    _, basket_df = build_transaction_matrix(sales, item_column="Generic_ID")
    rules = generate_rules(mine_frequent_itemsets(basket_df))
    del basket_df
    rules_list, _ = build_rule_lookup(rules)
    del rules
    release_memory()

    popularity = (sales.drop_duplicates(["SalesOrders_ID", "ProductMain_ID"])["ProductMain_ID"]
                  .value_counts().to_dict())
    return SiteData(
        sales=sales,
        customers=customers,
        neighbor_dict=build_neighbor_dict(build_pharmacy_locations(customers)),
        product_to_generic=product_to_generic,
        generic_to_products=recommendable_groups(generic_to_products, blocked),
        rules_list=rules_list,
        popularity=popularity,
        blocked=blocked,
        reference_date=sales["CreateDate"].max(),
    )
