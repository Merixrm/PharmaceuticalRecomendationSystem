"""Suggest basket additions using rules, purchase history, neighbors and reorder timing."""

from collections import defaultdict

import numpy as np

from config import NEIGHBOR_WEIGHT, RULE_WEIGHT, SELF_WEIGHT
from temporal import ReorderRecommender, resolve_request_date


# Rank regular suggestions and prepend independent due reorder reminders.
class CrossSellingRecommender:

    # Attach the shared recommendation context.
    def __init__(self, ctx):
        self.ctx = ctx
        self.reorder = ReorderRecommender(ctx)

    # Normalize numeric product IDs and map them to unique generic IDs.
    def _to_generic_basket(self, basket):
        normalized = set()
        for item in basket:
            # Accept serialized product IDs as well as already-resolved generics.
            if isinstance(item, str):
                item = item.strip()
                try:
                    item = int(item)
                except ValueError:
                    pass
            normalized.add(self.ctx.product_to_generic.get(item, item))
        return normalized

    # Yield rules whose complete antecedent is present in the basket.
    def _iter_applicable_rules(self, current_basket):
        basket = self._to_generic_basket(current_basket)
        indices = set()
        for generic_id in basket:
            indices.update(self.ctx.rules_by_product.get(generic_id, []))
        for index in indices:
            rule = self.ctx.rules_list[index]
            if rule["antecedents"].issubset(basket):
                yield rule

    # Normalize a rule's confidence and lift score against the strongest training rule.
    def _global_score(self, rule):
        denominator = self.ctx.max_rule_score or 1.0
        return (rule["confidence"] * np.log1p(rule["lift"])) / denominator

    # Measure a generic's purchase frequency relative to the pharmacy's favorite generic.
    def _self_score(self, pharmacy_id, generic_id):
        return (
            self.ctx.pharmacy_product_frequency.get((pharmacy_id, generic_id), 0)
            / self.ctx.pharmacy_max_frequency.get(pharmacy_id, 1)
        )

    # Return the fraction of nearby pharmacies that bought the generic.
    def _neighbor_score(self, pharmacy_id, generic_id):
        neighbors = self.ctx.neighbor_dict.get(pharmacy_id, [])
        if not neighbors:
            return 0.0
        return sum(
            generic_id in self.ctx.pharmacy_history.get(neighbor, set())
            for neighbor in neighbors
        ) / len(neighbors)

    # Score new basket generics using the strongest applicable rule for each.
    def _association_candidates(self, basket):
        scores = defaultdict(float)
        for rule in self._iter_applicable_rules(basket):
            for generic_id in rule["consequents"]:
                if generic_id not in basket:
                    scores[generic_id] = max(scores[generic_id], self._global_score(rule))
        return dict(scores)

    # Return rule-only recommendations using the shared bounded global score.
    def fp_growth_based_recommendations(self, current_basket, top_n=10):
        return self.global_recommend_products(current_basket, top_n)

    # Rank generic candidates derived from matching association rules.
    def global_recommend_products(self, current_basket, top_n=10):
        basket = self._to_generic_basket(current_basket)
        scores = self._association_candidates(basket)
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:max(0, top_n)]

    # Collect unseen-in-basket generics from the pharmacy and its neighbors.
    def _history_candidates(self, pharmacy_id, basket):
        own = self.ctx.pharmacy_history.get(pharmacy_id, set()) - basket
        nearby = set()
        for neighbor in self.ctx.neighbor_dict.get(pharmacy_id, []):
            nearby.update(self.ctx.pharmacy_history.get(neighbor, set()))
        return own, nearby - basket

    # Rank generics from neighboring pharmacies, excluding the current basket.
    def neighbor_recommend_products(self, pharmacy_id, current_basket, top_n=10):
        basket = self._to_generic_basket(current_basket)
        _, candidates = self._history_candidates(pharmacy_id, basket)
        scores = {g: self._neighbor_score(pharmacy_id, g) for g in candidates}
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:max(0, top_n)]

    # Rank generics from the pharmacy's history, excluding the current basket.
    def self_recommend_products(self, pharmacy_id, current_basket, top_n=10):
        basket = self._to_generic_basket(current_basket)
        candidates, _ = self._history_candidates(pharmacy_id, basket)
        scores = {g: self._self_score(pharmacy_id, g) for g in candidates}
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:max(0, top_n)]

    # Return all due reminders followed by up to top_n nonduplicate regular suggestions.
    def cross_selling_recommend_products(
        self, pharmacy_id, current_basket, top_n=10, as_of_date=None
    ):
        basket = self._to_generic_basket(current_basket)
        reference_date = resolve_request_date(self.ctx.reference_date, as_of_date)
        association = self._association_candidates(basket)
        reorder = self.reorder.recommend(
            pharmacy_id, reference_date, basket, live=as_of_date is None)
        due_generics = {row["generic_id"] for row in reorder}
        own, nearby = self._history_candidates(pharmacy_id, basket)
        candidates = (set(association) | own | nearby) - due_generics
        ranked = []

        for generic_id in candidates:
            rule_score = association.get(generic_id, 0.0)
            self_score = self._self_score(pharmacy_id, generic_id)
            neighbor_score = self._neighbor_score(pharmacy_id, generic_id)
            generic_score = (
                RULE_WEIGHT * rule_score
                + SELF_WEIGHT * self_score
                + NEIGHBOR_WEIGHT * neighbor_score
            )
            sources = []
            if self_score > 0:
                sources.append("self")
            if neighbor_score > 0:
                sources.append("neighbor")
            if generic_id in association:
                sources.append("association")
            ranked.append(
                {
                    "generic_id": generic_id,
                    "generic_score": generic_score,
                    "source": sources,
                    "recommendation_type": "regular",
                    "is_mandatory": False,
                    "generic_scores": {
                        "rule": rule_score,
                        "self": self_score,
                        "neighbor": neighbor_score,
                    },
                }
            )

        ranked.sort(key=lambda item: (-item["generic_score"], item["generic_id"]))
        resolved = []
        for row in ranked:
            if len(resolved) >= max(0, top_n):
                break
            product = self.ctx.product_graph_ranker.select_product(pharmacy_id, row["generic_id"])
            if product is not None:
                resolved.append({**row, **product})
        return reorder + resolved
