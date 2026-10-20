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
# With a purchase model, "self" is the pharmacy's purchase probability; the
# tiny weights only break ties and let explanations name the other sources.
PURCHASE_WEIGHTS = {"self": 1.0, "neighbor": 0.001, "global": 0.001}


# Combine personal history, neighbor history and global popularity for the homepage.
class HomepageRecommender:

    # Attach the shared recommendation context and the blend weights
    # (PURCHASE_WEIGHTS when the context has a purchase model).
    def __init__(self, ctx, weights=None):
        self.ctx = ctx
        self.reorder = ReorderRecommender(ctx)
        default = PURCHASE_WEIGHTS if self._scores() is not None else DEFAULT_WEIGHTS
        self.weights = dict(default if weights is None else weights)

    # Return the predictions ranking the homepage (ctx.homepage_scores, else
    # ctx.purchase_scores), or None to use the history blend.
    def _scores(self):
        scores = getattr(self.ctx, "homepage_scores", None)
        return scores if scores is not None else getattr(self.ctx, "purchase_scores", None)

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
    # With a purchase model, "self" is the purchase probability (with the
    # model's product) and popular products follow as "fill" candidates.
    def regular_candidates(self, pharmacy_id, excluded=()):
        scores = self._scores()
        if scores is not None:
            skip = set(excluded)
            neighbors = self.ctx.neighbor_dict.get(pharmacy_id, [])
            # Share of nearby pharmacies that bought the generic, for explanations.
            def neighbor_share(generic):
                if not neighbors:
                    return 0.0
                return sum(generic in self.ctx.pharmacy_history.get(n, set())
                           for n in neighbors) / len(neighbors)
            candidates = {}
            for item in scores.generics(pharmacy_id, skip):
                candidates[item["generic_id"]] = {"self": item["probability"],
                                                  "product_id": item["product_id"]}
            for rank, item in enumerate(scores.popular_fill(skip | set(candidates))):
                if rank >= 50:
                    break
                candidates[item["generic_id"]] = {"self": 0.0, "product_id": item["product_id"],
                                                  "fill": 50 - rank}
            for generic, components in candidates.items():
                components["neighbor"] = neighbor_share(generic)
                components["global"] = (self.ctx.product_frequency.get(generic, 0)
                                        / self.ctx.max_product_frequency)
            return candidates
        self_scores, neighbor_scores, global_scores = self.source_scores(pharmacy_id)
        generics = (set(self_scores) | set(neighbor_scores) | set(global_scores)) - set(excluded)
        return {
            generic: {"self": self_scores.get(generic, 0.0),
                      "neighbor": neighbor_scores.get(generic, 0.0),
                      "global": global_scores.get(generic, 0.0)}
            for generic in generics
        }

    # Blend candidate source scores with the current weights and select products;
    # popular fill candidates come after all others, most popular first.
    def rank_regular(self, pharmacy_id, candidates, top_n=10):
        scores = {
            generic: sum(self.weights[name] * components.get(name, 0.0) for name in self.weights)
            for generic, components in candidates.items()
        }
        recommendations = sorted(scores.items(), key=lambda x: (
            candidates[x[0]].get("fill", 0) > 0, -x[1], -candidates[x[0]].get("fill", 0), str(x[0])))
        ranker = self.ctx.product_graph_ranker
        resolved = []
        for generic, score in recommendations:
            if len(resolved) >= max(0, top_n):
                break
            product_id = candidates[generic].get("product_id")
            product = (ranker.select_given(pharmacy_id, generic, product_id)
                       if product_id is not None else ranker.select_product(pharmacy_id, generic))
            if product is None:
                continue
            components = {name: candidates[generic].get(name, 0.0) for name in self.weights}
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


# Re-rank regular suggestions so no single category takes over the list: each
# further item of a category already chosen counts decay times less (decay=1
# keeps the model's order). category_of maps a row to its category.
def diversify(rows, category_of, decay, top_n):
    remaining = list(rows)
    chosen, shown = [], {}
    while remaining and len(chosen) < top_n:
        best = max(range(len(remaining)), key=lambda i: (
            remaining[i]["generic_score"] * decay ** shown.get(category_of(remaining[i]), 0), -i))
        row = remaining.pop(best)
        category = category_of(row)
        shown[category] = shown.get(category, 0) + 1
        chosen.append(row)
    return chosen
