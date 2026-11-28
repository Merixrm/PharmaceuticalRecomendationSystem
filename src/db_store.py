"""Keep a copy of the processed data in a schema of the sales database.

With DB_STORE_SCHEMA set (in .env or the environment, e.g. "rec"), every time
the API reads fresh data it also saves the processed tables - the same ones as
Data/local_store.sqlite (customers, sales, products, stock, pharmacies,
orders, generic_mapping) plus a store_info table - in that schema of the
database DB_NAME names, creating the schema and the tables when they are
missing. Unset, nothing is written to the database. Data/local_store.sqlite
stays: the API reads its data back from there, never from this schema.

Each save replaces the whole set at once: the tables are written as
<name>__new and swapped in one transaction, so a reader never sees half of
them. A failed save is logged and does not stop the model's build.

The rows are sent gzip-compressed as JSON and unpacked by SQL Server
(DECOMPRESS, OPENJSON; SQL Server 2016 or later): over an SSH tunnel that is
about twice as fast as plain inserts (5 million sales rows in ~3 minutes).

Run by hand:
    python src/db_store.py          # print the schema's store_info and row counts
    python src/db_store.py --push   # copy Data/local_store.sqlite into the schema now
"""

from datetime import datetime
import gzip
import os
from pathlib import Path
import re

import pandas as pd

from database import ENV_PATH, connect, read_env

TABLES = ("customers", "sales", "products", "stock", "pharmacies", "orders", "generic_mapping")
CHUNK_ROWS = 100_000
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
NEW = "__new"


# The configured schema, or None when the copy is turned off.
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


# The frames to save, by table name, from a database.SourceData.
def _frames(source):
    frames = {name: getattr(source, name) for name in TABLES[:-1]}
    frames["generic_mapping"] = pd.DataFrame(sorted(source.generic_mapping.items()),
                                             columns=["ProductMain_ID", "generic_id"])
    return {name: frame for name, frame in frames.items() if frame is not None}


