"""Load the generic group of each product and the products that must not be recommended."""

from collections import defaultdict
import json
from pathlib import Path

import pandas as pd


# Return the group of each product as "P-<product id>" (a group of its own).
def own_group(product_id):
    return f"P-{int(product_id)}"


# Return the IDs of products that must not be recommended (inactive or deleted
# in the exported catalog); an absent catalog blocks nothing.
def load_blocked_products(path):
    path = Path(path) if path is not None else None
    if path is None or not path.exists():
        return set()
    catalog = pd.read_csv(path, usecols=["ProductMain_ID", "is_active", "is_deleted"])
    blocked = ~catalog["is_active"].astype(bool) | catalog["is_deleted"].astype(bool)
    return set(catalog.loc[blocked, "ProductMain_ID"].astype(int))


# Keep only recommendable products in each generic; drop generics left empty.
def recommendable_groups(generic_to_products, blocked):
    groups = {}
    for generic, products in generic_to_products.items():
        allowed = [product for product in products if product not in blocked]
        if allowed:
            groups[generic] = allowed
    return groups


# Map products to the generic groups stored at mapping_path (written by
# src/db_export.py); products missing from it each form a group of their own.
def build_generic_mapping(product_ids, mapping_path=None):
    path = Path(mapping_path) if mapping_path is not None else None
    registry = {}
    if path is not None and path.exists():
        registry = {int(k): v for k, v in json.loads(path.read_text()).items()}
    products = sorted({int(p) for p in product_ids})
    for product in products:
        registry.setdefault(product, own_group(product))
    product_to_generic = {p: registry[p] for p in products}
    generic_to_products = defaultdict(list)
    for product, generic in product_to_generic.items():
        generic_to_products[generic].append(product)
    return product_to_generic, dict(generic_to_products)
