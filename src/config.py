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
# SERVING_WAREHOUSE_DAYS: a pharmacy's serving warehouse is the one it
#   ordered from most often in this many days before its last order; its
#   stock is the stock shown to and recommended for that pharmacy.
# RIAL_PER_TOMAN: the database stores Rial, the website shows Toman.
# ----------------------------------------------------------------------
EXPORT_START_DATE = "2025-01-01"
CUSTOMER_COMPANY_TYPE = 5
CATCH_ALL_GENERIC_CODES = frozenset({"2100", "2101", "8000"})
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
#   fewer neighbors, so a percentage never reveals one competitor's purchases.
# ----------------------------------------------------------------------
TREND_MIN_NEIGHBORS = 3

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
