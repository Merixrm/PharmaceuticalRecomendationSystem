"""Predict which products each pharmacy will buy within the next few weeks.

A gradient-boosted classifier scores pharmacy-product pairs. Candidates are the
products the pharmacy bought in the last PURCHASE_LOOKBACK_DAYS plus the
PURCHASE_POPULAR_CANDIDATES most widely bought products, so popular products
the pharmacy has never bought compete on the same scale as its own ones.
Features describe the pharmacy's history of the product and of its generic
(how often, how recently, how regularly), the pharmacy's activity, and the
product's and its brand's popularity.

The model is trained on past snapshots of the training data: features at a
date before the end of training, labels from the purchases in the following
PURCHASE_HORIZON_DAYS, so no future purchase is ever used.
"""

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.ensemble import HistGradientBoostingClassifier

from config import (
    PURCHASE_HORIZON_DAYS,
    PURCHASE_LOOKBACK_DAYS,
    PURCHASE_NEGATIVE_SAMPLE,
    PURCHASE_POPULAR_CANDIDATES,
    PURCHASE_TRAINING_SNAPSHOTS,
)

KEYS = ["MainAccount_ID", "ProductMain_ID"]
OWN = ["days", "days_30", "days_90", "days_180", "days_since_last", "days_since_first",
       "median_gap", "gap_cv", "due_ratio", "lines_90"]
FEATURES = (OWN + [f"generic_{name}" for name in ("days", "days_90", "days_since_last",
                                                  "median_gap", "due_ratio")]
            + ["owns_product", "pharmacy_days_90", "pharmacy_products_90", "pharmacy_share_90",
               "generic_share_90", "product_pharmacies_90", "product_pharmacies_30",
               "brand_share_90", "generic_pharmacies_90"])
# How nearby pharmacies buy: of the neighbors that bought anything in the
# last 90 days, the share that bought the product / its generic, and their number.
NEIGHBOR_FEATURES = ["neighbor_product_share_90", "neighbor_generic_share_90", "active_neighbors_90"]


# Return one row per pharmacy, product and purchase day with its generic and lines.
def purchase_days(data):
    days = data[KEYS + ["Generic_ID", "CreateDate"]].dropna().copy()
    days["CreateDate"] = pd.to_datetime(days["CreateDate"]).dt.normalize()
    return (days.groupby(KEYS + ["Generic_ID", "CreateDate"]).size().rename("lines")
            .reset_index())


# Describe how a pharmacy buys each key (product or generic) up to as_of.
def _history(past, keys, as_of):
    past = past.groupby(keys + ["CreateDate"], as_index=False)["lines"].sum()
    past = past.sort_values(keys + ["CreateDate"])
    age = (as_of - past["CreateDate"]).dt.days
    past = past.assign(age=age, gap=past.groupby(keys)["CreateDate"].diff().dt.days,
                       recent_30=age < 30, recent_90=age < 90, recent_180=age < 180,
                       lines_recent=past["lines"].where(age < 90, 0))
    grouped = past.groupby(keys)
    history = pd.DataFrame({
        "days": grouped.size(),
        "days_30": grouped["recent_30"].sum(),
        "days_90": grouped["recent_90"].sum(),
        "days_180": grouped["recent_180"].sum(),
        "days_since_last": grouped["age"].min(),
        "days_since_first": grouped["age"].max(),
        "median_gap": grouped["gap"].median(),
        "mean_gap": grouped["gap"].mean(),
        "gap_std": grouped["gap"].std(ddof=0),
        "lines_90": grouped["lines_recent"].sum(),
    })
    history["gap_cv"] = history.pop("gap_std") / history.pop("mean_gap")
    history["due_ratio"] = history["days_since_last"] / history["median_gap"]
    return history


