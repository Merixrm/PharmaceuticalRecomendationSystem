"""Load the generic group of each product and the products that must not be recommended."""

from collections import defaultdict


# Return the group of each product as "P-<product id>" (a group of its own).
def own_group(product_id):
    return f"P-{int(product_id)}"


# Return the IDs of products that must not be recommended (inactive or deleted
# in the catalog read by src/database.py); no catalog blocks nothing.
def load_blocked_products(catalog):
    if catalog is None or catalog.empty:
        return set()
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


# Map products to their generic groups (mapping: product ID -> group, built
# by src/database.py); products missing from it each form a group of their own.
def build_generic_mapping(product_ids, mapping=None):
    registry = {int(k): v for k, v in (mapping or {}).items()}
    products = sorted({int(p) for p in product_ids})
    for product in products:
        registry.setdefault(product, own_group(product))
    product_to_generic = {p: registry[p] for p in products}
    generic_to_products = defaultdict(list)
    for product, generic in product_to_generic.items():
        generic_to_products[generic].append(product)
    return product_to_generic, dict(generic_to_products)
