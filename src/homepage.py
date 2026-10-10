"""Rank homepage generics and select one product for each recommendation."""

from collections import defaultdict

from config import (
    NEIGHBOR_HOME_WEIGHT,
    POPULARITY_HOME_WEIGHT,
    SELF_HOME_WEIGHT,
)
from temporal import ReorderRecommender, resolve_request_date

DEFAULT_WEIGHTS = {"self": SELF_HOME_WEIGHT, "neighbor": NEIGHBOR_HOME_WEIGHT,
                   "global": POPULARITY_HOME_WEIGHT}


# Combine personal history, neighbor history and global popularity for the homepage.
class HomepageRecommender:

    # Attach the shared recommendation context and the blend weights.
    def __init__(self, ctx, weights=None):
        self.ctx = ctx
        self.reorder = ReorderRecommender(ctx)
        self.weights = dict(DEFAULT_WEIGHTS if weights is None else weights)

    # Return normalized self, neighbor and global scores for each generic.
    def source_scores(self, pharmacy_id):
        # --------------------------------------
        # 1) Self History Score
        # --------------------------------------
        pharmacy_products = {
            generic: self.ctx.pharmacy_product_frequency[(pharmacy_id, generic)]
            for generic in self.ctx.pharmacy_history.get(pharmacy_id, set())
        }

        max_self_frequency = max(pharmacy_products.values()) if pharmacy_products else 1

        self_scores = {
            product: count / max_self_frequency
            for product, count in pharmacy_products.items()
        }

        # --------------------------------------
        # 2) Neighbor Score
        # --------------------------------------
        neighbor_products = defaultdict(int)

        if pharmacy_id in self.ctx.neighbor_dict:
            for neighbor in self.ctx.neighbor_dict[pharmacy_id]:
                neighbor_history = self.ctx.pharmacy_history.get(neighbor, set())
                for product in neighbor_history:
                    neighbor_products[product] += 1

        max_neighbor_frequency = max(neighbor_products.values()) if neighbor_products else 1

        neighbor_scores = {
            product: count / max_neighbor_frequency
            for product, count in neighbor_products.items()
        }

        # --------------------------------------
        # 3) Global Popularity Score
        # --------------------------------------
        global_scores = {
            product: count / self.ctx.max_product_frequency
            for product, count in self.ctx.product_frequency.items()
        }

        return self_scores, neighbor_scores, global_scores

    # Collect the self, neighbor and global score of every generic not excluded.
    def regular_candidates(self, pharmacy_id, excluded=()):
        self_scores, neighbor_scores, global_scores = self.source_scores(pharmacy_id)
        generics = (set(self_scores) | set(neighbor_scores) | set(global_scores)) - set(excluded)
        return {
            generic: {"self": self_scores.get(generic, 0.0),
                      "neighbor": neighbor_scores.get(generic, 0.0),
                      "global": global_scores.get(generic, 0.0)}
            for generic in generics
        }

    # Blend candidate source scores with the current weights and select products.
    def rank_regular(self, pharmacy_id, candidates, top_n=10):
        scores = {
            generic: sum(self.weights[name] * value for name, value in components.items())
            for generic, components in candidates.items()
        }
        recommendations = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
        resolved = []
        for generic, score in recommendations:
            if len(resolved) >= max(0, top_n):
                break
            product = self.ctx.product_graph_ranker.select_product(pharmacy_id, generic)
            if product is None:
                continue
            components = candidates[generic]
            resolved.append({"generic_id": generic, "generic_score": score,
                             **product, "generic_scores": dict(components),
                             "recommendation_type": "regular", "is_mandatory": False,
                             "source": [k for k, v in components.items() if v > 0]})
        return resolved

    # Return all due reminders followed by up to top_n regular generics with selected products.
    def homepage_recommend_products(self, pharmacy_id, top_n=10, as_of_date=None):
        date = resolve_request_date(self.ctx.reference_date, as_of_date)
        reorder = self.reorder.recommend(pharmacy_id, date, live=as_of_date is None)
        due_generics = {row["generic_id"] for row in reorder}
        candidates = self.regular_candidates(pharmacy_id, due_generics)
        return reorder + self.rank_regular(pharmacy_id, candidates, top_n)
