"""Define data paths, model settings, scoring weights and demo inputs."""

from pathlib import Path

# ----------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent.parent / "Data"
CUSTOMERS_CSV = DATA_DIR / "Customers.csv"
SALES_CSV = DATA_DIR / "SalesResult.csv"
GENERIC_MAPPING_PATH = DATA_DIR / "fake_generic_mapping.json"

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
# Synthetic generic mapping and product selection weights
# ----------------------------------------------------------------------
GENERIC_ID_SEED = 42
GENERIC_PRODUCTS_PER_GROUP = 3
RECENT_PREFERENCE_DAYS = 90
PHARMACY_PREFERENCE_WEIGHT = 0.40
RECENT_PREFERENCE_WEIGHT = 0.25
LOCAL_POPULARITY_WEIGHT = 0.20
GLOBAL_POPULARITY_WEIGHT = 0.15

# ----------------------------------------------------------------------
# Temporal train / test split
# TEMPORAL_SPLIT_RATIO: fraction of the time range that goes to train.
# E.g. 0.8 means the first 80% of the date range is train, last 20% test.
# ----------------------------------------------------------------------
TEMPORAL_SPLIT_RATIO = 0.8

# ----------------------------------------------------------------------
# Reorder pattern detection
# MIN_REORDER_PATTERN_SAMPLES: minimum number of purchase-gap observations,
#   pooled across every pharmacy that has bought a generic, needed before its
#   reorder cycle is trusted. A pharmacy needs only one purchase of its own
#   to receive a reminder once the generic's pattern qualifies.
# MIN_REORDER_REGULARITY: minimum pooled regularity_score (0-1; 1 = every
#   pharmacy reorders at exactly the same interval, 0 = gaps are as wide as
#   the average gap itself) a generic's pattern must reach to ever produce a
#   reminder. Chaotic, unpredictable purchase timing is not shown at all,
#   rather than shown at a low score. Tune based on validation.
# ----------------------------------------------------------------------
MIN_REORDER_PATTERN_SAMPLES = 2
MIN_REORDER_REGULARITY = 0.5

# ----------------------------------------------------------------------
# Regular cross-selling weights (sum to 1; reorder is displayed separately)
# ----------------------------------------------------------------------
RULE_WEIGHT = 0.3125      # global association-rule score
SELF_WEIGHT = 0.375       # pharmacy's own purchase history
NEIGHBOR_WEIGHT = 0.3125  # nearby pharmacies' purchase history

# ----------------------------------------------------------------------
# Homepage weights
# ----------------------------------------------------------------------
SELF_HOME_WEIGHT = 0.25
NEIGHBOR_HOME_WEIGHT = 0.60
POPULARITY_HOME_WEIGHT = 0.15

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
