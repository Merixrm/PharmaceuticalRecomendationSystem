"""Predict which products each pharmacy buys next, by product ID, with reasons.

The engine works on product IDs only (no generic codes or categories), so it
fits any product catalog. For every pharmacy it gathers candidate products:

- the products it bought in the last RANK_LOOKBACK_DAYS,
- the RANK_POPULAR_CANDIDATES products bought by the most pharmacies,
- the RANK_SIMILAR_CANDIDATES products most bought by its similar pharmacies
  and the RANK_PERSONA_CANDIDATES products that best fit its personas
  (src/profiles.py) that it did not buy.

A gradient-boosted classifier learns from past snapshots whether a candidate
is bought within RANK_HORIZON_DAYS. Its features come in groups (FEATURE_GROUPS):
the pharmacy's own buying cycle and frequency, similar pharmacies, personas,
nearby pharmacies, overall popularity and its trend, and the season. A
recommendation's reasons are the groups that raise its score most: each
group is set to "no signal" in turn and the drop in the predicted log-odds
is its contribution, so the reasons are what the model actually used.
"""

import functools

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import ThreadpoolController

from config import (
    FEEDBACK_IN_MODEL,
    FEEDBACK_WINDOW_DAYS,
    RANK_HORIZON_DAYS,
    RANK_LOOKBACK_DAYS,
    RANK_NEGATIVE_SAMPLE,
    RANK_PERSONA_CANDIDATES,
    RANK_POPULAR_CANDIDATES,
    RANK_SIMILAR_CANDIDATES,
)
from profiles import PharmacyProfiles

KEYS = ["MainAccount_ID", "ProductMain_ID"]

# Feature groups; a group's features are replaced by NO_SIGNAL to measure its
# contribution. "context" describes the pharmacy and is never a reason.
FEATURE_GROUPS = {
    "cycle": ["days_since_last", "median_gap", "gap_cv", "due_ratio"],
    "frequency": ["days", "days_30", "days_90", "days_180", "days_since_first", "lines_90",
                  "own_share_90"],
    "similar": ["similar_share"],
    "persona": ["persona_fit"],
    "neighbors": ["neighbor_share_90"],
    "popularity": ["pharmacies_90", "pharmacies_30", "trend", "product_age"],
    "season": ["season_lift"],
    "context": ["pharmacy_days_90", "pharmacy_products_90", "active_neighbors_90"],
}
# What the website's users did with earlier suggestions (src/feedback.py):
# the pharmacy's own vote on the product (+1 like, -1 dislike), how often it
# was shown to the pharmacy, and over all pharmacies the share of likes among
# the votes and of clicks and additions to the order among the impressions.
FEEDBACK_FEATURES = ["own_vote", "own_impressions", "like_share", "engagement"]
if FEEDBACK_IN_MODEL:
    FEATURE_GROUPS["feedback"] = FEEDBACK_FEATURES
FEATURES = [name for names in FEATURE_GROUPS.values() for name in names]
REASON_GROUPS = [group for group in FEATURE_GROUPS if group != "context"]


# Return one row per pharmacy, product and purchase day with its invoice lines.
def purchase_days(data):
    days = data[KEYS + ["CreateDate"]].dropna().copy()
    days["CreateDate"] = pd.to_datetime(days["CreateDate"]).dt.normalize()
    return days.groupby(KEYS + ["CreateDate"]).size().rename("lines").reset_index()


# Describe how each pharmacy bought each product up to as_of.
def _history(past, as_of):
    past = past.sort_values(KEYS + ["CreateDate"])
    age = (as_of - past["CreateDate"]).dt.days
    past = past.assign(age=age, gap=past.groupby(KEYS)["CreateDate"].diff().dt.days,
                       recent_30=age < 30, recent_90=age < 90, recent_180=age < 180,
                       lines_recent=past["lines"].where(age < 90, 0))
    grouped = past.groupby(KEYS)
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


