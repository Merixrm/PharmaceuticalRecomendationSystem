"""Define data paths, model settings, scoring weights and demo inputs."""

from pathlib import Path

# ----------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------
# DATA_SOURCE: where the model and the website read their data:
#   "database" - straight from the sales database (src/database.py)
#   "csv"      - from the CSV files in CSV_DIR (src/csv_store.py), written
#                with `python src/database.py --save-csv`
# A DATA_SOURCE line in .env, or an environment variable, overrides it.
DATA_SOURCE = "database"
DATA_DIR = Path(__file__).resolve().parent.parent / "Data"
CSV_DIR = DATA_DIR
# The project's own store (src/local_store.py), kept across restarts:
# LOCAL_STORE_DB - SQLite file with the latest processed tables
# MODEL_FILE     - the trained model, loaded in seconds at the next start
# REBUILD_FLAG   - written by scripts/refresh_data.sh: the next start reads
#                  fresh data and retrains instead of loading MODEL_FILE
LOCAL_STORE_DB = DATA_DIR / "local_store.sqlite"
MODEL_FILE = DATA_DIR / "model.pkl"
REBUILD_FLAG = DATA_DIR / ".rebuild"
# Hand-checked corrections of the database's generic codes (tracked in Git;
# applied by src/database.py) and the list of suspicious products to check.
GENERIC_OVERRIDES_CSV = DATA_DIR.parent / "generic_overrides.csv"
GENERIC_REVIEW_CSV = DATA_DIR / "generic_review.csv"

# ----------------------------------------------------------------------
# Columns of the sales lines read from the database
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
# Database (src/database.py)
# DATA_START_DATE: first invoice date read; the end is the time of reading.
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
DATA_START_DATE = "2025-01-01"
# SALES_CHUNK_ROWS: the sales lines are fetched in chunks of this many rows,
#   so the database rows never sit in memory as Python objects all at once.
SALES_CHUNK_ROWS = 500_000
# DB_RETRY_SECONDS: when the database can't be reached while the API builds
#   the model, the API retries after this many seconds.
DB_RETRY_SECONDS = 300
CUSTOMER_COMPANY_TYPE = 5
CATCH_ALL_GENERIC_CODES = frozenset({"2100", "2101", "8000"})
CATCH_ALL_GENERIC_NAME = r"FOOD ?SUPP?L[EA]M[EA]NTS?|HERBAL ?MEDICINES?|MEDICAL ?DEVICES?|COSMETICS?"
CATCH_ALL_MIN_SHARE = 0.5
SERVING_WAREHOUSE_DAYS = 90
RIAL_PER_TOMAN = 10

# ----------------------------------------------------------------------
# Temporal train / test split
# TEMPORAL_SPLIT_RATIO: fraction of the time range that goes to train.
# E.g. 0.8 means the first 80% of the date range is train, last 20% test.
# ----------------------------------------------------------------------
TEMPORAL_SPLIT_RATIO = 0.8

# ----------------------------------------------------------------------
# Website lists
# REORDER_PAGE_REMINDERS: reminders on the website's reorder page (two pages
#   of 9); the homepage and basket lists show the first REMINDER_LIMIT.
REORDER_PAGE_REMINDERS = 18
# SUGGESTION_DIVERSITY_DECAY: on the suggestions page each further item of a
#   category already listed counts this many times less, so that one
#   category (often supplements) does not fill the list; 1 keeps the model's order.
SUGGESTION_DIVERSITY_DECAY = 0.9

