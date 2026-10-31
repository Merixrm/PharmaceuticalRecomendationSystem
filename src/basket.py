"""Suggest additions to a basket, by product ID, from what is bought together.

Two signals of the invoices up to a date, both per product ID:

- pairs: for a basket product a and a candidate c, how much more often c is
  in a's invoices than in invoices overall. The confidence share is smoothed
  by BASKET_SMOOTHING invoices and the lift is shrunk towards 1 for pairs
  seen together in few invoices, so best sellers and chance pairs don't win.
- multi-item rules: FP-Growth rules with two or more antecedents
  ("a and b, then c"), which pairs alone can't see.

BasketRanker learns, from past invoices with part of their products hidden,
which candidate is in the rest of the invoice. Its features are these
signals plus the pharmacy features of src/ranker.py, so the same basket
gets different suggestions in different pharmacies, with reasons.
"""

import gc

import numpy as np
import pandas as pd
from mlxtend.frequent_patterns import fpgrowth
from scipy import sparse

from config import (
    BASKET_CANDIDATES,
    BASKET_MIN_PAIRS,
    BASKET_OWN_CANDIDATES,
    BASKET_RULE_MIN_CONFIDENCE,
    BASKET_RULE_MIN_SUPPORT,
    BASKET_SMOOTHING,
    BASKET_TRAINING_INVOICES,
    RANK_HORIZON_DAYS,
    RANK_NEGATIVE_SAMPLE,
)
from ranker import FEATURE_GROUPS as PHARMACY_GROUPS, KEYS, GroupClassifier

BASKET_GROUPS = {
    "basket": ["pair_confidence", "pair_confidence_sum", "pair_lift", "pair_partners"],
    "rules": ["rule_confidence", "rule_lift"],
    "basket_context": ["basket_size"],
    **PHARMACY_GROUPS,
}
BASKET_FEATURES = [name for names in BASKET_GROUPS.values() for name in names]
BASKET_REASONS = [group for group in BASKET_GROUPS if group not in ("context", "basket_context")]