# Return per product its number of buying pharmacies in (as_of - end, as_of - start].
def _buyers(days, as_of, start, end):
    window = days[(days["CreateDate"] <= as_of - pd.Timedelta(days=start))
                  & (days["CreateDate"] > as_of - pd.Timedelta(days=end))]
    return window.groupby("ProductMain_ID")["MainAccount_ID"].nunique()


# Return each product's seasonal lift at as_of: its buying pharmacies in the
# horizon starting at the same date a year earlier against its average over
# that year (NaN without a full year of data or with too few buyers).
def _season_lift(days, as_of, horizon, first_date):
    if as_of - pd.Timedelta(days=365) < first_date:
        return pd.Series(dtype=float)
    year = days[(days["CreateDate"] > as_of - pd.Timedelta(days=365)) & (days["CreateDate"] <= as_of)]
    total = year.groupby("ProductMain_ID").size()
    same = days[(days["CreateDate"] > as_of - pd.Timedelta(days=365))
                & (days["CreateDate"] <= as_of - pd.Timedelta(days=365 - horizon))]
    same = same.groupby("ProductMain_ID").size()
    expected = total * horizon / 365
    lift = (same.reindex(total.index).fillna(0) + 1) / (expected + 1)
    return lift[total >= 12]


# Sparse pharmacy-by-pharmacy adjacency of the geographic neighbors and its index.
def _adjacency(neighbor_dict, pharmacies):
    index = pd.Index(sorted(set(neighbor_dict) | set(pharmacies)))
    rows, columns = [], []
    for pharmacy, neighbors in neighbor_dict.items():
        known = index.get_indexer(neighbors)
        known = known[known >= 0]
        rows += [index.get_loc(pharmacy)] * len(known)
        columns += list(known)
    matrix = sparse.csr_matrix((np.ones(len(rows), np.float32), (rows, columns)),
                               shape=(len(index), len(index)))
    return matrix, index


