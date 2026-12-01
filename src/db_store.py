"""Save the model's outputs and the website's feedback in a database schema.

With DB_STORE_SCHEMA set (in .env or the environment, e.g. "rec"), the
schema of the database DB_NAME names gets these tables, created when missing:

    ModelRuns             one row per model build: when, which data, counts, status
    PharmacySuggestions   each pharmacy's homepage suggestions, with score and reasons
    ReorderReminders      each pharmacy's reorder list: cycle, last purchase, due date
    BasketRules           rules between generic groups bought together
    BasketRuleItems       the generic groups on each side of a rule
    SimilarPharmacies     each pharmacy's most alike pharmacies by what they buy
    UserFeedback          the website's events (shown, clicked, added, liked, ...)

After every build of the model (not when a saved model is loaded) a
background thread writes one run: a ModelRuns row with Status "writing",
then its rows, then Status "complete". Read only complete runs. Suggestions
and reminders of the last REC_HISTORY_DAYS days are kept, so what was bought
afterwards can be measured; rules and similar pharmacies only of the latest
run. Writing every pharmacy's lists takes about 20 minutes; the website is
ready meanwhile.

Website events are saved in Data/feedback.sqlite first, as before; a
background thread sends the new ones to UserFeedback every
FEEDBACK_SYNC_SECONDS and, while the database can't be reached, keeps them
and retries. Each event is sent once (SourceID + LocalEventID are unique).

Unset, nothing is written to the database. The sales tables are only read.
Rows go gzip-compressed as JSON and are unpacked by SQL Server (DECOMPRESS,
OPENJSON; SQL Server 2016 or later), which is faster over an SSH tunnel.

Run by hand:
    python src/db_store.py                   # the latest runs and the tables' row counts
    python src/db_store.py --export          # write the saved model's outputs now
    python src/db_store.py --sync-feedback   # send the events not sent yet
"""

from datetime import datetime, timedelta
import gzip
import os
from pathlib import Path
import re
import sqlite3
import threading
import uuid

import numpy as np
import pandas as pd

from config import FEEDBACK_DB, FEEDBACK_SYNC_RETRY_SECONDS, FEEDBACK_SYNC_SECONDS, REC_HISTORY_DAYS
from database import ENV_PATH, connect, db_settings, read_env

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
CHUNK_ROWS = 50_000
PHARMACY_BATCH = 500
FEEDBACK_BATCH = 1000

# Columns of every table but ModelRuns, and their primary keys.
COLUMNS = {
    "PharmacySuggestions": [
        ("RunID", "INT"), ("MainAccount_ID", "BIGINT"), ("Position", "INT"),
        ("RecommendationType", "NVARCHAR(20)"), ("Rank", "INT"), ("ProductMain_ID", "BIGINT"),
        ("GenericID", "NVARCHAR(40)"), ("Score", "FLOAT"), ("ReasonCodes", "NVARCHAR(200)"),
        ("ReasonText", "NVARCHAR(2000)")],
    "ReorderReminders": [
        ("RunID", "INT"), ("MainAccount_ID", "BIGINT"), ("Position", "INT"),
        ("ProductMain_ID", "BIGINT"), ("GenericID", "NVARCHAR(40)"), ("Score", "FLOAT"),
        ("PurchaseCount", "INT"), ("IntervalDays", "INT"), ("LastPurchaseDate", "DATETIME2(0)"),
        ("DueDate", "DATETIME2(0)"), ("DaysUntilDue", "INT"), ("OverdueDays", "INT"),
        ("ReasonCodes", "NVARCHAR(200)"), ("ReasonText", "NVARCHAR(2000)")],
    "BasketRules": [
        ("RunID", "INT"), ("RuleID", "INT"), ("Support", "FLOAT"), ("Confidence", "FLOAT"),
        ("Lift", "FLOAT")],
    "BasketRuleItems": [
        ("RunID", "INT"), ("RuleID", "INT"), ("Side", "NVARCHAR(12)"), ("GenericID", "NVARCHAR(40)"),
        ("GenericName", "NVARCHAR(400)")],
    "SimilarPharmacies": [
        ("RunID", "INT"), ("MainAccount_ID", "BIGINT"), ("Rank", "INT"),
        ("SimilarMainAccount_ID", "BIGINT"), ("Similarity", "FLOAT")],
    "UserFeedback": [
        ("SourceID", "NVARCHAR(32)"), ("LocalEventID", "BIGINT"), ("EventDate", "DATETIME2(3)"),
        ("MainAccount_ID", "BIGINT"), ("ProductMain_ID", "BIGINT"), ("EventType", "NVARCHAR(20)"),
        ("Page", "NVARCHAR(200)"), ("RecommendationType", "NVARCHAR(20)"), ("Rank", "INT"),
        ("Score", "FLOAT"), ("ReasonCodes", "NVARCHAR(200)")],
}
KEYS = {
    "PharmacySuggestions": ("RunID", "MainAccount_ID", "Position"),
    "ReorderReminders": ("RunID", "MainAccount_ID", "Position"),
    "BasketRules": ("RunID", "RuleID"),
    "BasketRuleItems": ("RunID", "RuleID", "Side", "GenericID"),
    "SimilarPharmacies": ("RunID", "MainAccount_ID", "Rank"),
    "UserFeedback": ("SourceID", "LocalEventID"),
}
MODEL_RUNS = """(
    RunID INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    RunDate DATETIME2(0) NOT NULL, FinishedAt DATETIME2(0) NULL, Status NVARCHAR(20) NOT NULL,
    DataSource NVARCHAR(20) NULL, DataStartDate DATETIME2(0) NULL, DataEndDate DATETIME2(0) NULL,
    PharmacyCount INT NULL, ProductCount INT NULL, BuildSeconds FLOAT NULL,
    ModelVersion NVARCHAR(60) NULL, SuggestionRows INT NULL, ReminderRows INT NULL,
    RuleCount INT NULL, SimilarRows INT NULL, Error NVARCHAR(1000) NULL)"""