# Product-to-product co-purchase counts and multi-item rules of invoices.
class BasketIndex:
    # Count the distinct products of the invoices (SalesOrders_ID,
    # ProductMain_ID rows) and mine their multi-item rules.
    def __init__(self, invoices, smoothing=BASKET_SMOOTHING, min_pairs=BASKET_MIN_PAIRS,
                 rule_support=BASKET_RULE_MIN_SUPPORT, rule_confidence=BASKET_RULE_MIN_CONFIDENCE):
        self.smoothing = smoothing
        invoices = invoices[["SalesOrders_ID", "ProductMain_ID"]].drop_duplicates()
        self.products = pd.Index(invoices["ProductMain_ID"].unique())
        rows = invoices["SalesOrders_ID"].astype("category").cat.codes.to_numpy()
        columns = self.products.get_indexer(invoices["ProductMain_ID"])
        matrix = sparse.csr_matrix((np.ones(len(rows), np.float32), (rows, columns)),
                                   shape=(rows.max() + 1 if len(rows) else 0, len(self.products)))
        self.invoice_count = matrix.shape[0]
        counts = (matrix.T @ matrix).tocsr()
        self.invoices = np.asarray(counts.diagonal()).ravel()
        counts.setdiag(0)
        counts.data[counts.data < min_pairs] = 0
        counts.eliminate_zeros()
        self.counts = counts
        self.rules = self._mine_rules(matrix, rule_support, rule_confidence)
        del matrix
        gc.collect()

    # Return {antecedent frozenset: [(consequent column, confidence, lift)]}
    # for the rules with two or more antecedents and one consequent.
    def _mine_rules(self, matrix, min_support, min_confidence):
        multi = np.asarray(matrix.sum(1)).ravel() >= 3
        frequent = np.asarray(matrix.sum(0)).ravel() >= min_support * self.invoice_count
        if not multi.any() or frequent.sum() < 3:
            return {}
        sub = matrix[multi][:, frequent]
        columns = np.flatnonzero(frequent)
        frame = pd.DataFrame.sparse.from_spmatrix(sub.astype(bool), columns=range(len(columns)))
        itemsets = fpgrowth(frame, min_support=min_support * self.invoice_count / sub.shape[0],
                            max_len=3)
        support = {frozenset(columns[list(s)]): v * sub.shape[0]
                   for s, v in zip(itemsets["itemsets"], itemsets["support"])}
        rules = {}
        for items, count in support.items():
            if len(items) != 3:
                continue
            for consequent in items:
                antecedent = items - {consequent}
                together = support.get(antecedent)
                if not together:
                    continue
                confidence = count / together
                lift = confidence / (self.invoices[consequent] / self.invoice_count)
                if confidence >= min_confidence and lift > 1:
                    rules.setdefault(antecedent, []).append((consequent, confidence, lift))
        return rules

    # Return the columns of the basket's known products.
    def columns(self, basket):
        found = self.products.get_indexer(list(basket))
        return found[found >= 0]

    # Return up to limit products most often bought with the basket (by summed
    # smoothed confidence), leaving out the basket itself.
    def partners(self, basket, limit=BASKET_CANDIDATES):
        columns = self.columns(basket)
        if not len(columns):
            return []
        rows = self.counts[columns]
        score = np.asarray((rows.multiply(1 / (self.invoices[columns] + self.smoothing)[:, None])).sum(0)).ravel()
        score[columns] = 0
        top = np.argsort(-score)[:limit]
        top = top[score[top] > 0]
        rule_items = {c for c, *_ in self._matching_rules(columns)}
        return list(self.products[np.unique(np.concatenate([top, list(rule_items)]).astype(int))])

    # Yield (consequent column, confidence, lift) of every rule whose
    # antecedents are all in the basket columns.
    def _matching_rules(self, columns):
        present = set(int(c) for c in columns)
        if len(present) < 2 or not self.rules:
            return
        listed = sorted(present)
        for i, a in enumerate(listed):
            for b in listed[i + 1:]:
                for consequent, confidence, lift in self.rules.get(frozenset((a, b)), ()):
                    if consequent not in present:
                        yield consequent, confidence, lift

    # Return the basket product most bought with the candidate, the share of
    # its invoices that also had the candidate and how many times more often
    # than in invoices overall: (product, share, lift), or (None, 0.0, 1.0).
    def best_partner(self, basket, candidate):
        columns = self.columns(basket)
        column = self.products.get_indexer([candidate])[0]
        if not len(columns) or column < 0:
            return None, 0.0, 1.0
        together = self.counts[columns][:, [column]].toarray().ravel()
        share = together / np.maximum(self.invoices[columns], 1)
        best = int(np.argmax(share))
        if together[best] <= 0:
            return None, 0.0, 1.0
        overall = self.invoices[column] / max(self.invoice_count, 1)
        return self.products[columns[best]], float(share[best]), float(share[best] / overall)

    # Return the strongest multi-item rule of the basket that suggests the
    # candidate: ([antecedent products], confidence), or ([], 0.0).
    def best_rule(self, basket, candidate):
        column = self.products.get_indexer([candidate])[0]
        best = ([], 0.0)
        if column < 0:
            return best
        present = set(int(c) for c in self.columns(basket))
        listed = sorted(present)
        for i, a in enumerate(listed):
            for b in listed[i + 1:]:
                for consequent, confidence, _ in self.rules.get(frozenset((a, b)), ()):
                    if consequent == column and confidence > best[1]:
                        best = ([self.products[a], self.products[b]], confidence)
        return best

    # Return the basket features of the candidates (product IDs) as a DataFrame.
    def features(self, basket, candidates):
        columns = self.columns(basket)
        candidate_columns = self.products.get_indexer(list(candidates))
        n = len(candidate_columns)
        result = {name: np.zeros(n, np.float32) for name in BASKET_GROUPS["basket"] + BASKET_GROUPS["rules"]}
        result["rule_lift"][:] = 1
        known = candidate_columns >= 0
        if len(columns) and known.any():
            together = self.counts[columns][:, candidate_columns[known]].toarray()
            confidence = together / (self.invoices[columns] + self.smoothing)[:, None]
            expected = (self.invoices[columns][:, None] * self.invoices[candidate_columns[known]][None, :]
                        / max(self.invoice_count, 1))
            lift = (together + 1) / (expected + 1)
            result["pair_confidence"][known] = confidence.max(0)
            result["pair_confidence_sum"][known] = confidence.sum(0)
            result["pair_lift"][known] = lift.max(0)
            result["pair_partners"][known] = (together > 0).sum(0)
            position = {int(c): i for i, c in enumerate(candidate_columns) if c >= 0}
            for consequent, confidence, lift in self._matching_rules(columns):
                i = position.get(consequent)
                if i is not None and confidence > result["rule_confidence"][i]:
                    result["rule_confidence"][i] = confidence
                    result["rule_lift"][i] = lift
        result["basket_size"] = np.full(n, len(set(basket)), np.float32)
        return pd.DataFrame(result, index=pd.Index(list(candidates), name="ProductMain_ID"))