# The candidate pairs at one date and the tables their features are read from.
class Snapshot:
    # Build the candidates and the feature tables at as_of from the purchase
    # days up to it; features holds the FEATURES of every candidate.
    # feedback holds the website's events (FeedbackStore.events()) when the
    # model uses them (FEEDBACK_IN_MODEL).
    def __init__(self, days, as_of, neighbor_dict, allowed=None, horizon=RANK_HORIZON_DAYS,
                 lookback=RANK_LOOKBACK_DAYS, feedback=None):
        self.as_of = as_of = pd.Timestamp(as_of).normalize()
        self._feedback = _feedback_tables(feedback, as_of) if FEEDBACK_IN_MODEL else None
        past = days[(days["CreateDate"] <= as_of)
                    & (days["CreateDate"] > as_of - pd.Timedelta(days=lookback))]
        self.profiles = PharmacyProfiles(days, as_of)
        self.own = _history(past, as_of).astype("float32")
        recent = past[past["CreateDate"] > as_of - pd.Timedelta(days=90)]
        self.pharmacy = pd.DataFrame({
            "pharmacy_days_90": recent.groupby("MainAccount_ID")["CreateDate"].nunique(),
            "pharmacy_products_90": recent.groupby("MainAccount_ID")["ProductMain_ID"].nunique()})
        pharmacies_90 = recent.groupby("ProductMain_ID")["MainAccount_ID"].nunique()
        p30 = _buyers(days, as_of, 0, 30)
        before = _buyers(days, as_of, 30, 90)
        first_sale = days[days["CreateDate"] <= as_of].groupby("ProductMain_ID")["CreateDate"].min()
        self.product = pd.DataFrame({"pharmacies_90": pharmacies_90, "pharmacies_30": p30,
                                     "before": before}).reindex(first_sale.index).fillna(0)
        self.product["trend"] = (self.product["pharmacies_30"] + 1) / (self.product.pop("before") / 2 + 1)
        self.product["product_age"] = (as_of - first_sale).dt.days
        self.product["season_lift"] = _season_lift(days, as_of, horizon, days["CreateDate"].min())
        self._index_neighbors(recent, neighbor_dict)

        active = recent["MainAccount_ID"].unique()
        candidates = [self.own.index,
                      pd.MultiIndex.from_product(
                          [active, pharmacies_90.sort_values(ascending=False).index[:RANK_POPULAR_CANDIDATES]],
                          names=KEYS),
                      self.profiles.top_unbought("similar_share", RANK_SIMILAR_CANDIDATES),
                      self.profiles.top_unbought("persona_fit", RANK_PERSONA_CANDIDATES)]
        index = candidates[0]
        for extra in candidates[1:]:
            index = index.union(extra)
        if allowed is not None:
            index = index[index.get_level_values("ProductMain_ID").isin(allowed)]
        self.features = self.features_for(index)

    # Return the FEATURES of any pharmacy-product pairs (a MultiIndex of KEYS).
    def features_for(self, index):
        features = self.own.reindex(index)
        pharmacies = index.get_level_values("MainAccount_ID").to_numpy()
        products = index.get_level_values("ProductMain_ID").to_numpy()
        for name in ("days", "days_30", "days_90", "days_180", "lines_90"):
            features[name] = features[name].fillna(0)
        for name, values in self.pharmacy.reindex(pharmacies).fillna(0).items():
            features[name] = values.to_numpy()
        features["own_share_90"] = (features["days_90"]
                                    / features["pharmacy_days_90"].replace(0, np.nan)).fillna(0)
        features["persona_fit"], features["similar_share"] = self.profiles.pair_scores(
            pharmacies, products)
        product = self.product.reindex(products)
        for name in ("pharmacies_90", "pharmacies_30", "trend", "product_age", "season_lift"):
            features[name] = product[name].to_numpy()
        features["pharmacies_90"] = features["pharmacies_90"].fillna(0)
        features["pharmacies_30"] = features["pharmacies_30"].fillna(0)
        self._add_neighbors(features, pharmacies, products)
        if FEEDBACK_IN_MODEL:
            self._add_feedback(features, index)
        return features[FEATURES].astype("float32")

    # Add the FEEDBACK_FEATURES of each pair (0 or NaN without events).
    def _add_feedback(self, features, index):
        own, product = self._feedback or (None, None)
        for name in ("own_vote", "own_impressions"):
            features[name] = 0.0 if own is None else own[name].reindex(index).fillna(0).to_numpy()
        for name in ("like_share", "engagement"):
            features[name] = (np.nan if product is None else
                              product[name].reindex(index.get_level_values("ProductMain_ID")).to_numpy())

    # Count, for every pharmacy, its active geographic neighbors and how many
    # of them bought each product in the last 90 days (recent).
    def _index_neighbors(self, recent, neighbor_dict):
        adjacency, self._neighbor_index = _adjacency(neighbor_dict, recent["MainAccount_ID"].unique())
        index = self._neighbor_index
        self._neighbor_codes = codes = pd.Index(recent["ProductMain_ID"].unique())
        pairs = recent[KEYS].drop_duplicates()
        bought = sparse.csr_matrix(
            (np.ones(len(pairs), np.float32),
             (index.get_indexer(pairs["MainAccount_ID"]), codes.get_indexer(pairs["ProductMain_ID"]))),
            shape=(len(index), len(codes)))
        active = np.zeros(len(index), np.float32)
        active[index.get_indexer(pairs["MainAccount_ID"].unique())] = 1
        self._active_neighbors = adjacency @ active
        self._neighbor_buyers = (adjacency @ bought).tocsr()

    # Add the share of the active neighbors that bought each pair's product, and their number.
    def _add_neighbors(self, features, pharmacies, products):
        row = self._neighbor_index.get_indexer(pharmacies)
        column = self._neighbor_codes.get_indexer(products)
        valid = (row >= 0) & (column >= 0)
        buyers = np.zeros(len(row), np.float32)
        if valid.any():
            buyers[valid] = np.asarray(self._neighbor_buyers[row[valid], column[valid]]).ravel()
        count = np.where(row >= 0, self._active_neighbors[np.clip(row, 0, None)], 0)
        features["active_neighbors_90"] = count
        with np.errstate(divide="ignore", invalid="ignore"):
            features["neighbor_share_90"] = np.where(count > 0, buyers / count, np.nan)