# SQL Server type of a column.
def _sql_type(series):
    kind = series.dtype
    if pd.api.types.is_bool_dtype(kind):
        return "BIT"
    if pd.api.types.is_integer_dtype(kind):
        return "BIGINT"
    if pd.api.types.is_float_dtype(kind):
        return "FLOAT"
    if pd.api.types.is_datetime64_any_dtype(kind):
        return "DATETIME2(3)"
    # Text: NVARCHAR counts UTF-16 units; a whole new table is written each
    # time, so the longest current value is enough.
    longest = series.dropna().astype(str).map(lambda text: len(text.encode("utf-16-le")) // 2).max()
    longest = 1 if pd.isna(longest) else int(longest)
    return f"NVARCHAR({longest})" if longest <= 4000 else "NVARCHAR(MAX)"


# Column definitions for CREATE TABLE and OPENJSON ... WITH.
def _columns(frame):
    for column in frame.columns:
        if not NAME.fullmatch(str(column)):
            raise ValueError(f"Column name {column!r} can't be used as a SQL Server column.")
    return [(column, _sql_type(frame[column])) for column in frame.columns]


# JSON arrays of the rows; dates as text SQL Server reads, missing values as null.
def _json_rows(frame):
    frame = frame.copy()
    for column in frame.columns:
        if pd.api.types.is_datetime64_any_dtype(frame[column].dtype):
            frame[column] = frame[column].dt.strftime("%Y-%m-%dT%H:%M:%S.%f").str[:23]
    # force_ascii keeps Persian text as \u escapes: the payload is plain ASCII.
    return frame.to_json(orient="values", force_ascii=True)


# Write one frame as schema.<name>__new.
def _write_table(cursor, schema, name, frame):
    columns = _columns(frame)
    table = f"[{schema}].[{name}{NEW}]"
    cursor.execute(f"DROP TABLE IF EXISTS {table}")
    cursor.execute(f"CREATE TABLE {table} ("
                   + ", ".join(f"[{column}] {kind} NULL" for column, kind in columns) + ")")
    names = ", ".join(f"[{column}]" for column, _ in columns)
    shape = ", ".join(f"[{column}] {kind} '$[{i}]'" for i, (column, kind) in enumerate(columns))
    insert = (f"INSERT INTO {table} WITH (TABLOCK) ({names}) SELECT {names} "
              f"FROM OPENJSON(CAST(DECOMPRESS(%s) AS VARCHAR(MAX))) WITH ({shape})")
    for start in range(0, len(frame), CHUNK_ROWS):
        payload = gzip.compress(_json_rows(frame.iloc[start:start + CHUNK_ROWS]).encode("ascii"), 6)
        cursor.execute(insert, (payload,))
    if name == "sales":
        cursor.execute(f"CREATE INDEX [sales_pharmacy] ON {table} ([MainAccount_ID])")


# Save every table of source (a database.SourceData) in the schema, replacing
# the previous set; origin says where the data was read. Returns the row
# counts. conn: an open connection (default: a new one from the DB_* settings).
def save_data(source, origin, schema, conn=None, log=print):
    if not NAME.fullmatch(schema or ""):
        raise ValueError(f"Not a plain schema name: {schema!r}.")
    frames = _frames(source)
    own = conn is None
    conn = conn or connect()
    try:
        cursor = conn.cursor()
        cursor.execute(f"IF SCHEMA_ID('{schema}') IS NULL EXEC('CREATE SCHEMA [{schema}]')")
        conn.commit()
        for name, frame in frames.items():
            log(f"  {schema}.{name}: {len(frame):,} rows ...")
            _write_table(cursor, schema, name, frame)
            conn.commit()
        counts = {name: len(frame) for name, frame in frames.items()}
        info = {"data_saved_at": datetime.now().isoformat(timespec="seconds"), "data_origin": origin,
                **{f"rows_{name}": count for name, count in counts.items()}}
        # Swap the new set in at once.
        for name in frames:
            cursor.execute(f"DROP TABLE IF EXISTS [{schema}].[{name}]")
            cursor.execute("EXEC sp_rename %s, %s", (f"{schema}.{name}{NEW}", name))
        cursor.execute(f"DROP TABLE IF EXISTS [{schema}].[store_info]")
        cursor.execute(f"CREATE TABLE [{schema}].[store_info] "
                       "([key] NVARCHAR(100) NOT NULL PRIMARY KEY, [value] NVARCHAR(400) NULL)")
        cursor.executemany(f"INSERT INTO [{schema}].[store_info] VALUES (%s, %s)",
                           [(key, str(value)) for key, value in info.items()])
        conn.commit()
        return counts
    except BaseException:
        conn.rollback()
        raise
    finally:
        if own:
            conn.close()


# Save in the configured schema, if any; a failure is logged, not raised, so
# the model's build goes on with the local store alone.
def save_configured(source, origin, log=print):
    try:
        schema = store_schema()
        if schema is None:
            return None
        log(f"Saving the data in the database schema {schema} ...")
        counts = save_data(source, origin, schema, log=log)
        log(f"Saved the data in the database schema {schema}.")
        return counts
    except Exception as error:  # noqa: BLE001 - the copy is optional
        log(f"WARNING: the data was not saved in the database schema "
            f"({type(error).__name__}: {error}); the local store has it.")
        return None


# The schema's store_info as a dict; empty when nothing was saved yet.
def store_info(schema, conn):
    cursor = conn.cursor()
    cursor.execute("SELECT OBJECT_ID(%s, 'U')", (f"{schema}.store_info",))
    if cursor.fetchone()[0] is None:
        return {}
    cursor.execute(f"SELECT [key], [value] FROM [{schema}].[store_info]")
    return dict(cursor.fetchall())


if __name__ == "__main__":
    import argparse

    import local_store

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--push", action="store_true",
                        help="Copy the data saved in Data/local_store.sqlite into the schema now.")
    args = parser.parse_args()
    schema = store_schema()
    if schema is None:
        raise SystemExit(f"Set DB_STORE_SCHEMA in {ENV_PATH} (e.g. DB_STORE_SCHEMA=rec).")
    connection = connect()
    try:
        if args.push:
            saved = local_store.load_data()
            if saved is None:
                raise SystemExit("Nothing is saved in the local store yet.")
            origin = local_store.store_info().get("data_origin", "local")
            print(f"Copying the local store into {schema} ...")
            save_data(saved, origin, schema, conn=connection)
        cur = connection.cursor()
        cur.execute("SELECT DB_NAME()")
        print(f"Database {cur.fetchone()[0]}, schema {schema}:")
        for key, value in sorted(store_info(schema, connection).items()):
            print(f"  {key:22s} {value}")
    finally:
        connection.close()
