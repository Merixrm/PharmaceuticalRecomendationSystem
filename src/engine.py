"""Train the product-level engine and answer homepage, reminder and basket requests.

ProductEngine trains the purchase model (src/ranker.py) and the basket model
(src/basket.py) on the same past snapshots, then scores every candidate at
the reference date (the last sale). Requests only read the stored scores, or
score a few dozen basket candidates, so they take milliseconds.

Every returned row carries its reasons: the feature groups that raised its
score most (at most REASON_LIMIT, and always at least one), each with its
share of the positive contributions and the figures that back it.
"""

import ctypes
import gc

import numpy as np
import pandas as pd

from basket import BasketIndex, BasketRanker, basket_candidates, basket_features, basket_rows
from config import (
    RANK_HORIZON_DAYS,
    RANK_LOOKBACK_DAYS,
    RANK_TRAINING_SNAPSHOTS,
    REASON_LIMIT,
    REASON_MIN_CONTRIBUTION,
    REMINDER_LIMIT,
    REMINDER_MIN_DUE_RATIO,
    REMINDER_MIN_PROBABILITY,
    REMINDER_MIN_PURCHASES,
    UPCOMING_DAYS,
    UPCOMING_LIMIT,
    UPCOMING_MIN_PROBABILITY,
)
from ranker import KEYS, PurchaseRanker, Snapshot, purchase_days, purchase_rows

SALES_KEYS = ["SalesOrders_ID", "MainAccount_ID", "ProductMain_ID", "CreateDate"]


# Free unreferenced objects and hand the freed heap back to the system
# (glibc keeps it otherwise, and the training peaks would add up).
def release_memory():
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


# Return the invoices of the RANK_LOOKBACK_DAYS up to as_of.
def _window(data, as_of):
    return data[(data["CreateDate"] <= as_of + pd.Timedelta(days=1))
                & (data["CreateDate"] > as_of - pd.Timedelta(days=RANK_LOOKBACK_DAYS))]


# Return a float, or None for a missing value.
def _value(value):
    value = float(value)
    return None if np.isnan(value) else value