# Return the candidate pharmacy-product pairs at as_of with the FEATURES
# columns (NaN where the pharmacy has no history), indexed by pharmacy and product.
# With neighbor_dict, the NEIGHBOR_FEATURES columns are added.
def build_features(days, as_of, product_to_generic, lookback=PURCHASE_LOOKBACK_DAYS,
                   popular=PURCHASE_POPULAR_CANDIDATES, neighbor_dict=None):
    columns = FEATURES + (NEIGHBOR_FEATURES if neighbor_dict is not None else [])
    as_of = pd.Timestamp(as_of).normalize()
    past = days[(days["CreateDate"] <= as_of)
                & (days["CreateDate"] > as_of - pd.Timedelta(days=lookback))]
    if past.empty:
        return pd.DataFrame(columns=columns, index=pd.MultiIndex.from_tuples([], names=KEYS))
    own = _history(past, KEYS, as_of)
    recent = past[past["CreateDate"] > as_of - pd.Timedelta(days=90)]
    latest = past[past["CreateDate"] > as_of - pd.Timedelta(days=30)]
    product_pharmacies = recent.groupby("ProductMain_ID")["MainAccount_ID"].nunique()

    # Add the most widely bought products as candidates for every pharmacy
    # that bought anything in the last 90 days.
    active = recent["MainAccount_ID"].unique()
    top = product_pharmacies.sort_values(ascending=False).index[:popular]
    candidates = pd.MultiIndex.from_product([active, top], names=KEYS).union(own.index)
    features = own.reindex(candidates)
    features["owns_product"] = features["days"].notna().astype(float)

    pharmacies = features.index.get_level_values("MainAccount_ID")
    products = features.index.get_level_values("ProductMain_ID")
    generics = pd.Index(products).map(product_to_generic)
    generic = _history(past, ["MainAccount_ID", "Generic_ID"], as_of)
    pairs = pd.MultiIndex.from_arrays([pharmacies, generics])
    for name in ("days", "days_90", "days_since_last", "median_gap", "due_ratio"):
        features[f"generic_{name}"] = generic[name].reindex(pairs).to_numpy()

    pharmacy_days = recent.groupby("MainAccount_ID")["CreateDate"].nunique()
    features["pharmacy_days_90"] = pharmacy_days.reindex(pharmacies).fillna(0).to_numpy()
    features["pharmacy_products_90"] = (recent.groupby("MainAccount_ID")["ProductMain_ID"]
                                        .nunique().reindex(pharmacies).fillna(0).to_numpy())
    activity = features["pharmacy_days_90"].replace(0, np.nan)
    features["pharmacy_share_90"] = (features["days_90"] / activity).fillna(0)
    features["generic_share_90"] = (features["generic_days_90"] / activity).fillna(0)
    generic_pharmacies = recent.groupby("Generic_ID")["MainAccount_ID"].nunique()
    features["product_pharmacies_90"] = product_pharmacies.reindex(products).fillna(0).to_numpy()
    features["product_pharmacies_30"] = (latest.groupby("ProductMain_ID")["MainAccount_ID"]
                                         .nunique().reindex(products).fillna(0).to_numpy())
    features["generic_pharmacies_90"] = generic_pharmacies.reindex(generics).fillna(0).to_numpy()
    features["brand_share_90"] = (features["product_pharmacies_90"]
                                  / features["generic_pharmacies_90"].replace(0, np.nan)).fillna(0)
    if neighbor_dict is not None:
        _add_neighbor_features(features, recent, neighbor_dict, pharmacies, products, generics)
    return features[columns].astype("float32")


# Add NEIGHBOR_FEATURES to features in place. Sparse matrices count, for every
# pharmacy, how many of its neighbors bought each product and generic in the
# last 90 days (recent), without a table row per neighbor and product.
def _add_neighbor_features(features, recent, neighbor_dict, pharmacies, products, generics):
    index = pd.Index(sorted(set(neighbor_dict) | set(recent["MainAccount_ID"])))
    position = pd.Series(np.arange(len(index)), index=index)
    rows, columns = [], []
    for pharmacy, neighbors in neighbor_dict.items():
        rows += [position[pharmacy]] * len(neighbors)
        columns += list(position.reindex(neighbors).to_numpy())
    adjacency = sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, columns)),
                                  shape=(len(index), len(index)))
    buyer = position.reindex(recent["MainAccount_ID"]).to_numpy()

    # Return, per candidate, how many neighbors bought its key (product or generic).
    def neighbor_buyers(keys, candidate_keys):
        codes = pd.Index(pd.unique(keys))
        bought = sparse.csr_matrix(
            (np.ones(len(keys), dtype=np.float32), (buyer, codes.get_indexer(keys))),
            shape=(len(index), len(codes)))
        bought.data[:] = 1  # several purchase days count once
        counts = (adjacency @ bought).tocsr()
        row = position.reindex(pharmacies).fillna(-1).astype(int).to_numpy()
        column = codes.get_indexer(candidate_keys)
        valid = (row >= 0) & (column >= 0)
        result = np.zeros(len(row), dtype=np.float32)
        if valid.any():
            result[valid] = np.asarray(counts[row[valid], column[valid]]).ravel()
        return result

    active = sparse.csr_matrix(
        (np.ones(len(buyer), dtype=np.float32), (buyer, np.zeros(len(buyer), dtype=int))),
        shape=(len(index), 1))
    active.data[:] = 1
    active_neighbors = np.asarray(adjacency @ active.toarray()).ravel()
    row = position.reindex(pharmacies).fillna(-1).astype(int).to_numpy()
    count = np.where(row >= 0, active_neighbors[np.clip(row, 0, None)], 0)
    features["active_neighbors_90"] = count
    with np.errstate(divide="ignore", invalid="ignore"):
        features["neighbor_product_share_90"] = np.where(
            count > 0, neighbor_buyers(recent["ProductMain_ID"].to_numpy(), products) / count, np.nan)
        features["neighbor_generic_share_90"] = np.where(
            count > 0, neighbor_buyers(recent["Generic_ID"].to_numpy(), generics) / count, np.nan)


