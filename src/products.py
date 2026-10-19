"""Load the generic group of each product and select products within each group."""

from collections import Counter, defaultdict
import json
from pathlib import Path

import pandas as pd

from config import (
    GLOBAL_POPULARITY_WEIGHT,
    LOCAL_POPULARITY_WEIGHT,
    PHARMACY_PREFERENCE_WEIGHT,
    RECENT_PREFERENCE_DAYS,
    RECENT_PREFERENCE_WEIGHT,
)

DEFAULT_WEIGHTS = {
    "pharmacy_preference": PHARMACY_PREFERENCE_WEIGHT,
    "recent_preference": RECENT_PREFERENCE_WEIGHT,
    "local_popularity": LOCAL_POPULARITY_WEIGHT,
    "global_popularity": GLOBAL_POPULARITY_WEIGHT,
}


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


# Rank products within a generic using pharmacy preferences and popularity.
class ProductGraphRanker:

    # Build product preference statistics from training purchases.
    def __init__(self, train_data, generic_to_products, neighbor_dict, reference_date,
                 weights=None):
        self.generic_to_products = generic_to_products
        self.weights = dict(DEFAULT_WEIGHTS if weights is None else weights)
        # Optional (pharmacy_id, product_id) -> bool filter set by the web service so
        # that only products in stock for the pharmacy are selected; None selects any.
        self.is_available = None
        self.neighbor_dict = neighbor_dict
        self.reference_date = pd.Timestamp(reference_date)
        self._build_statistics(train_data)

    # Scale feature values by their maximum, returning an empty mapping for all-zero values.
    @staticmethod
    def _normalize(values):
        maximum = max(values.values(), default=0)
        return {key: value / maximum for key, value in values.items()} if maximum else {}

    # Count distinct product purchases and recent and neighboring purchase preferences.
    def _build_statistics(self, train_data):
        train_data = train_data.drop_duplicates(["SalesOrders_ID", "MainAccount_ID", "ProductMain_ID"])
        self.global_counts = train_data["ProductMain_ID"].value_counts().to_dict()
        self.pharmacy_counts = (
            train_data.groupby(["MainAccount_ID", "ProductMain_ID"])
            .size()
            .to_dict()
        )
        recent_start = self.reference_date - pd.Timedelta(days=RECENT_PREFERENCE_DAYS)
        recent = train_data[train_data["CreateDate"] >= recent_start]
        self.recent_counts = (
            recent.groupby(["MainAccount_ID", "ProductMain_ID"])
            .size()
            .to_dict()
        )
        histories = train_data.groupby("MainAccount_ID")["ProductMain_ID"].agg(set).to_dict()
        self.neighbor_counts = {}
        for pharmacy_id, neighbors in self.neighbor_dict.items():
            self.neighbor_counts[pharmacy_id] = dict(Counter(
                product for neighbor in neighbors for product in histories.get(neighbor, ())
            ))

    # Build a generic-product graph containing normalized features and weighted scores.
    def build_graph(self, pharmacy_id, generic_id):
        products = self.generic_to_products.get(generic_id, [])
        if self.is_available is not None:
            products = [p for p in products if self.is_available(pharmacy_id, p)]
        pharmacy_counts = {
            p: self.pharmacy_counts.get((pharmacy_id, p), 0) for p in products
        }
        recent_counts = {
            p: self.recent_counts.get((pharmacy_id, p), 0) for p in products
        }
        local_counts = {
            p: self.neighbor_counts.get(pharmacy_id, {}).get(p, 0) for p in products
        }
        global_counts = {p: self.global_counts.get(p, 0) for p in products}

        features = {
            "pharmacy_preference": self._normalize(pharmacy_counts),
            "recent_preference": self._normalize(recent_counts),
            "local_popularity": self._normalize(local_counts),
            "global_popularity": self._normalize(global_counts),
        }
        scores = {}
        for product in products:
            score = sum(
                weight * features[name].get(product, 0.0)
                for name, weight in self.weights.items()
            )
            scores[product] = {
                **{name: values.get(product, 0.0) for name, values in features.items()},
                "final_score": score,
            }
        return {
            "nodes": {
                "pharmacy": pharmacy_id,
                "generic": generic_id,
                "products": products,
            },
            "edges": {
                "generic_to_product": {
                    product: 1.0 for product in products
                },
                "pharmacy_to_product": scores,
            },
        }

    # Return the highest-scoring product and its explanation for a generic.
    def select_product(self, pharmacy_id, generic_id):
        graph = self.build_graph(pharmacy_id, generic_id)
        products = graph["edges"]["pharmacy_to_product"]
        if not products:
            return None
        product_id, features = max(
            products.items(), key=lambda item: (item[1]["final_score"], str(item[0]))
        )
        return {
            "selected_product_id": product_id,
            "product_score": features["final_score"],
            "product_scores": features,
            "graph": graph,
        }

    # Return the given product of a generic with its explanation, or the
    # regular selection when it can't be offered (out of stock, inactive,
    # deleted or not in the generic) or no product is given.
    def select_given(self, pharmacy_id, generic_id, product_id):
        graph = self.build_graph(pharmacy_id, generic_id)
        features = graph["edges"]["pharmacy_to_product"].get(product_id)
        if features is None:
            return self.select_product(pharmacy_id, generic_id)
        return {
            "selected_product_id": product_id,
            "product_score": features["final_score"],
            "product_scores": features,
            "graph": graph,
        }

    # Return the product a pharmacy usually buys in a generic, for a reorder
    # reminder: the one it bought most in the last RECENT_PREFERENCE_DAYS, then
    # most overall. Only when none of its own products can be offered (out of
    # stock, inactive or deleted) does the regular selection pick a substitute;
    # it is then marked with the usual product it replaces ("usual_product_id",
    # None when the pharmacy bought no recommendable product of the generic).
    def select_usual_product(self, pharmacy_id, generic_id):
        graph = self.build_graph(pharmacy_id, generic_id)
        products = graph["edges"]["pharmacy_to_product"]
        own = {p: f for p, f in products.items() if f["pharmacy_preference"] > 0}
        if not own:
            selected = self.select_product(pharmacy_id, generic_id)
            if selected is not None:
                selected["usual_product_id"] = self._usual_unavailable(pharmacy_id, generic_id)
            return selected
        product_id, features = max(own.items(), key=lambda item: (
            item[1]["recent_preference"], item[1]["pharmacy_preference"],
            item[1]["final_score"], str(item[0])))
        return {
            "selected_product_id": product_id,
            "product_score": features["final_score"],
            "product_scores": features,
            "graph": graph,
            "usual_product_id": None,
        }

    # Return the product the pharmacy usually buys in a generic, ignoring stock.
    def _usual_unavailable(self, pharmacy_id, generic_id):
        own = [p for p in self.generic_to_products.get(generic_id, [])
               if self.pharmacy_counts.get((pharmacy_id, p), 0) > 0]
        if not own:
            return None
        return max(own, key=lambda p: (self.recent_counts.get((pharmacy_id, p), 0),
                                       self.pharmacy_counts[(pharmacy_id, p)], str(p)))
