"""Keep the processed data and the trained model across restarts.

Everything else lives only in memory, so without this every restart would
read the database again and retrain for about 18 minutes. Two files in Data/:

    local_store.sqlite   the latest processed tables (customers, sales,
                         products, stock, pharmacies, orders, generic groups)
                         plus a "store_info" table: when and from where they
                         were saved, and the saved model's fingerprint
    model.pkl            the trained RecommendationService (without the
                         feedback connection, which is opened again)

The model is tied to a fingerprint of the code in src/: after a code change
it is not loaded but rebuilt. scripts/refresh_data.sh writes Data/.rebuild
(REBUILD_FLAG) so that the next start reads fresh data and retrains.
"""

from contextlib import contextmanager
from datetime import datetime
import hashlib
from pathlib import Path
import pickle
import sqlite3

import pandas as pd

from config import LOCAL_STORE_DB, MODEL_FILE, REBUILD_FLAG
from database import SourceData

SRC_DIR = Path(__file__).resolve().parent
TABLES = ("customers", "sales", "products", "stock", "pharmacies", "orders")
# Columns to restore after SQLite, which knows only integers, reals and text.
DATE_COLUMNS = {"sales": ["CreateDate"], "orders": ["CreateDate"]}
BOOL_COLUMNS = {"products": ["is_active", "is_deleted"]}
NULLABLE_INT_COLUMNS = {
    "products": ["price_toman", "consumer_price_toman"],
    "pharmacies": ["warehouse_id"],
    "orders": ["WareHouse_ID", "net_amount_toman"],
}


# Open a SQLite file for one transaction, and close it afterwards.
@contextmanager
def _db(path):
    db = sqlite3.connect(path)
    try:
        with db:
            yield db
    finally:
        db.close()


# Write a file through a temporary sibling so a crash never leaves half a file.
def _replace(path, write):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    write(temporary)
    temporary.replace(path)


# Read the store_info table as a dict; empty when the store does not exist.
def store_info(path=LOCAL_STORE_DB):
    path = Path(path)
    if not path.exists():
        return {}
    with _db(path) as db:
        try:
            return dict(db.execute("SELECT key, value FROM store_info").fetchall())
        except sqlite3.OperationalError:
            return {}


# Set keys of the store_info table.
def _set_info(db, values):
    db.execute("CREATE TABLE IF NOT EXISTS store_info (key TEXT PRIMARY KEY, value TEXT)")
    db.executemany("INSERT OR REPLACE INTO store_info VALUES (?, ?)",
                   [(key, str(value)) for key, value in values.items()])


# ----------------------------------------------------------------------
# Processed data
# ----------------------------------------------------------------------

# Save every table of source (a database.SourceData) as the latest data;
# origin says where it was read ("database" or "csv").
def save_data(source, origin, path=LOCAL_STORE_DB):
    model_keys = {k: v for k, v in store_info(path).items() if k.startswith("model_")}

    def write(temporary):
        with _db(temporary) as db:
            for name in TABLES:
                frame = getattr(source, name)
                if frame is not None:
                    frame.to_sql(name, db, index=False, chunksize=100_000)
            mapping = pd.DataFrame(sorted(source.generic_mapping.items()),
                                   columns=["ProductMain_ID", "generic_id"])
            mapping.to_sql("generic_mapping", db, index=False)
            db.execute("CREATE INDEX sales_pharmacy ON sales (MainAccount_ID)")
            _set_info(db, {**model_keys, "data_saved_at": datetime.now().isoformat(timespec="seconds"),
                           "data_origin": origin, "sales_rows": len(source.sales)})

    _replace(path, write)


# Restore the column types that SQLite does not keep.
def _typed(name, frame):
    for column in DATE_COLUMNS.get(name, []):
        frame[column] = pd.to_datetime(frame[column], format="mixed")
    for column in BOOL_COLUMNS.get(name, []):
        frame[column] = frame[column].fillna(0).astype(bool)
    for column in NULLABLE_INT_COLUMNS.get(name, []):
        frame[column] = frame[column].astype("Int64")
    return frame


# Read the latest saved data as a SourceData, or None when nothing is saved.
def load_data(path=LOCAL_STORE_DB):
    path = Path(path)
    if not store_info(path).get("data_saved_at"):
        return None
    with _db(path) as db:
        present = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        tables = {name: _typed(name, pd.read_sql(f"SELECT * FROM {name}", db)) if name in present else None
                  for name in TABLES}
        mapping = pd.read_sql("SELECT ProductMain_ID, generic_id FROM generic_mapping", db)
    return SourceData(generic_mapping=dict(zip(mapping["ProductMain_ID"].astype(int), mapping["generic_id"])),
                      **tables)


# ----------------------------------------------------------------------
# Trained model
# ----------------------------------------------------------------------

# Modules that are no part of the saved model: neither their classes nor
# their results are in it, so changing them needs no rebuild (which takes
# about two hours on a slow server).
NOT_IN_MODEL = {"db_store.py", "evaluation.py", "name_check.py"}


# Fingerprint of the code that defines the model's classes: a saved model
# is only loaded by the code that made it.
def code_fingerprint(src_dir=SRC_DIR):
    digest = hashlib.sha256()
    for path in sorted(Path(src_dir).glob("*.py")):
        if path.name in NOT_IN_MODEL:
            continue
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


# Save the trained service and record it in the store.
def save_model(service, model_path=MODEL_FILE, store_path=LOCAL_STORE_DB, fingerprint=None):
    fingerprint = fingerprint or code_fingerprint()

    def write(temporary):
        with open(temporary, "wb") as handle:
            pickle.dump(service, handle, protocol=pickle.HIGHEST_PROTOCOL)

    _replace(model_path, write)
    with _db(store_path) as db:
        _set_info(db, {"model_saved_at": datetime.now().isoformat(timespec="seconds"),
                       "model_fingerprint": fingerprint})


# Load the saved service, or return None when there is none, it was made by
# other code, or it can't be read. The file is the project's own (Data/ is
# private); never point this at a file from elsewhere.
def load_model(model_path=MODEL_FILE, store_path=LOCAL_STORE_DB, fingerprint=None, log=print):
    model_path = Path(model_path)
    if not model_path.exists():
        return None
    if store_info(store_path).get("model_fingerprint") != (fingerprint or code_fingerprint()):
        log("The saved model was made by other code: it is rebuilt.")
        return None
    try:
        with open(model_path, "rb") as handle:
            return pickle.load(handle)
    except Exception as error:  # noqa: BLE001 - a broken file is rebuilt
        log(f"The saved model can't be read ({type(error).__name__}: {error}): it is rebuilt.")
        return None


# ----------------------------------------------------------------------
# Rebuild request
# ----------------------------------------------------------------------

def request_rebuild(flag=REBUILD_FLAG):
    Path(flag).parent.mkdir(parents=True, exist_ok=True)
    Path(flag).touch()


def rebuild_requested(flag=REBUILD_FLAG):
    return Path(flag).exists()


def clear_rebuild(flag=REBUILD_FLAG):
    Path(flag).unlink(missing_ok=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rebuild", action="store_true",
                        help="Ask the API to read fresh data and retrain at its next start.")
    args = parser.parse_args()
    if args.rebuild:
        request_rebuild()
        print(f"Rebuild requested ({REBUILD_FLAG}); restart the API.")
    for key, value in sorted(store_info().items()):
        print(f"  {key:18s} {value}")