# Tables written per run; a run's rows are removed with it.
RUN_TABLES = ("PharmacySuggestions", "ReorderReminders", "BasketRules", "BasketRuleItems",
              "SimilarPharmacies")
# A run still "writing" after this long was cut off (e.g. by a restart).
STALE_RUN = timedelta(hours=6)


# ----------------------------------------------------------------------
# Settings and tables
# ----------------------------------------------------------------------

# The configured schema, or None when nothing is to be written.
def store_schema(env_path=ENV_PATH):
    value = os.environ.get("DB_STORE_SCHEMA")
    if value is None and env_path is not None and Path(env_path).exists():
        value = read_env(env_path).get("DB_STORE_SCHEMA")
    value = (value or "").strip()
    if not value:
        return None
    if not NAME.fullmatch(value):
        raise ValueError(f"DB_STORE_SCHEMA must be a plain name (letters, digits, _), not {value!r}.")
    return value


def _check(schema):
    if not NAME.fullmatch(schema or ""):
        raise ValueError(f"Not a plain schema name: {schema!r}.")


# CREATE TABLE statement of a table in COLUMNS.
def _create_sql(schema, table):
    keys = KEYS[table]
    columns = [f"[{name}] {kind} {'NOT NULL' if name in keys else 'NULL'}" for name, kind in COLUMNS[table]]
    key = ", ".join(f"[{name}]" for name in keys)
    return (f"CREATE TABLE [{schema}].[{table}] ({', '.join(columns)}, "
            f"CONSTRAINT [PK_{table}] PRIMARY KEY ({key}))")


# Create the schema and the tables that are missing.
def ensure_tables(cursor, schema):
    _check(schema)
    cursor.execute(f"IF SCHEMA_ID('{schema}') IS NULL EXEC('CREATE SCHEMA [{schema}]')")
    cursor.execute(f"IF OBJECT_ID('[{schema}].[ModelRuns]', 'U') IS NULL "
                   f"CREATE TABLE [{schema}].[ModelRuns] {MODEL_RUNS}")
    for table in COLUMNS:
        cursor.execute(f"IF OBJECT_ID('[{schema}].[{table}]', 'U') IS NULL {_create_sql(schema, table)}")


# JSON arrays of the rows; dates as text SQL Server reads, missing values as null.
def _json_rows(frame):
    frame = frame.copy()
    for column in frame.columns:
        if pd.api.types.is_datetime64_any_dtype(frame[column].dtype):
            frame[column] = frame[column].dt.strftime("%Y-%m-%dT%H:%M:%S.%f").str[:23]
    # force_ascii keeps Persian text as \u escapes: the payload is plain ASCII.
    return frame.to_json(orient="values", force_ascii=True)