# Return the feedback tables at as_of from the events of the
# FEEDBACK_WINDOW_DAYS before it: per pharmacy and product its latest vote
# and impressions, and per product its share of likes among the votes and of
# clicks and additions among at least 20 impressions. None without events.
def _feedback_tables(events, as_of):
    if events is None or events.empty:
        return None
    end = as_of + pd.Timedelta(days=1)
    events = events[(events["created_at"] < end)
                    & (events["created_at"] >= end - pd.Timedelta(days=FEEDBACK_WINDOW_DAYS))]
    events = events.rename(columns={"pharmacy_id": "MainAccount_ID", "product_id": "ProductMain_ID"})
    votes = events[events["event"].isin(["like", "dislike", "clear"])].sort_values("created_at")
    latest = votes.groupby(KEYS)["event"].last()
    own = pd.DataFrame({"own_vote": latest.map({"like": 1.0, "dislike": -1.0, "clear": 0.0})})
    shown = events[events["event"] == "impression"].groupby(KEYS).size()
    own = own.join(shown.rename("own_impressions"), how="outer").fillna(0)
    counts = events.pivot_table(index="ProductMain_ID", columns="event", aggfunc="size", fill_value=0)
    count = lambda name: counts[name] if name in counts else pd.Series(0, index=counts.index)
    voted = count("like") + count("dislike")
    impressions = count("impression")
    product = pd.DataFrame({
        "like_share": (count("like") / voted).where(voted > 0),
        "engagement": ((count("click") + count("add_to_cart")) / impressions).where(impressions >= 20)})
    return own, product


# Return the pharmacy-product pairs bought in (start, start + horizon days].
def bought_pairs(days, start, horizon=RANK_HORIZON_DAYS):
    start = pd.Timestamp(start).normalize()
    window = days[(days["CreateDate"] > start)
                  & (days["CreateDate"] <= start + pd.Timedelta(days=horizon))]
    return pd.MultiIndex.from_frame(window[KEYS].drop_duplicates())


# Return the sampled training rows of one snapshot: its candidates, labeled
# by whether they were bought in the horizon after it, keeping only
# negative_sample of the pairs not bought.
def purchase_rows(snapshot, days, rng, horizon=RANK_HORIZON_DAYS,
                  negative_sample=RANK_NEGATIVE_SAMPLE):
    features = snapshot.features
    label = features.index.isin(bought_pairs(days, snapshot.as_of, horizon))
    keep = label | (rng.random(len(label)) < negative_sample)
    return features[keep], label[keep]


# Predictions of at most this many rows run on one thread (see _predict).
SINGLE_THREAD_ROWS = 500


# The thread pools of the loaded libraries, found once: looking them up
# costs about a millisecond, switching a limit with them microseconds.
@functools.cache
def _threads():
    return ThreadpoolController()


