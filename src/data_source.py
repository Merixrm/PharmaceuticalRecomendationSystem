"""Read the model's and the website's data from the configured source.

DATA_SOURCE picks it: "database" reads straight from the sales database
(src/database.py), "csv" reads the CSV files in Data/ (src/csv_store.py).
The value comes from an environment variable DATA_SOURCE, else a DATA_SOURCE
line in .env, else src/config.py. Both sources return the same SourceData.
"""

import os
from pathlib import Path

from config import DATA_SOURCE
from database import ENV_PATH, load_from_database, read_env

SOURCES = ("database", "csv")


# Return the configured data source: "database" or "csv".
def data_source(env_path=ENV_PATH):
    value = os.environ.get("DATA_SOURCE")
    if not value and env_path is not None and Path(env_path).exists():
        value = read_env(env_path).get("DATA_SOURCE")
    value = (value or DATA_SOURCE).strip().lower()
    if value not in SOURCES:
        raise ValueError(f"DATA_SOURCE must be one of {', '.join(SOURCES)}, not {value!r}.")
    return value


# Read every table from the given source (default: the configured one).
def load_data(source=None, log=print):
    source = source or data_source()
    log(f"Data source: {source}")
    if source == "csv":
        from csv_store import load_csv

        return load_csv(log=log)
    return load_from_database(log=log)
