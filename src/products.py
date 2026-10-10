"""Create persistent fake generic groups and select products within each group."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import random

import pandas as pd

from config import (
    GENERIC_ID_SEED,
    GENERIC_PRODUCTS_PER_GROUP,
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


# Persist fake generic assignments; append new groups without changing existing assignments.
def build_generic_mapping(product_ids, seed=GENERIC_ID_SEED, mapping_path=None):
    path = Path(mapping_path) if mapping_path is not None else None
    registry = {}
    if path is not None and path.exists():
        registry = {int(k): v for k, v in json.loads(path.read_text()).items()}
    products = sorted({int(p) for p in product_ids})
    new_products = [p for p in products if p not in registry]
    random.Random(seed).shuffle(new_products)
    next_id = max((int(v.removeprefix("GEN-")) for v in registry.values()), default=0) + 1
    for offset in range(0, len(new_products), GENERIC_PRODUCTS_PER_GROUP):
        generic = f"GEN-{next_id:05d}"
        for product in new_products[offset:offset + GENERIC_PRODUCTS_PER_GROUP]:
            registry[product] = generic
        next_id += 1
    if path is not None and (new_products or not path.exists()):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n")
        temporary.replace(path)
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