# A gradient-boosted classifier over grouped features that explains each
# prediction by its groups. It is trained on a sample of the negatives;
# predicted odds are scaled back by that sample.
class GroupClassifier:
    # Fit on the training frames (columns: the names of features) and labels.
    # With too little data (no rows, or only one label) there is no
    # classifier and the fallback feature alone ranks, as its own reason.
    def __init__(self, frames, labels, features, groups, reasons, fallback,
                 negative_sample=RANK_NEGATIVE_SAMPLE, seed=42):
        self.features, self.groups, self.reasons = features, groups, reasons
        self.fallback = fallback
        self.negative_sample = negative_sample
        frames = [frame for frame in frames if len(frame)]
        train = pd.concat(frames)[features] if frames else pd.DataFrame(columns=features, dtype=float)
        label = np.concatenate([l for l in labels if len(l)]) if frames else np.zeros(0, bool)
        self.typical = train[[n for g in ("popularity", "season") for n in groups[g]]].median()
        # A column with no value at all (the season, without a year of data)
        # can't be binned; it is read as 0 for training only.
        train = train.fillna({name: 0.0 for name in features if train[name].isna().all()})
        self.classifier = None
        if len(set(label)) == 2:
            self.classifier = HistGradientBoostingClassifier(
                max_iter=400, learning_rate=0.08, max_leaf_nodes=63, l2_regularization=1.0,
                early_stopping=False, random_state=seed)
            self.classifier.fit(train.to_numpy(), label)

    # Return the classifier's probability of each row of values. A few
    # hundred rows (one pharmacy's list and its reason variants) run on one
    # thread: starting the OpenMP threads for each of the 400 trees costs more
    # than the prediction (about twice the time on 2 cores, more with more).
    # The limit holds for the calling thread only.
    def _predict(self, values):
        if len(values) > SINGLE_THREAD_ROWS:
            return self.classifier.predict_proba(values)[:, 1]
        with _threads().limit(limits=1, user_api="openmp"):
            return self.classifier.predict_proba(values)[:, 1]

    # Return the predicted probability of each row of features.
    def probability(self, features):
        if features.empty:
            return np.zeros(0)
        if self.classifier is None:
            return np.clip(features[self.fallback].fillna(0).to_numpy(), 0, 1)
        odds = self._predict(features[self.features].to_numpy())
        odds = odds / np.clip(1 - odds, 1e-9, None) * self.negative_sample
        return odds / (1 + odds)

    # Return a copy of features with a group set to "no signal": the
    # pharmacy's own history as never bought, popularity and season at their
    # typical (median) values, and other shares and scores as 0.
    def without(self, features, group):
        changed = features.copy()
        for name in self.groups[group]:
            if group in ("cycle", "frequency"):
                changed[name] = 0.0 if name in ("days", "days_30", "days_90", "days_180", "lines_90",
                                                "own_share_90") else np.nan
            elif group in ("popularity", "season"):
                changed[name] = self.typical[name]
            else:
                changed[name] = 0.0
        return changed

    # Return each reason group's contribution to the log-odds of every row:
    # the log-odds minus those with the group set to "no signal".
    def contributions(self, features):
        if self.classifier is None:
            group = next(g for g in self.reasons if self.fallback in self.groups[g])
            return pd.DataFrame({g: features[self.fallback].fillna(0).to_numpy() if g == group
                                 else np.zeros(len(features)) for g in self.reasons},
                                index=features.index)

        # One prediction call for the rows and all their variants.
        frames = [features] + [self.without(features, group) for group in self.reasons]
        values = np.concatenate([frame[self.features].to_numpy() for frame in frames])
        p = np.clip(self._predict(values), 1e-6, 1 - 1e-6)
        logit = np.log(p / (1 - p)).reshape(len(frames), len(features))
        return pd.DataFrame({group: logit[0] - logit[i + 1] for i, group in enumerate(self.reasons)},
                            index=features.index)


# Learn P(pharmacy buys product within RANK_HORIZON_DAYS) from purchase_rows.
class PurchaseRanker(GroupClassifier):
    def __init__(self, frames, labels, negative_sample=RANK_NEGATIVE_SAMPLE, seed=42):
        super().__init__(frames, labels, FEATURES, FEATURE_GROUPS, REASON_GROUPS,
                         "own_share_90", negative_sample, seed)