# Return the candidates for a basket: products bought with it and the
# pharmacy's own most-bought products of the last 90 days.
def basket_candidates(index, snapshot, pharmacy, basket, own_limit=BASKET_OWN_CANDIDATES):
    candidates = set(index.partners(basket))
    try:
        own = snapshot.own.loc[pharmacy]["days_90"]
        candidates |= set(own[own > 0].sort_values(ascending=False).index[:own_limit])
    except KeyError:
        pass
    return sorted(candidates - set(basket))


# Return the BASKET_FEATURES of a basket's candidates for one pharmacy.
def basket_features(index, snapshot, pharmacy, basket, candidates):
    pairs = pd.MultiIndex.from_arrays([[pharmacy] * len(candidates), candidates], names=KEYS)
    features = snapshot.features_for(pairs)
    extra = index.features(basket, candidates)
    for name in extra.columns:
        features[name] = extra[name].to_numpy()
    return features[BASKET_FEATURES]


# Return the sampled basket training rows of one snapshot: up to invoices
# invoices (2+ products) of the horizon after it, each split at random into a
# visible basket and hidden targets, and every candidate of the basket
# labeled by the targets. index is the BasketIndex of the invoices up to the
# snapshot, so no training invoice is described by its own future.
def basket_rows(snapshot, index, data, rng, allowed=None, invoices=BASKET_TRAINING_INVOICES,
                horizon=RANK_HORIZON_DAYS, negative_sample=RANK_NEGATIVE_SAMPLE, seed=42):
    later = data[(data["CreateDate"] > snapshot.as_of)
                 & (data["CreateDate"] <= snapshot.as_of + pd.Timedelta(days=horizon))]
    groups = later.groupby("SalesOrders_ID").agg(
        pharmacy=("MainAccount_ID", "first"), products=("ProductMain_ID", lambda s: sorted(set(s))))
    groups = groups[groups["products"].map(len) >= 2]
    if len(groups) > invoices:
        groups = groups.sample(invoices, random_state=seed)
    pharmacies, candidates_all, extras, labels = [], [], [], []
    for pharmacy, products in zip(groups["pharmacy"], groups["products"]):
        products = list(products)
        rng.shuffle(products)
        split = max(1, len(products) // 2)
        visible, targets = products[:split], set(products[split:])
        candidates = basket_candidates(index, snapshot, pharmacy, visible)
        if allowed is not None:
            candidates = [c for c in candidates if c in allowed]
        label = np.array([c in targets for c in candidates], dtype=bool)
        keep = label | (rng.random(len(label)) < negative_sample)
        if not keep.any():
            continue
        kept = [c for c, k in zip(candidates, keep) if k]
        pharmacies += [pharmacy] * len(kept)
        candidates_all += kept
        extras.append(index.features(visible, kept))
        labels.append(label[keep])
    if not extras:
        return pd.DataFrame(columns=BASKET_FEATURES), np.zeros(0, bool)
    features = snapshot.features_for(pd.MultiIndex.from_arrays([pharmacies, candidates_all], names=KEYS))
    extra = pd.concat(extras)
    for name in extra.columns:
        features[name] = extra[name].to_numpy()
    return features[BASKET_FEATURES], np.concatenate(labels)


# Learn P(candidate is in the rest of the invoice | basket, pharmacy) from basket_rows.
class BasketRanker(GroupClassifier):
    def __init__(self, frames, labels, negative_sample=RANK_NEGATIVE_SAMPLE, seed=42):
        super().__init__(frames, labels, BASKET_FEATURES, BASKET_GROUPS, BASKET_REASONS,
                         "pair_confidence_sum", negative_sample, seed)

    # As GroupClassifier.without; rules without a match have lift 1.
    def without(self, features, group):
        changed = super().without(features, group)
        if group == "rules":
            changed["rule_lift"] = 1.0
        return changed
