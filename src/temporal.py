"""Estimate reorder intervals and score how close purchases are to their expected timing."""

from pathlib import Path
from threading import RLock

import numpy as np
import pandas as pd

from config import (
    MAX_REORDER_OVERDUE_CYCLES,
    MAX_REORDER_REMINDERS,
    MIN_REORDER_PATTERN_SAMPLES,
    MIN_REORDER_REGULARITY,
    PURCHASE_HORIZON_DAYS,
    REORDER_MIN_PROBABILITY,
)
from data_preparation import clean_sales, load_sales


# ---------------------------------------------------------------------------
# Building reorder statistics from train data
# ---------------------------------------------------------------------------

# Learn each pharmacy's own reorder cycle for every generic it buys repeatedly.
def build_reorder_stats(train_data: pd.DataFrame, item_column="ProductMain_ID",
                        min_samples=MIN_REORDER_PATTERN_SAMPLES,
                        min_regularity=MIN_REORDER_REGULARITY) -> dict:
    required = {"MainAccount_ID", item_column, "CreateDate"}
    if not required.issubset(train_data.columns):
        raise ValueError(f"train_data must contain columns: {required}")

    keys = ["MainAccount_ID", item_column]
    purchases = train_data[keys + ["CreateDate"]].copy()
    purchases["CreateDate"] = pd.to_datetime(purchases["CreateDate"]).dt.normalize()
    purchases = purchases.dropna().drop_duplicates().sort_values(keys + ["CreateDate"])

    # A gap is only meaningful between one pharmacy's own consecutive purchases.
    purchases["gap_days"] = purchases.groupby(keys, sort=False)["CreateDate"].diff().dt.days

    gaps = purchases.groupby(keys, sort=False)["gap_days"]
    summary = purchases.groupby(keys, sort=False).agg(
        last_purchase_date=("CreateDate", "max"),
        n_purchases=("CreateDate", "size"),
    )
    summary["expected_reorder_interval"] = gaps.median()
    summary["gap_samples"] = gaps.count()
    mean_gap = gaps.mean()
    summary["regularity_score"] = (1 - gaps.std(ddof=0) / mean_gap).clip(0, 1)
    # Too few purchases or too erratic timing is not a reliable signal to
    # interrupt a pharmacy with, so such pairs never produce a reminder.
    summary = summary[summary["gap_samples"].ge(min_samples)
                      & summary["expected_reorder_interval"].gt(0)
                      & summary["regularity_score"].ge(min_regularity)]
    return summary[["last_purchase_date", "expected_reorder_interval",
                    "regularity_score", "n_purchases"]].to_dict("index")


# ---------------------------------------------------------------------------
# Per-candidate scoring
# ---------------------------------------------------------------------------

# Raise the score until the expected date, then halve it per additional purchase interval.
def compute_reorder_score(
    pharmacy_id,
    product_id,
    as_of_date: pd.Timestamp,
    reorder_stats: dict,
) -> float:
    key = (pharmacy_id, product_id)
    stats = reorder_stats.get(key)
    if stats is None:
        return 0.0

    days_since_last = (as_of_date - stats["last_purchase_date"]).days
    if days_since_last < 0:
        # as_of_date is before the last purchase — no reorder expected yet
        return 0.0

    interval = stats["expected_reorder_interval"]
    if interval <= 0:
        return 0.0

    ratio = days_since_last / interval
    proximity = float(ratio if ratio <= 1 else np.exp2(1 - ratio))
    return proximity * stats["regularity_score"]


# Resolve live request time while allowing explicit historical evaluation dates.
def resolve_request_date(reference_date, as_of_date=None):
    reference = pd.Timestamp(reference_date)
    date = (pd.Timestamp.now(tz=reference.tzinfo) if as_of_date is None
            else pd.Timestamp(as_of_date))
    if pd.isna(reference) or pd.isna(date):
        raise ValueError("Prediction and training reference dates must be valid.")
    if (date.tzinfo is None) != (reference.tzinfo is None):
        raise ValueError("Prediction and training dates must use compatible time zones.")
    if date < reference:
        raise ValueError("as_of_date cannot precede the training reference date.")
    return date


# Cache current sales separately from the frozen training artifacts.
class LiveReorderHistory:
    # Both engines share this cache and the configured sales CSV.
    def __init__(self, sales_path, product_to_generic):
        self.path = Path(sales_path).resolve()
        self.product_to_generic = dict(product_to_generic)
        self._signature = None
        self._purchases = None
        self._stats = {}
        self._as_of = None
        self._next_purchase = None
        self._lock = RLock()

    # Detect appended, replaced or corrected sales files without rereading unchanged files.
    def _file_signature(self):
        stat = self.path.stat()
        return (stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)

    # Reload changed data and recompute only when new eligible purchases become available.
    def statistics(self, as_of_date):
        date = pd.Timestamp(as_of_date)
        with self._lock:
            signature = self._file_signature()
            changed = signature != self._signature
            if changed:
                sales = clean_sales(load_sales(self.path))
                sales["Generic_ID"] = sales["ProductMain_ID"].map(self.product_to_generic)
                purchases = sales[["MainAccount_ID", "Generic_ID", "CreateDate"]].dropna()
                # Never publish a snapshot read while the source file was being written.
                if self._file_signature() != signature:
                    raise RuntimeError("Sales file changed during refresh; retry the request.")
            else:
                purchases = self._purchases
            refresh = (changed or self._as_of is None or date < self._as_of
                       or (self._next_purchase is not None and date >= self._next_purchase))
            if refresh:
                available = purchases[purchases["CreateDate"] <= date]
                stats = build_reorder_stats(available, item_column="Generic_ID")
                future = purchases.loc[purchases["CreateDate"] > date, "CreateDate"]
                self._stats = stats
                self._purchases = purchases
                self._signature = signature
                self._as_of = date
                self._next_purchase = future.min() if not future.empty else None
            return self._stats


