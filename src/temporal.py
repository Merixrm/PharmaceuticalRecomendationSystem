"""Estimate reorder intervals and score how close purchases are to their expected timing."""

from pathlib import Path
from threading import RLock

import numpy as np
import pandas as pd

from config import MIN_REORDER_PATTERN_SAMPLES, MIN_REORDER_REGULARITY
from data_preparation import clean_sales, load_sales


# ---------------------------------------------------------------------------
# Building reorder statistics from train data
# ---------------------------------------------------------------------------

# Learn each generic's reorder cycle from every pharmacy's purchase gaps pooled
# together, then apply it to any pharmacy that has bought the generic at least once.
def build_reorder_stats(train_data: pd.DataFrame, item_column="ProductMain_ID") -> dict:
    required = {"MainAccount_ID", item_column, "CreateDate"}
    if not required.issubset(train_data.columns):
        raise ValueError(f"train_data must contain columns: {required}")

    keys = ["MainAccount_ID", item_column]
    purchases = train_data[keys + ["CreateDate"]].copy()
    purchases["CreateDate"] = pd.to_datetime(purchases["CreateDate"]).dt.normalize()
    purchases = purchases.dropna().drop_duplicates().sort_values(keys + ["CreateDate"])

    # A gap is only meaningful between one pharmacy's own consecutive purchases.
    purchases["gap_days"] = purchases.groupby(keys, sort=False)["CreateDate"].diff().dt.days

    # Per-pharmacy purchase history: informational only, no longer a threshold.
    per_pharmacy = purchases.groupby(keys, sort=False).agg(
        last_purchase_date=("CreateDate", "max"),
        n_purchases=("CreateDate", "size"),
    )

    # Cross-pharmacy pattern: pool every pharmacy's gaps per generic so the
    # learned reorder cycle reflects the population, not one thin history.
    item_gaps = purchases.groupby(item_column, sort=False)["gap_days"]
    pattern = item_gaps.agg(expected_reorder_interval="median",
                            mean_gap="mean", gap_samples="count")
    pattern["std_gap"] = item_gaps.std(ddof=0)
    pattern["regularity_score"] = (1 - pattern["std_gap"] / pattern["mean_gap"]).clip(0, 1)
    # A chaotic reorder cycle is not a reliable signal to interrupt a pharmacy
    # with, so it is dropped here rather than merely scored low downstream.
    pattern = pattern[pattern["gap_samples"].ge(MIN_REORDER_PATTERN_SAMPLES)
                      & pattern["expected_reorder_interval"].gt(0)
                      & pattern["regularity_score"].ge(MIN_REORDER_REGULARITY)]

    summary = per_pharmacy.join(
        pattern[["expected_reorder_interval", "regularity_score"]],
        on=item_column, how="inner",
    )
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

    # Return every due item; declining scores never hide overdue reminders.
    def recommend(self, pharmacy_id, as_of_date=None, excluded_generics=(), *, live=None):
        date = resolve_request_date(self.ctx.reference_date, as_of_date)
        use_live = as_of_date is None if live is None else live
        history = getattr(self.ctx, "live_reorder_history", None)
        reorder_stats = (history.statistics(date) if use_live and history is not None
                         else self.ctx.reorder_stats)
        excluded = set(excluded_generics)
        rows = []
        for (pharmacy, generic), stats in reorder_stats.items():
            if pharmacy != pharmacy_id or generic in excluded:
                continue
            interval = stats["expected_reorder_interval"]
            if interval <= 0:
                continue
            due_date = stats["last_purchase_date"] + pd.Timedelta(days=interval)
            if date < due_date:
                continue
            product = self.ctx.product_graph_ranker.select_product(pharmacy_id, generic)
            if product is None:
                raise ValueError(f"Cannot resolve due generic {generic} to a product.")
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
        return sorted(rows, key=lambda row: (row["due_date"], row["generic_id"]))