# ----------------------------------------------------------------------
# Product-level engine (src/profiles.py, src/ranker.py)
# PROFILE_WINDOW_DAYS: purchases that pharmacy profiles are learned from.
# PROFILE_PERSONAS: number of buying personas mixed in every pharmacy.
# PROFILE_SIMILAR: most similar pharmacies (by purchases) kept per pharmacy.
# RANK_HORIZON_DAYS: the ranker predicts purchases within this many days.
# RANK_LOOKBACK_DAYS: a pharmacy's products bought in this many days are candidates.
# RANK_POPULAR_CANDIDATES, RANK_SIMILAR_CANDIDATES, RANK_PERSONA_CANDIDATES:
#   further candidates per pharmacy: the most widely bought products, and the
#   products its similar pharmacies buy / that fit its personas, not bought.
# RANK_TRAINING_SNAPSHOTS: past snapshots, RANK_HORIZON_DAYS apart, trained on.
# RANK_NEGATIVE_SAMPLE: share of the pairs not bought kept for training.
# ----------------------------------------------------------------------
PROFILE_WINDOW_DAYS = 365
PROFILE_PERSONAS = 16
PROFILE_SIMILAR = 30
RANK_HORIZON_DAYS = 30
RANK_LOOKBACK_DAYS = 365
RANK_POPULAR_CANDIDATES = 100
RANK_SIMILAR_CANDIDATES = 50
RANK_PERSONA_CANDIDATES = 30
RANK_TRAINING_SNAPSHOTS = 3
RANK_NEGATIVE_SAMPLE = 0.2
# BASKET_SMOOTHING: invoices added to a basket product's count when sharing
#   out its co-purchases, so rarely bought products give quiet scores.
# BASKET_MIN_PAIRS: product pairs bought together in fewer invoices are ignored.
# BASKET_RULE_MIN_SUPPORT, BASKET_RULE_MIN_CONFIDENCE: multi-item (a and b,
#   then c) rules need this share of all invoices and this confidence.
# BASKET_CANDIDATES: products most bought with a basket that are scored;
#   BASKET_OWN_CANDIDATES of the pharmacy's own recent products are added.
# BASKET_TRAINING_INVOICES: invoices sampled per snapshot to train on.
BASKET_SMOOTHING = 20
BASKET_MIN_PAIRS = 3
BASKET_RULE_MIN_SUPPORT = 0.0002
BASKET_RULE_MIN_CONFIDENCE = 0.2
BASKET_CANDIDATES = 80
BASKET_OWN_CANDIDATES = 40
BASKET_TRAINING_INVOICES = 20000
# REMINDER_*: a reorder reminder is shown for a product the pharmacy bought
#   on at least REMINDER_MIN_PURCHASES days, when at least
#   REMINDER_MIN_DUE_RATIO of its usual gap between purchases has passed and
#   the model gives at least REMINDER_MIN_PROBABILITY that it is bought within
#   RANK_HORIZON_DAYS; at most REMINDER_LIMIT per pharmacy, most probable first.
#   On the hold-out (tuned on half of the pharmacies, measured on the other
#   half) 0.4 made about 46% of the reminders come true within 30 days,
#   against 25% for the earlier engine.
REMINDER_MIN_PURCHASES = 4
REMINDER_MIN_DUE_RATIO = 0.7
REMINDER_MIN_PROBABILITY = 0.4
REMINDER_LIMIT = 5
# UPCOMING_DAYS, UPCOMING_LIMIT: the reorder page also lists, after the
#   reminders, up to UPCOMING_LIMIT products the pharmacy buys on a cycle
#   (REMINDER_MIN_PURCHASES) that are due within UPCOMING_DAYS or became due
#   less than one usual gap ago. Such products are never homepage suggestions.
#   UPCOMING_MIN_PROBABILITY: listed only when the model gives at least
#   this probability that it is bought within RANK_HORIZON_DAYS. On the
#   hold-out (tuned on half of the pharmacies, measured on the other half)
#   0.2 made 26% of the listed products bought within 30 days (19% without a
#   minimum) and left about 3,200 of 13,100 pharmacies with a reminder or a
#   coming-up product.
UPCOMING_DAYS = 14
UPCOMING_LIMIT = 30
UPCOMING_MIN_PROBABILITY = 0.2
# FEEDBACK_DB: local SQLite file of the website's events and votes
#   (src/feedback.py); with DB_STORE_SCHEMA set, each event is also copied
#   to that schema's UserFeedback table (src/db_store.py).
# FEEDBACK_DISLIKE_DAYS: a product a pharmacy disliked is not suggested to it
#   again for this many days (unless it likes or clears its vote).
# FEEDBACK_IN_MODEL: add the feedback features to the purchase model. Off
#   until enough events are collected for the model to learn from them.
# FEEDBACK_WINDOW_DAYS: events of this many days before a snapshot are its
#   feedback features.
FEEDBACK_DB = DATA_DIR / "feedback.sqlite"
FEEDBACK_DISLIKE_DAYS = 90
FEEDBACK_IN_MODEL = False
FEEDBACK_WINDOW_DAYS = 180
# The model's outputs in the database schema DB_STORE_SCHEMA (src/db_store.py):
# REC_HISTORY_DAYS: suggestions and reorder reminders of runs this many days
#   old are kept (to measure what was bought afterwards); rules and similar
#   pharmacies only of the latest run.
# FEEDBACK_SYNC_SECONDS: new website events are sent to the database this
#   often; FEEDBACK_SYNC_RETRY_SECONDS: wait after a failed send.
REC_HISTORY_DAYS = 90
FEEDBACK_SYNC_SECONDS = 5
FEEDBACK_SYNC_RETRY_SECONDS = 60
# REASON_MIN_CONTRIBUTION: a feature group is named as a reason when it adds
#   at least this much to the log-odds of the recommendation; at most
#   REASON_LIMIT reasons, and always at least one.
REASON_MIN_CONTRIBUTION = 0.1
REASON_LIMIT = 3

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