# Insert a frame (columns as in COLUMNS[table]); with skip_existing, rows whose
# key is already there are left out. Returns the number of rows sent.
def insert_rows(cursor, schema, table, frame, skip_existing=False):
    columns = COLUMNS[table]
    frame = frame[[name for name, _ in columns]]
    names = ", ".join(f"[{name}]" for name, _ in columns)
    shape = ", ".join(f"[{name}] {kind} '$[{i}]'" for i, (name, kind) in enumerate(columns))
    sql = (f"INSERT INTO [{schema}].[{table}] ({names}) SELECT {names} "
           f"FROM OPENJSON(CAST(DECOMPRESS(%s) AS VARCHAR(MAX))) WITH ({shape}) AS j")
    if skip_existing:
        match = " AND ".join(f"t.[{key}] = j.[{key}]" for key in KEYS[table])
        sql += f" WHERE NOT EXISTS (SELECT 1 FROM [{schema}].[{table}] t WHERE {match})"
    for start in range(0, len(frame), CHUNK_ROWS):
        payload = gzip.compress(_json_rows(frame.iloc[start:start + CHUNK_ROWS]).encode("ascii"), 6)
        cursor.execute(sql, (payload,))
    return len(frame)


# ----------------------------------------------------------------------
# The model's outputs
# ----------------------------------------------------------------------

def _reasons(view):
    return ",".join(view.get("reasons") or []) or None, " | ".join(view.get("reasonTexts") or []) or None


# Homepage suggestions of one pharmacy as rows (reminders first, as shown).
def suggestion_rows(service, pharmacy_id, run_id):
    rows = []
    for position, view in enumerate(service.suggestions(pharmacy_id, 12)["items"], 1):
        codes, text = _reasons(view)
        regular = view.get("type") == "regular"
        rows.append((run_id, pharmacy_id, position, view.get("type"), view["rank"] + 1 if regular else None,
                     int(view["productId"]), view.get("genericId"), view.get("score"), codes, text))
    return rows


# Reorder list of one pharmacy as rows, the longest overdue first.
def reminder_rows(service, pharmacy_id, run_id):
    rows = []
    for position, view in enumerate(service.reorders(pharmacy_id)["items"], 1):
        codes, text = _reasons(view)
        rows.append((run_id, pharmacy_id, position, int(view["productId"]), view.get("genericId"),
                     view.get("score"), view.get("purchaseCount"), view.get("intervalDays"),
                     view.get("lastPurchaseDate"), view.get("dueDate"), view.get("daysUntilDue"),
                     view.get("overdueDays"), codes, text))
    return rows


def _frame(table, rows):
    frame = pd.DataFrame(rows, columns=[name for name, _ in COLUMNS[table]])
    for name, kind in COLUMNS[table]:
        if kind.startswith("DATETIME"):
            frame[name] = pd.to_datetime(frame[name])
        elif kind in ("INT", "BIGINT"):
            # Nullable integers: a column with gaps must not turn 1 into 1.0,
            # which SQL Server refuses for an INT column.
            frame[name] = pd.to_numeric(frame[name]).astype("Int64")
    return frame


# Each pharmacy's most alike pharmacies (src/profiles.py), most alike first.
def similar_frame(service, run_id):
    profiles = service.engine.snapshot.profiles
    ids = np.asarray(profiles.pharmacies, dtype=np.int64)
    neighbors, similarity = np.asarray(profiles.neighbors), np.asarray(profiles.similarity)
    rows, ranks = np.indices(neighbors.shape)
    keep = (similarity > 0) & (neighbors != rows)
    frame = pd.DataFrame({"RunID": run_id, "MainAccount_ID": ids[rows[keep]],
                          "Similarity": similarity[keep].astype(float).round(4),
                          "SimilarMainAccount_ID": ids[neighbors[keep]], "Order": ranks[keep]})
    frame = frame.sort_values(["MainAccount_ID", "Order"])
    frame["Rank"] = frame.groupby("MainAccount_ID").cumcount() + 1
    return frame


# The rules between generic groups (the website's rules page), strongest first.
def rule_frames(service, run_id):
    rules = sorted(service.site.rules_list, key=lambda rule: (-rule["lift"], -rule["confidence"]))
    names = getattr(service, "_generic_names", {})
    heads, items = [], []
    for rule_id, rule in enumerate(rules, 1):
        heads.append((run_id, rule_id, float(rule["support"]), float(rule["confidence"]), float(rule["lift"])))
        for side in ("antecedents", "consequents"):
            for generic in sorted(rule[side]):
                items.append((run_id, rule_id, side[:-1], generic, names.get(generic)))
    return _frame("BasketRules", heads), _frame("BasketRuleItems", items)