# Return the pharmacy-product pairs bought in (start, start + horizon days].
def bought_pairs(days, start, horizon=PURCHASE_HORIZON_DAYS):
    start = pd.Timestamp(start).normalize()
    window = days[(days["CreateDate"] > start)
                  & (days["CreateDate"] <= start + pd.Timedelta(days=horizon))]
    return pd.MultiIndex.from_frame(window[KEYS].drop_duplicates())


# Return the pharmacy-product pairs of each pharmacy's first order day in
# (start, start + horizon days], and the pharmacies that ordered in it.
def next_order_pairs(days, start, horizon=PURCHASE_HORIZON_DAYS):
    start = pd.Timestamp(start).normalize()
    window = days[(days["CreateDate"] > start)
                  & (days["CreateDate"] <= start + pd.Timedelta(days=horizon))]
    first = window["CreateDate"].eq(window.groupby("MainAccount_ID")["CreateDate"].transform("min"))
    return (pd.MultiIndex.from_frame(window.loc[first, KEYS].drop_duplicates()),
            set(window["MainAccount_ID"]))


# Learn P(pharmacy buys product within the horizon) from past snapshots.
class PurchaseModel:
    # Fit on PURCHASE_TRAINING_SNAPSHOTS snapshots, each horizon days apart,
    # the latest one's labels being the last horizon days of the training
    # data. Only PURCHASE_NEGATIVE_SAMPLE of the pairs not bought are kept,
    # which keeps training fast and does not change the ranking.
    # target="next_order" instead learns what the pharmacy's next order will
    # contain, on the pharmacies that ordered within the horizon.
    def __init__(self, train_data, reference_date, product_to_generic,
                 horizon=PURCHASE_HORIZON_DAYS, snapshots=PURCHASE_TRAINING_SNAPSHOTS,
                 negative_sample=PURCHASE_NEGATIVE_SAMPLE, seed=42, target="horizon",
                 popular=None, neighbor_dict=None):
        self.horizon = horizon
        self.product_to_generic = product_to_generic
        self.popular = PURCHASE_POPULAR_CANDIDATES if popular is None else popular
        self.neighbor_dict = neighbor_dict
        self.negative_sample = negative_sample
        days = purchase_days(train_data)
        reference = pd.Timestamp(reference_date).normalize()
        rng = np.random.default_rng(seed)
        frames, labels = [], []
        for step in range(1, snapshots + 1):
            as_of = reference - pd.Timedelta(days=horizon * step)
            features = build_features(days, as_of, product_to_generic, popular=self.popular,
                                      neighbor_dict=neighbor_dict)
            if features.empty:
                continue
            if target == "next_order":
                pairs, ordered = next_order_pairs(days, as_of, horizon)
                label = features.index.isin(pairs)
                eligible = features.index.get_level_values("MainAccount_ID").isin(list(ordered))
            else:
                label = features.index.isin(bought_pairs(days, as_of, horizon))
                eligible = np.ones(len(label), dtype=bool)
            keep = eligible & (label | (rng.random(len(label)) < negative_sample))
            frames.append(features[keep])
            labels.append(label[keep])
        self.classifier = None
        if frames and len(set(np.concatenate(labels))) == 2:
            self.classifier = HistGradientBoostingClassifier(
                max_iter=300, learning_rate=0.1, max_leaf_nodes=63,
                early_stopping=False, random_state=seed)
            self.classifier.fit(pd.concat(frames).to_numpy(), np.concatenate(labels))

    # Return every candidate pair at as_of, indexed by pharmacy and product,
    # with its purchase "probability", whether the pharmacy "owned" (bought)
    # the product, and the days since it last bought the product's generic and
    # its median gap between those purchases (NaN when unknown). The classifier
    # saw only a sample of the negatives, so its odds are scaled back by it.
    def predict(self, days, as_of):
        features = build_features(days, as_of, self.product_to_generic, popular=self.popular,
                                  neighbor_dict=self.neighbor_dict)
        frame = pd.DataFrame({"owned": features["owns_product"] > 0,
                              "generic_days_since_last": features["generic_days_since_last"],
                              "generic_median_gap": features["generic_median_gap"]},
                             index=features.index)
        if self.classifier is None or features.empty:
            frame.insert(0, "probability", 0.0)
            return frame
        odds = self.classifier.predict_proba(features.to_numpy())[:, 1]
        odds = odds / np.clip(1 - odds, 1e-9, None) * self.negative_sample
        frame.insert(0, "probability", odds / (1 + odds))
        return frame


