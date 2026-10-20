"""Define data paths, model settings, scoring weights and demo inputs."""

from pathlib import Path

# ----------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent.parent / "Data"
CUSTOMERS_CSV = DATA_DIR / "Customers.csv"
SALES_CSV = DATA_DIR / "SalesResult.csv"
# Real generic group of every product, written by src/db_export.py.
GENERIC_MAPPING_PATH = DATA_DIR / "generic_mapping.json"
# Website data written by src/db_export.py (not used to train the model).
PRODUCTS_CSV = DATA_DIR / "Products.csv"
STOCK_CSV = DATA_DIR / "Stock.csv"
PHARMACIES_CSV = DATA_DIR / "Pharmacies.csv"
ORDERS_CSV = DATA_DIR / "Orders.csv"
# Hand-checked corrections of the database's generic codes (tracked in Git;
# applied by src/db_export.py) and the list of suspicious products to check.
GENERIC_OVERRIDES_CSV = DATA_DIR.parent / "generic_overrides.csv"
GENERIC_REVIEW_CSV = DATA_DIR / "generic_review.csv"

# ----------------------------------------------------------------------
# Sales CSV columns (the raw file has no header row)
# ----------------------------------------------------------------------
SALES_COLUMNS = [
    "SalesOrders_ID",
    "MainAccount_ID",
    "ProductMain_ID",
    "Qty",
    "CreateDate",
]

# ----------------------------------------------------------------------
# Geospatial neighbours
# ----------------------------------------------------------------------
EARTH_RADIUS = 6371  # km
NEIGHBOR_RADIUS_KM = 1

# ----------------------------------------------------------------------
# Association rules (FP-Growth)
# ----------------------------------------------------------------------
FP_MIN_SUPPORT = 0.0003
RULE_MIN_CONFIDENCE = 0.4
RULE_MIN_LIFT = 1.2

# ----------------------------------------------------------------------
# Database export (src/db_export.py)
# EXPORT_START_DATE: first invoice date exported; the end is the export time.
# CUSTOMER_COMPANY_TYPE: Accounts.CompanyType of the pharmacies served
#   (5 = regular private customers); other customer types are left out.
# CATCH_ALL_GENERIC_CODES: GenericCode values that are broad categories
#   rather than real generics (food supplements, herbal medicines, medical
#   devices). Their products, like products without a code, each form a
#   group of their own instead of being treated as substitutes.
# CATCH_ALL_GENERIC_NAME: GenericName of such a category (matched on the
#   name's letters only, so "_FOOD SUPPLEMENTS", "'FOODSUPPLEMENT" and
#   "Food suplemant" match).
#   Many other codes are categories too (80017, 20000, 55555, ...): a code
#   counts as one when at least CATCH_ALL_MIN_SHARE of its products that
#   have a GenericName carry a category name. A real generic with a single
#   mislabeled product stays a group.
# SERVING_WAREHOUSE_DAYS: a pharmacy's serving warehouse is the one it
#   ordered from most often in this many days before its last order; its
#   stock is the stock shown to and recommended for that pharmacy.
# RIAL_PER_TOMAN: the database stores Rial, the website shows Toman.
# ----------------------------------------------------------------------
EXPORT_START_DATE = "2025-01-01"
# EXPORT_OVERLAP_DAYS: an incremental export (--incremental) reads the sales
#   and orders of this many days before the newest exported sale again, so
#   late edits and deletions in that window are picked up.
EXPORT_OVERLAP_DAYS = 30
CUSTOMER_COMPANY_TYPE = 5
CATCH_ALL_GENERIC_CODES = frozenset({"2100", "2101", "8000"})
CATCH_ALL_GENERIC_NAME = r"FOOD ?SUPP?L[EA]M[EA]NTS?|HERBAL ?MEDICINES?|MEDICAL ?DEVICES?|COSMETICS?"
CATCH_ALL_MIN_SHARE = 0.5
SERVING_WAREHOUSE_DAYS = 90
RIAL_PER_TOMAN = 10

# ----------------------------------------------------------------------
# Product selection weights
# ----------------------------------------------------------------------
RECENT_PREFERENCE_DAYS = 90
# Weights below were chosen by src/tuning.py on the synthetic generic groups
# (2026-10); rerun it once real generic groups are available.
PHARMACY_PREFERENCE_WEIGHT = 0.20
RECENT_PREFERENCE_WEIGHT = 0.20
LOCAL_POPULARITY_WEIGHT = 0.30
GLOBAL_POPULARITY_WEIGHT = 0.30

# ----------------------------------------------------------------------
# Temporal train / test split
# TEMPORAL_SPLIT_RATIO: fraction of the time range that goes to train.
# E.g. 0.8 means the first 80% of the date range is train, last 20% test.
# ----------------------------------------------------------------------
TEMPORAL_SPLIT_RATIO = 0.8

# ----------------------------------------------------------------------
# Reorder pattern detection
# Each pharmacy's reorder cycle for a generic is learned from its own
# consecutive purchases (on a holdout of the real sales, pooling the gaps of
# all pharmacies gave reminders that were rarely followed by a purchase).
# MIN_REORDER_PATTERN_SAMPLES: minimum number of the pharmacy's own purchase
#   gaps (purchases - 1) before its cycle for a generic is trusted.
# MIN_REORDER_REGULARITY: minimum regularity_score (0-1; 1 = the pharmacy
#   always reorders at exactly the same interval, 0 = its gaps are as wide as
#   the average gap itself). 0 disables the filter: on the holdout it removed
#   reminders without making the remaining ones more accurate.
# MAX_REORDER_OVERDUE_CYCLES: a reminder is shown from its due date until this
#   many further expected intervals have passed; after that the pharmacy has
#   most likely stopped buying the generic and the reminder is dropped.
# MAX_REORDER_REMINDERS: at most this many reminders are shown per pharmacy,
#   the most due right now (highest reorder score) first, so that large
#   pharmacies that buy many generics regularly are not flooded.
# ----------------------------------------------------------------------
# خرید، یک چرخه، نظم خرید