def _version(service):
    tag = os.environ.get("IMAGE_TAG") or (read_env(ENV_PATH).get("IMAGE_TAG") if ENV_PATH.exists() else None)
    try:
        from local_store import code_fingerprint
        fingerprint = code_fingerprint()
    except Exception:  # noqa: BLE001 - only a label
        fingerprint = None
    return " ".join(part for part in (tag, fingerprint) if part) or None


# Write one run of a built service's outputs and return its counts.
# conn: an open connection (default: a new one from the DB_* settings).
# pharmacies: the pharmacies to write lists for (default: all with history).
def export_outputs(service, schema, conn=None, log=print, now=None, history_days=REC_HISTORY_DAYS,
                   pharmacies=None):
    _check(schema)
    own = conn is None
    conn = conn or connect()
    run_id = None
    now = now or datetime.now()
    cursor = conn.cursor()
    try:
        ensure_tables(cursor, schema)
        conn.commit()
        _drop_unfinished(cursor, schema, now)
        conn.commit()
        meta = service.meta()
        cursor.execute(
            f"INSERT INTO [{schema}].[ModelRuns] (RunDate, Status, DataSource, DataStartDate, DataEndDate, "
            "PharmacyCount, ProductCount, BuildSeconds, ModelVersion) OUTPUT INSERTED.RunID "
            "VALUES (%s, 'writing', %s, %s, %s, %s, %s, %s, %s)",
            (now.replace(microsecond=0), meta.get("dataSource"), _date(meta.get("dataStartDate")),
             _date(meta.get("dataEndDate")), meta.get("pharmacyCount"), meta.get("productCount"),
             meta.get("buildSeconds"), _version(service)))
        run_id = int(cursor.fetchone()[0])
        conn.commit()
        log(f"  run {run_id}: similar pharmacies and rules ...")
        similar = similar_frame(service, run_id)
        insert_rows(cursor, schema, "SimilarPharmacies", similar)
        heads, items = rule_frames(service, run_id)
        insert_rows(cursor, schema, "BasketRules", heads)
        insert_rows(cursor, schema, "BasketRuleItems", items)
        conn.commit()

        if pharmacies is None:
            pharmacies = [int(p) for p in service.engine.snapshot.profiles.pharmacies]
        counts = {"suggestions": 0, "reminders": 0}
        for start in range(0, len(pharmacies), PHARMACY_BATCH):
            batch = pharmacies[start:start + PHARMACY_BATCH]
            suggestions = [row for p in batch for row in suggestion_rows(service, p, run_id)]
            reminders = [row for p in batch for row in reminder_rows(service, p, run_id)]
            counts["suggestions"] += insert_rows(cursor, schema, "PharmacySuggestions",
                                                 _frame("PharmacySuggestions", suggestions))
            counts["reminders"] += insert_rows(cursor, schema, "ReorderReminders",
                                               _frame("ReorderReminders", reminders))
            conn.commit()
            done = start + len(batch)
            if done % (PHARMACY_BATCH * 4) == 0 or done == len(pharmacies):
                log(f"  run {run_id}: lists of {done:,} / {len(pharmacies):,} pharmacies written")

        cursor.execute(
            f"UPDATE [{schema}].[ModelRuns] SET Status = 'complete', FinishedAt = %s, SuggestionRows = %s, "
            "ReminderRows = %s, RuleCount = %s, SimilarRows = %s WHERE RunID = %s",
            (datetime.now().replace(microsecond=0), counts["suggestions"], counts["reminders"],
             len(heads), len(similar), run_id))
        conn.commit()
        _drop_old(cursor, schema, run_id, now - timedelta(days=history_days))
        conn.commit()
        return {"run_id": run_id, **counts, "rules": len(heads), "similar": len(similar)}
    except BaseException as error:
        conn.rollback()
        if run_id is not None:
            try:
                _delete_runs(cursor, schema, f"RunID = {run_id}")
                cursor.execute(f"UPDATE [{schema}].[ModelRuns] SET Status = 'failed', FinishedAt = %s, "
                               "Error = %s WHERE RunID = %s",
                               (datetime.now().replace(microsecond=0), f"{type(error).__name__}: {error}"[:1000],
                                run_id))
                conn.commit()
            except Exception:  # noqa: BLE001 - the first error is the one to report
                conn.rollback()
        raise
    finally:
        if own:
            conn.close()