# Return the products bought by the most pharmacies in the 90 days up to as_of,
# most first; with counts=True, a Series of those pharmacy counts by product.
def popular_products(days, as_of, allowed=None, limit=PURCHASE_POPULAR_CANDIDATES, counts=False):
    as_of = pd.Timestamp(as_of).normalize()
    recent = days[(days["CreateDate"] <= as_of) & (days["CreateDate"] > as_of - pd.Timedelta(days=90))]
    if allowed is not None:
        recent = recent[recent["ProductMain_ID"].isin(allowed)]
    totals = recent.groupby("ProductMain_ID")["MainAccount_ID"].nunique().reset_index(name="n")
    totals = totals.sort_values(["n", "ProductMain_ID"], ascending=[False, True]).head(limit)
    if counts:
        return totals.set_index("ProductMain_ID")["n"]
    return totals["ProductMain_ID"].tolist()


# A pharmacy's predicted purchases at one date, for the engines: per pharmacy
# the recommendable candidate products, most probable first, and the popular
# products used to fill lists for pharmacies with little history.
class PurchaseScores:
    # Index the predictions of model at as_of, limited to the recommendable
    # products of generic_to_products.
    def __init__(self, model, train_data, as_of, generic_to_products):
        self.as_of = pd.Timestamp(as_of).normalize()
        self.product_to_generic = {p: g for g, products in generic_to_products.items()
                                   for p in products}
        allowed = set(self.product_to_generic)
        days = purchase_days(train_data)
        frame = model.predict(days, as_of).reset_index()
        frame = frame[frame["ProductMain_ID"].isin(allowed)]
        frame = frame.sort_values(["MainAccount_ID", "probability", "ProductMain_ID"],
                                  ascending=[True, False, True], ignore_index=True)
        # Compact arrays (a few bytes per candidate) and each pharmacy's slice
        # of them, instead of millions of Python objects.
        self._product = frame["ProductMain_ID"].to_numpy()
        self._probability = frame["probability"].to_numpy(dtype="float32")
        self._owned = frame["owned"].to_numpy(dtype=bool)
        self._since = frame["generic_days_since_last"].to_numpy(dtype="float32")
        self._gap = frame["generic_median_gap"].to_numpy(dtype="float32")
        pharmacies = frame["MainAccount_ID"].to_numpy()
        starts = np.flatnonzero(np.r_[True, pharmacies[1:] != pharmacies[:-1]]) if len(frame) else []
        ends = list(starts[1:]) + [len(frame)] if len(frame) else []
        self.by_pharmacy = {pharmacies[s].item(): (int(s), int(e)) for s, e in zip(starts, ends)}
        del frame
        counts = popular_products(days, as_of, allowed, limit=1000, counts=True)
        self.popular = list(counts.index)
        # Share of the most popular product's pharmacies, for explanations.
        self.popular_share = (counts / counts.iloc[0]).to_dict() if len(counts) else {}

    # Return one row per generic for a pharmacy, most probable first: its best
    # product and probability, whether the pharmacy owns that product, the
    # days since it last bought the generic and its median purchase gap.
    # Generics in exclude are skipped; own_only keeps the pharmacy's own products.
    def generics(self, pharmacy_id, exclude=(), own_only=False, min_probability=0.0):
        seen, rows = set(exclude), []
        start, end = self.by_pharmacy.get(pharmacy_id, (0, 0))
        for i in range(start, end):
            probability = float(self._probability[i])
            if probability < min_probability:
                break
            owned = bool(self._owned[i])
            if own_only and not owned:
                continue
            product = self._product[i].item()
            generic = self.product_to_generic[product]
            if generic in seen:
                continue
            seen.add(generic)
            rows.append({"generic_id": generic, "product_id": product, "probability": probability,
                         "owned": owned, "days_since_last": float(self._since[i]),
                         "median_gap": float(self._gap[i])})
        return rows

    # Return the popular products whose generics are not in exclude, most popular first.
    def popular_fill(self, exclude=()):
        seen = set(exclude)
        for product in self.popular:
            generic = self.product_to_generic[product]
            if generic not in seen:
                seen.add(generic)
                yield {"generic_id": generic, "product_id": product,
                       "popularity": self.popular_share.get(product, 0.0)}