# Produce independent, mandatory reminders for due generic purchases.
class ReorderRecommender:
    # Share the same history and product resolver as the regular engines.
    def __init__(self, ctx):
        self.ctx = ctx

    # Return at most limit (MAX_REORDER_REMINDERS) reminders. With a purchase model
    # (ctx.purchase_scores) they are the pharmacy's own generics it will most
    # likely buy within PURCHASE_HORIZON_DAYS, at least REORDER_MIN_PROBABILITY,
    # most likely first. Without one, the items that are due and not overdue
    # by more than MAX_REORDER_OVERDUE_CYCLES intervals, most due first.
    def recommend(self, pharmacy_id, as_of_date=None, excluded_generics=(), *, live=None,
                  limit=None):
        date = resolve_request_date(self.ctx.reference_date, as_of_date)
        use_live = as_of_date is None if live is None else live
        history = getattr(self.ctx, "live_reorder_history", None)
        reorder_stats = (history.statistics(date) if use_live and history is not None
                         else self.ctx.reorder_stats)
        excluded = set(excluded_generics)
        limit = MAX_REORDER_REMINDERS if limit is None else limit
        scores = getattr(self.ctx, "purchase_scores", None)
        if scores is not None:
            return self._predicted(pharmacy_id, date, excluded, scores,
                                   reorder_stats if use_live else {}, limit)
        rows = []
        for (pharmacy, generic), stats in reorder_stats.items():
            if pharmacy != pharmacy_id or generic in excluded:
                continue
            interval = stats["expected_reorder_interval"]
            if interval <= 0:
                continue
            due_date = stats["last_purchase_date"] + pd.Timedelta(days=interval)
            expiry_date = due_date + pd.Timedelta(days=interval * MAX_REORDER_OVERDUE_CYCLES)
            if not due_date <= date <= expiry_date:
                continue
            product = self.ctx.product_graph_ranker.select_usual_product(pharmacy_id, generic)
            if product is None:
                # Every product of the generic is inactive or deleted.
                continue
            score = compute_reorder_score(pharmacy_id, generic, date, reorder_stats)
            rows.append({"generic_id": generic, "generic_score": score, **product,
                         "recommendation_type": "reorder", "source": ["reorder"],
                         "generic_scores": {"reorder": score},
                         "reorder_score": score, "due_date": due_date,
                         "last_purchase_date": stats["last_purchase_date"],
                         "expected_reorder_interval": interval,
                         "regularity_score": stats["regularity_score"],
                         "overdue_days": max(0, (date - due_date).days),
                         "is_mandatory": True})
        rows.sort(key=lambda row: (-row["reorder_score"], row["due_date"], row["generic_id"]))
        return rows[:limit]

    # Reminders from the purchase model's predictions. live_stats (the live
    # reorder statistics, empty for historical calls) drops a generic the
    # pharmacy bought again after the prediction date and that is not due
    # again yet, so a new purchase clears its reminder without retraining.
    def _predicted(self, pharmacy_id, date, excluded, scores, live_stats, limit=None):
        limit = MAX_REORDER_REMINDERS if limit is None else limit
        rows = []
        for item in scores.generics(pharmacy_id, excluded, own_only=True,
                                    min_probability=REORDER_MIN_PROBABILITY):
            generic = item["generic_id"]
            interval = item["median_gap"] if item["median_gap"] == item["median_gap"] else None
            last = (scores.as_of - pd.Timedelta(days=item["days_since_last"])
                    if item["days_since_last"] == item["days_since_last"] else None)
            stats = live_stats.get((pharmacy_id, generic))
            if stats is not None and stats["last_purchase_date"] > scores.as_of:
                last = stats["last_purchase_date"]
                interval = stats["expected_reorder_interval"] or interval
                if (date - last).days < (interval or PURCHASE_HORIZON_DAYS):
                    continue
            product = self.ctx.product_graph_ranker.select_usual_product(pharmacy_id, generic)
            if product is None:
                # Every product of the generic is inactive or deleted.
                continue
            due_date = last + pd.Timedelta(days=interval) if last is not None and interval else None
            regularity = stats["regularity_score"] if stats is not None else None
            probability = item["probability"]
            rows.append({"generic_id": generic, "generic_score": probability, **product,
                         "recommendation_type": "reorder", "source": ["reorder"],
                         "generic_scores": {"reorder": probability},
                         "reorder_score": probability, "due_date": due_date,
                         "last_purchase_date": last, "expected_reorder_interval": interval,
                         "regularity_score": regularity,
                         "overdue_days": max(0, (date - due_date).days) if due_date is not None else 0,
                         "is_mandatory": True})
            if len(rows) >= limit:
                break
        return rows