def _date(value):
    return None if value is None else pd.Timestamp(value).to_pydatetime().replace(microsecond=0)


# Delete the rows of the runs that match a condition on ModelRuns.
def _delete_runs(cursor, schema, condition, tables=RUN_TABLES):
    for table in tables:
        cursor.execute(f"DELETE FROM [{schema}].[{table}] WHERE RunID IN "
                       f"(SELECT RunID FROM [{schema}].[ModelRuns] WHERE {condition})")


# Mark runs cut off while writing as failed and remove their rows.
def _drop_unfinished(cursor, schema, now):
    cursor.execute(f"SELECT RunID FROM [{schema}].[ModelRuns] WHERE Status = 'writing' AND RunDate < %s",
                   (now - STALE_RUN,))
    for (run_id,) in cursor.fetchall():
        _delete_runs(cursor, schema, f"RunID = {int(run_id)}")
        cursor.execute(f"UPDATE [{schema}].[ModelRuns] SET Status = 'failed', "
                       "Error = 'Stopped before it was complete.' WHERE RunID = %s", (run_id,))


# Keep suggestions and reminders of runs since `since`, everything else only
# of the newest run; ModelRuns keeps every run.
def _drop_old(cursor, schema, run_id, since):
    _delete_runs(cursor, schema, f"RunID < {int(run_id)}",
                 ("BasketRules", "BasketRuleItems", "SimilarPharmacies"))
    for table in ("PharmacySuggestions", "ReorderReminders"):
        cursor.execute(f"DELETE FROM [{schema}].[{table}] WHERE RunID IN (SELECT RunID FROM "
                       f"[{schema}].[ModelRuns] WHERE RunDate < %s OR Status = 'failed')", (since,))


# Write a freshly built service's outputs in a background thread when
# DB_STORE_SCHEMA is set; a failure is logged, never raised. Returns the thread.
def export_in_background(service, log=print):
    try:
        schema = store_schema()
    except ValueError as error:
        log(f"WARNING: {error} The model's outputs are not saved in the database.")
        return None
    if schema is None:
        return None

    def run():
        try:
            log(f"Saving the model's outputs in the database schema {schema} ...")
            counts = export_outputs(service, schema, log=log)
            log(f"Saved the model's outputs in the database schema {schema} (run {counts['run_id']}: "
                f"{counts['suggestions']:,} suggestions, {counts['reminders']:,} reminders, "
                f"{counts['rules']:,} rules, {counts['similar']:,} similar pharmacies).")
        except Exception as error:  # noqa: BLE001 - the website works without it
            log(f"WARNING: the model's outputs were not saved in the database schema "
                f"({type(error).__name__}: {error}).")

    thread = threading.Thread(target=run, name="db-export", daemon=True)
    thread.start()
    return thread


# ----------------------------------------------------------------------
# Website feedback
# ----------------------------------------------------------------------