MIN_REORDER_PATTERN_SAMPLES = 3
MIN_REORDER_REGULARITY = 0.0
MAX_REORDER_OVERDUE_CYCLES = 1
MAX_REORDER_REMINDERS = 10
# REORDER_PAGE_REMINDERS: reminders on the website's reorder page (two pages
#   of 9); the homepage and basket lists show the first MAX_REORDER_REMINDERS.
REORDER_PAGE_REMINDERS = 18
# SUGGESTION_DIVERSITY_DECAY: on the suggestions page each further item of a
#   category already listed counts this many times less, so that one
#   category (often supplements) does not fill the list; 1 keeps the model's order.
SUGGESTION_DIVERSITY_DECAY = 0.9

# ----------------------------------------------------------------------
# Purchase model (src/purchase_model.py)
# PURCHASE_HORIZON_DAYS: the model predicts purchases within this many days.
# PURCHASE_LOOKBACK_DAYS: history used for each pharmacy-generic pair; pairs
#   not bought in this window are not candidates.
# PURCHASE_TRAINING_SNAPSHOTS: past snapshots the model is trained on, each
#   PURCHASE_HORIZON_DAYS apart, ending at the last training date.
# ----------------------------------------------------------------------
# USE_PURCHASE_MODEL: rank reminders, homepage and cross-selling with the
#   purchase model; False keeps the history-based blends.
USE_PURCHASE_MODEL = True
PURCHASE_HORIZON_DAYS = 30
PURCHASE_LOOKBACK_DAYS = 365
PURCHASE_TRAINING_SNAPSHOTS = 2
# PURCHASE_POPULAR_CANDIDATES: most widely bought products added as candidates
#   for every active pharmacy, besides its own products.
# PURCHASE_NEGATIVE_SAMPLE: share of the pairs not bought kept for training.
PURCHASE_POPULAR_CANDIDATES = 100
PURCHASE_NEGATIVE_SAMPLE = 0.25
# REORDER_MIN_PROBABILITY: a reorder reminder is shown for one of the
#   pharmacy's own generics when the model gives at least this probability
#   that it is bought within PURCHASE_HORIZON_DAYS.
# PURCHASE_RULE_WEIGHT: cross-selling ranks generics by purchase probability
#   plus this weight times the basket's co-occurrence score, so what is
#   bought with the basket comes first and the pharmacy's likely purchases
#   break ties and fill the rest (weights from 3 up gave the same results).
REORDER_MIN_PROBABILITY = 0.25
PURCHASE_RULE_WEIGHT = 10.0
# COOCCURRENCE_SMOOTHING, COOCCURRENCE_MIN_PAIRS: with the purchase model,
#   cross-selling's basket score is the co-occurrence share of
#   src/cooccurrence.py instead of the FP-Growth rules; pairs bought together
#   in fewer than COOCCURRENCE_MIN_PAIRS training invoices are ignored.
COOCCURRENCE_SMOOTHING = 20
COOCCURRENCE_MIN_PAIRS = 3

# ----------------------------------------------------------------------
# Regular cross-selling weights (sum to 1; reorder is displayed separately)
# ----------------------------------------------------------------------
# Weights below were chosen by src/tuning.py on the synthetic generic groups
# (2026-10); rerun it once real generic groups are available.
RULE_WEIGHT = 0.70      # global association-rule score
SELF_WEIGHT = 0.10      # pharmacy's own purchase history
NEIGHBOR_WEIGHT = 0.20  # nearby pharmacies' purchase history

# ----------------------------------------------------------------------
# Homepage weights
# ----------------------------------------------------------------------
# Weights below were chosen by src/tuning.py on the synthetic generic groups
# (2026-10); rerun it once real generic groups are available.
SELF_HOME_WEIGHT = 0.60
NEIGHBOR_HOME_WEIGHT = 0.00
POPULARITY_HOME_WEIGHT = 0.40

# ----------------------------------------------------------------------
# Web API
# TREND_MIN_NEIGHBORS: nearby-trend shares are hidden for pharmacies with
#   fewer active neighbors, so a percentage never reveals one competitor's purchases.
# ----------------------------------------------------------------------
TREND_MIN_NEIGHBORS = 3
# TREND_WINDOW_DAYS: nearby trends count the purchases of this many days
#   before the last sale, among the neighbors that bought anything in them.
TREND_WINDOW_DAYS = 90
# TREND_RISING_*: "rising in your area" lists up to TREND_RISING_ITEMS generics
#   whose share of the area's orders grew by at least TREND_RISING_MIN_GROWTH
#   percent against the window before, bought by at least
#   TREND_RISING_MIN_SHARE of the active neighbors (and TREND_MIN_NEIGHBORS).
TREND_RISING_ITEMS = 6
TREND_RISING_MIN_GROWTH = 30
TREND_RISING_MIN_SHARE = 0.2

# ----------------------------------------------------------------------
# Shared demo parameters
# ----------------------------------------------------------------------
DEMO_PHARMACY_ID = 140300946

DEMO_BASKET = [
    31376, 32230, 33485, 33694, 33879, 33903, 33911, 33920, 34142,
    34424, 35981, 35995, 36117, 36124, 37765, 37776, 37777, 14010019,
    14040057, 140100384, 140100820, 140200141, 140200354, 140200355,
    140200444, 140200460, 140200657, 140200707, 140400322, 1403001112,
    1403001316, 1403001358, 1403001446,
]