# The trained engine and its predictions at the reference date.
class ProductEngine:
    # Train on the sales rows (SALES_KEYS columns). allowed limits the
    # products that may be recommended; reference_date defaults to the last sale.
    # feedback holds the website's events (FeedbackStore.events()), used as
    # features when FEEDBACK_IN_MODEL is on.
    def __init__(self, data, neighbor_dict, allowed=None, reference_date=None,
                 snapshots=RANK_TRAINING_SNAPSHOTS, horizon=RANK_HORIZON_DAYS, seed=42,
                 verbose=False, feedback=None):
        data = data[SALES_KEYS].copy()
        data["CreateDate"] = pd.to_datetime(data["CreateDate"])
        days = purchase_days(data)
        reference = pd.Timestamp(reference_date if reference_date is not None
                                 else data["CreateDate"].max()).normalize()
        rng = np.random.default_rng(seed)
        purchase, basket = ([], []), ([], [])
        for step in range(1, snapshots + 1):
            as_of = reference - pd.Timedelta(days=horizon * step)
            snapshot = Snapshot(days, as_of, neighbor_dict, allowed, horizon, feedback=feedback)
            for rows, (frame, label) in (
                    (purchase, purchase_rows(snapshot, days, rng, horizon)),
                    (basket, basket_rows(snapshot, BasketIndex(_window(data, as_of)), data, rng,
                                         allowed, horizon=horizon, seed=seed + step))):
                rows[0].append(frame)
                rows[1].append(label)
            if verbose:
                print(f"  snapshot {as_of.date()}: {len(purchase[1][-1]):,} purchase rows, "
                      f"{len(basket[1][-1]):,} basket rows", flush=True)
            del snapshot
            release_memory()
        self.purchase = PurchaseRanker(*purchase, seed=seed)
        self.basket = BasketRanker(*basket, seed=seed)
        del purchase, basket
        release_memory()

        self.reference_date = reference
        self.allowed = allowed
        self.snapshot = Snapshot(days, reference, neighbor_dict, allowed, horizon, feedback=feedback)
        self.index = BasketIndex(_window(data, reference))
        features = self.snapshot.features
        probability = self.purchase.probability(features)
        pharmacies = features.index.get_level_values("MainAccount_ID").to_numpy()
        order = np.lexsort((-probability, pharmacies))
        # The candidates of each pharmacy, most probable first, as one slice
        # of compact arrays.
        self.features = features.iloc[order]
        self.snapshot.features = None  # kept once, in candidate order
        self._probability = probability[order].astype("float32")
        self._product = self.features.index.get_level_values("ProductMain_ID").to_numpy()
        pharmacies = pharmacies[order]
        starts = np.flatnonzero(np.r_[True, pharmacies[1:] != pharmacies[:-1]]) if len(order) else []
        ends = list(starts[1:]) + [len(order)] if len(order) else []
        self.by_pharmacy = {pharmacies[s].item(): (int(s), int(e)) for s, e in zip(starts, ends)}
        popular = self.snapshot.product["pharmacies_90"].sort_values(ascending=False)
        self.popular = [p for p in popular.index if allowed is None or p in allowed][:200]

    # ------------------------------------------------------------------
    # Requests
    # ------------------------------------------------------------------

    # Return the whole days from the reference date to as_of (default today), at least 0.
    def elapsed(self, as_of=None):
        as_of = pd.Timestamp.now() if as_of is None else pd.Timestamp(as_of)
        return max(0, (as_of.normalize() - self.reference_date).days)

    # Return up to limit reminders for the pharmacy's own products that it buys
    # regularly (REMINDER_MIN_PURCHASES purchase days), that are due at as_of
    # (default today; REMINDER_MIN_DUE_RATIO of its usual gap passed) and that
    # the model gives at least REMINDER_MIN_PROBABILITY of being bought within
    # the horizon; most probable first. available(product) filters products.
    def reminders(self, pharmacy_id, limit=REMINDER_LIMIT, available=None, exclude=(), as_of=None):
        start, end = self.by_pharmacy.get(pharmacy_id, (0, 0))
        skip, rows = set(exclude), []
        elapsed = self.elapsed(as_of)
        for i in range(start, end):
            if len(rows) >= limit or self._probability[i] < REMINDER_MIN_PROBABILITY:
                break
            product = self._product[i].item()
            row = self.features.iloc[i]
            if (product in skip or row["days"] < REMINDER_MIN_PURCHASES
                    or not (row["days_since_last"] + elapsed) / row["median_gap"] >= REMINDER_MIN_DUE_RATIO
                    or (available is not None and not available(product))):
                continue
            rows.append(i)
        return self._with_cycle(pharmacy_id, self._rows(pharmacy_id, rows, "reorder", elapsed), elapsed)

    # Return up to limit of the pharmacy's regularly bought products (as for
    # reminders) that are due within the next `within` days or became due less
    # than one usual gap ago, soonest due first: the reorder page's "coming
    # up" list beside the reminders (pass the reminders as exclude).
    # Products the model gives less than min_probability are left out.
    def upcoming(self, pharmacy_id, limit=UPCOMING_LIMIT, available=None, exclude=(), as_of=None,
                 within=UPCOMING_DAYS, min_probability=UPCOMING_MIN_PROBABILITY):
        start, end = self.by_pharmacy.get(pharmacy_id, (0, 0))
        elapsed = self.elapsed(as_of)
        own = self.features.iloc[start:end]
        gap = own["median_gap"].to_numpy()
        until = gap - (own["days_since_last"].to_numpy() + elapsed)
        with np.errstate(invalid="ignore"):
            keep = ((own["days"].to_numpy() >= REMINDER_MIN_PURCHASES) & (until <= within)
                    & (until > -gap) & (self._probability[start:end] >= min_probability))
        skip, rows = set(exclude), []
        for k in np.flatnonzero(keep)[np.argsort(until[keep], kind="stable")]:
            product = self._product[start + k].item()
            if product in skip or (available is not None and not available(product)):
                continue
            rows.append(start + int(k))
            if len(rows) >= limit:
                break
        return self._with_cycle(pharmacy_id, self._rows(pharmacy_id, rows, "upcoming", elapsed), elapsed)

    # Add the buying cycle of each row's product to the rows: its last
    # purchase, due date, usual gap, days overdue (0 when not yet due), days
    # until due (negative when overdue) and purchase days.
    def _with_cycle(self, pharmacy_id, result, elapsed):
        today = self.reference_date + pd.Timedelta(days=elapsed)
        for item in result:
            row = self.features.loc[(pharmacy_id, item["product_id"])]
            last = self.reference_date - pd.Timedelta(days=float(row["days_since_last"]))
            due = last + pd.Timedelta(days=float(row["median_gap"]))
            item.update({"last_purchase_date": last, "due_date": due,
                         "interval_days": float(row["median_gap"]),
                         "overdue_days": max(0, (today - due).days),
                         "days_until_due": (due - today).days,
                         "purchases": int(row["days"])})
        return result

    # Return up to top_n regular suggestions, most probable first, leaving out
    # exclude and products not available. Pharmacies with few or no candidates
    # are filled with the most widely bought products, scored by the model.
    # without_cycle leaves out the products the pharmacy buys on a cycle of
    # its own (REMINDER_MIN_PURCHASES purchase days), which belong with the
    # reorder reminders and their "coming up" list. (A model trained on the
    # other products only ranked them no better on the hold-out.)
    def homepage(self, pharmacy_id, top_n=10, available=None, exclude=(), as_of=None,
                 without_cycle=False):
        start, end = self.by_pharmacy.get(pharmacy_id, (0, 0))
        skip, rows = set(exclude), []
        days = self.features["days"].to_numpy()
        for i in range(start, end):
            if len(rows) >= top_n:
                break
            product = self._product[i].item()
            if (product not in skip and (available is None or available(product))
                    and not (without_cycle and days[i] >= REMINDER_MIN_PURCHASES)):
                rows.append(i)
        elapsed = self.elapsed(as_of)
        result = self._rows(pharmacy_id, rows, "regular", elapsed)
        if len(result) < top_n:
            seen = skip | {item["product_id"] for item in result}
            extra = [p for p in self.popular if p not in seen
                     and (available is None or available(p))][:3 * top_n]
            result += self._score_pairs(pharmacy_id, extra, top_n - len(result), elapsed,
                                        without_cycle)
        return result

    # Return up to top_n products to add to the basket, most probable first.
    def cross_sell(self, pharmacy_id, basket, top_n=10, available=None, exclude=(), as_of=None):
        basket = [int(p) for p in basket]
        skip = set(exclude) | set(basket)
        candidates = [c for c in basket_candidates(self.index, self.snapshot, pharmacy_id, basket)
                      if c not in skip and (self.allowed is None or c in self.allowed)
                      and (available is None or available(c))]
        if not candidates:
            return self.homepage(pharmacy_id, top_n, available, skip, as_of)
        features = basket_features(self.index, self.snapshot, pharmacy_id, basket, candidates)
        probability = self.basket.probability(features)
        order = np.argsort(-probability, kind="stable")[:top_n]
        chosen = features.iloc[order]
        reasons = self._reasons(self.basket, chosen, pharmacy_id, self.elapsed(as_of), basket)
        return [{"product_id": candidates[i], "score": float(probability[i]),
                 "recommendation_type": "regular", "reasons": r}
                for i, r in zip(order, reasons)]

    # ------------------------------------------------------------------
    # Rows and reasons
    # ------------------------------------------------------------------

    # Return the rows at the given positions of the stored candidates.
    def _rows(self, pharmacy_id, positions, kind, elapsed=0):
        if not positions:
            return []
        chosen = self.features.iloc[positions]
        reasons = self._reasons(self.purchase, chosen, pharmacy_id, elapsed)
        return [{"product_id": self._product[i].item(), "score": float(self._probability[i]),
                 "recommendation_type": kind, "reasons": r}
                for i, r in zip(positions, reasons)]

    # Score products the pharmacy has no stored candidate for and return the
    # best limit of them.
    def _score_pairs(self, pharmacy_id, products, limit, elapsed=0, without_cycle=False):
        if not products or limit <= 0:
            return []
        features = self.snapshot.features_for(
            pd.MultiIndex.from_arrays([[pharmacy_id] * len(products), products], names=KEYS))
        probability = self.purchase.probability(features)
        if without_cycle:
            probability = np.where(features["days"].to_numpy() >= REMINDER_MIN_PURCHASES, -1, probability)
        order = [i for i in np.argsort(-probability, kind="stable") if probability[i] >= 0][:limit]
        reasons = self._reasons(self.purchase, features.iloc[order], pharmacy_id, elapsed)
        return [{"product_id": products[i], "score": float(probability[i]),
                 "recommendation_type": "regular", "reasons": r}
                for i, r in zip(order, reasons)]

    # Return, per row of features, its reasons: the groups whose contribution
    # is at least REASON_MIN_CONTRIBUTION (the largest one at least), largest
    # first, at most REASON_LIMIT, as {"code", "share", "values"}. elapsed
    # days since the reference date are added to the days since a purchase.
    def _reasons(self, model, features, pharmacy_id, elapsed=0, basket=None):
        if features.empty:
            return []
        contributions = model.contributions(features)
        result = []
        for (_, product), row, values in zip(features.index, features.to_dict("records"),
                                             contributions.to_numpy()):
            # A product the pharmacy never bought has no buying cycle or
            # frequency of its own to name, and one it bought on fewer than
            # REMINDER_MIN_PURCHASES days has no real cycle: the cycle's share
            # is then counted as its purchase frequency.
            names = list(contributions.columns)
            if "cycle" in names and "frequency" in names and 0 < row["days"] < REMINDER_MIN_PURCHASES:
                values = values.copy()
                values[names.index("frequency")] += max(values[names.index("cycle")], 0)
                values[names.index("cycle")] = -np.inf
            order = [k for k in np.argsort(-values)
                     if row["days"] > 0 or names[k] not in ("cycle", "frequency")]
            order = [k for k in order if np.isfinite(values[k])]
            chosen = [k for k in order if values[k] >= REASON_MIN_CONTRIBUTION][:REASON_LIMIT]
            chosen = chosen or order[:1]
            total = sum(max(values[k], 0) for k in chosen)
            result.append([{"code": contributions.columns[k],
                            "share": max(float(values[k]), 0) / total if total > 0 else 1 / len(chosen),
                            "values": self._reason_values(contributions.columns[k], row,
                                                          pharmacy_id, product, elapsed, basket)}
                           for k in chosen])
        return result

    # Return the figures that back one reason.
    def _reason_values(self, code, row, pharmacy_id, product_id, elapsed, basket):
        if code == "cycle":
            since = _value(row["days_since_last"])
            return {"interval_days": _value(row["median_gap"]),
                    "days_since_last": None if since is None else since + elapsed}
        if code == "frequency":
            return {"purchases": int(row["days"]), "purchases_90": int(row["days_90"])}
        if code == "similar":
            return {"share": float(row["similar_share"])}
        if code == "persona":
            persona, share = self.snapshot.profiles.best_persona(pharmacy_id, product_id)
            return {"persona": persona, "share": share}
        if code == "neighbors":
            return {"share": _value(row["neighbor_share_90"]),
                    "neighbors": int(row["active_neighbors_90"])}
        if code == "popularity":
            return {"pharmacies": int(row["pharmacies_90"]), "trend": _value(row["trend"])}
        if code == "feedback":
            return {"own_vote": _value(row["own_vote"]), "like_share": _value(row["like_share"])}
        if code == "season":
            return {"lift": _value(row["season_lift"])}
        if code == "basket":
            partner, share, lift = self.index.best_partner(basket or [], product_id)
            return {"product": None if partner is None else int(partner), "share": share, "lift": lift}
        if code == "rules":
            products, confidence = self.index.best_rule(basket or [], product_id)
            return {"products": [int(p) for p in products], "confidence": confidence}
        return {}

    # Return the IDs of a persona's most typical products.
    def persona_products(self, persona, limit=30):
        return [int(p) for p in self.snapshot.profiles.persona_products(persona, limit)]