# Sends the events of the local feedback file to the schema's UserFeedback.
class FeedbackSync:
    def __init__(self, schema, path=FEEDBACK_DB, interval=FEEDBACK_SYNC_SECONDS,
                 retry=FEEDBACK_SYNC_RETRY_SECONDS, log=print, connect_fn=connect):
        _check(schema)
        self.schema, self.path, self.interval, self.retry = schema, Path(path), interval, retry
        self.log, self.connect_fn = log, connect_fn
        # Where the events were last sent: a new database or schema starts from the first event.
        self.target = f"sent:{db_settings().get('DB_NAME')}.{schema}"
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        self._thread = threading.Thread(target=self._run, name="feedback-sync", daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()

    # Send the next events not sent yet (at most `limit`); return how many.
    def sync_once(self, conn, limit=FEEDBACK_BATCH):
        if not self.path.exists():
            return 0
        local = sqlite3.connect(str(self.path), timeout=30)
        try:
            if local.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'").fetchone() is None:
                return 0
            with local:
                local.execute("CREATE TABLE IF NOT EXISTS db_sync (key TEXT PRIMARY KEY, value TEXT)")
                local.execute("INSERT OR IGNORE INTO db_sync VALUES ('source_id', ?)", (uuid.uuid4().hex,))
            state = dict(local.execute("SELECT key, value FROM db_sync").fetchall())
            last = int(state.get(self.target) or 0)
            rows = local.execute(
                "SELECT rowid, created_at, pharmacy_id, product_id, event, page, recommendation_type, "
                "rank, score, reasons FROM events WHERE rowid > ? ORDER BY rowid LIMIT ?",
                (last, limit)).fetchall()
            if not rows:
                return 0
            frame = pd.DataFrame(rows, columns=["LocalEventID", "EventDate", "MainAccount_ID", "ProductMain_ID",
                                                "EventType", "Page", "RecommendationType", "Rank", "Score",
                                                "ReasonCodes"])
            frame.insert(0, "SourceID", state["source_id"])
            frame["EventDate"] = pd.to_datetime(frame["EventDate"], format="ISO8601")
            frame["ReasonCodes"] = frame["ReasonCodes"].replace("", None)
            insert_rows(conn.cursor(), self.schema, "UserFeedback", frame, skip_existing=True)
            conn.commit()
            with local:
                local.execute("INSERT OR REPLACE INTO db_sync VALUES (?, ?)", (self.target, str(rows[-1][0])))
            return len(rows)
        finally:
            local.close()

    def _run(self):
        conn, failing, delay = None, False, 0
        while not self._stop.wait(delay):
            try:
                if conn is None:
                    conn = self.connect_fn()
                    ensure_tables(conn.cursor(), self.schema)
                    conn.commit()
                while self.sync_once(conn) == FEEDBACK_BATCH:
                    pass
                if failing:
                    self.log("Website events are sent to the database again.")
                failing, delay = False, self.interval
            except Exception as error:  # noqa: BLE001 - kept locally, retried
                if not failing:
                    self.log(f"WARNING: website events can't be sent to the database "
                             f"({type(error).__name__}: {error}); they are kept and sent later.")
                failing, delay = True, self.retry
                try:
                    if conn is not None:
                        conn.close()
                except Exception:  # noqa: BLE001
                    pass
                conn = None


# Start sending the website's events when DB_STORE_SCHEMA is set; returns the
# FeedbackSync, or None.
def start_feedback_sync(path=FEEDBACK_DB, log=print):
    try:
        schema = store_schema()
    except ValueError as error:
        log(f"WARNING: {error} Website events are not sent to the database.")
        return None
    return FeedbackSync(schema, path, log=log).start() if schema else None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--export", action="store_true",
                        help="Write the outputs of the saved model (Data/model.pkl) now.")
    parser.add_argument("--sync-feedback", action="store_true",
                        help="Send the website events not sent yet.")
    args = parser.parse_args()
    schema = store_schema()
    if schema is None:
        raise SystemExit(f"Set DB_STORE_SCHEMA in {ENV_PATH} (e.g. DB_STORE_SCHEMA=rec).")
    connection = connect()
    try:
        cur = connection.cursor()
        ensure_tables(cur, schema)
        connection.commit()
        if args.export:
            import local_store

            # The saved model, even when the code changed since (its outputs are what is served).
            saved = local_store.load_model(fingerprint=local_store.store_info().get("model_fingerprint"))
            if saved is None:
                raise SystemExit("There is no saved model (Data/model.pkl).")
            saved = saved._attach(FEEDBACK_DB, local_store.LOCAL_STORE_DB)
            print(export_outputs(saved, schema, conn=connection))
        if args.sync_feedback:
            sync = FeedbackSync(schema)
            total = 0
            while (sent := sync.sync_once(connection)) > 0:
                total += sent
            print(f"Sent {total} events.")
        cur.execute("SELECT DB_NAME()")
        print(f"Database {cur.fetchone()[0]}, schema {schema}.")
        cur.execute(f"SELECT TOP 5 RunID, RunDate, Status, SuggestionRows, ReminderRows, RuleCount, SimilarRows "
                    f"FROM [{schema}].[ModelRuns] ORDER BY RunID DESC")
        for row in cur.fetchall():
            print("  run", *row)
        for table in COLUMNS:
            cur.execute(f"SELECT COUNT_BIG(*) FROM [{schema}].[{table}]")
            print(f"  {table:22s} {cur.fetchone()[0]:>12,}")
    finally:
        connection.close()
