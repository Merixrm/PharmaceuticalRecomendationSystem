"""Save the database's tables as CSV files in Data/, and read them back.

Used when DATA_SOURCE is "csv" (see src/data_source.py): the model and the
website then read these files instead of the database. save_csv writes the
tables read by src/database.py; load_csv returns them as the same SourceData,
with the same columns and types, so the rest of the code does not care where
the data came from. The files keep the format of the earlier exports:

    Customers.csv     MainAccount_ID, LatitudePoint, LongitudePoint, CompanyType_ID, DepID
    SalesResult.csv   no header: SalesOrders_ID, MainAccount_ID, ProductMain_ID, Qty, CreateDate
    Products.csv      the catalog (generic_id is recomputed on reading, with the overrides)
    Stock.csv         WareHouse_ID, ProductMain_ID, available
    Pharmacies.csv    profile, warehouse_id, warehouse_title
    Orders.csv        SalesOrders_ID, MainAccount_ID, CreateDate, WareHouse_ID, status, net_amount_toman
"""

from pathlib import Path

import pandas as pd

from config import CSV_DIR, GENERIC_OVERRIDES_CSV, SALES_CHUNK_ROWS, SALES_COLUMNS
from database import SourceData, load_overrides, real_generic_mapping

FILES = {
    "customers": "Customers.csv",
    "sales": "SalesResult.csv",
    "products": "Products.csv",
    "stock": "Stock.csv",
    "pharmacies": "Pharmacies.csv",
    "orders": "Orders.csv",
}
PRODUCT_TEXT = ["name", "generic_code", "generic_name", "category", "producer"]
PHARMACY_TEXT = ["name", "address", "phone", "mobile", "town", "province", "warehouse_title"]


# ----------------------------------------------------------------------
# Writing
# ----------------------------------------------------------------------

# Format a quantity without a trailing ".0" when it is a whole number.
def format_qty(qty):
    value = float(qty)
    return str(int(value)) if value.is_integer() else str(value)


# Format timestamps like the sales file: "2025-03-29 10:33:03.140".
def format_dates(dates):
    return pd.to_datetime(dates).dt.strftime("%Y-%m-%d %H:%M:%S.%f").str[:-3]


# Write a file through a temporary sibling so readers never see a partial file.
def _replace(path, write):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    write(temporary)
    temporary.replace(path)


# Write the headerless sales file in chunks, so the text is never built at once.
def _write_sales(sales, path, chunk_rows=SALES_CHUNK_ROWS):
    def write(temporary):
        with open(temporary, "w", newline="", encoding="utf-8") as handle:
            for begin in range(0, len(sales), chunk_rows):
                chunk = sales.iloc[begin:begin + chunk_rows]
                chunk.assign(Qty=chunk["Qty"].map(format_qty),
                             CreateDate=format_dates(chunk["CreateDate"])).to_csv(
                    handle, header=False, index=False, columns=SALES_COLUMNS)

    _replace(path, write)


# Write every table of source to csv_dir; return the number of rows per file.
def save_csv(source, csv_dir=CSV_DIR):
    csv_dir = Path(csv_dir)
    counts = {}
    for name, filename in FILES.items():
        frame = getattr(source, name)
        if frame is None:
            continue
        path = csv_dir / filename
        if name == "sales":
            _write_sales(frame, path)
        else:
            if name == "orders":
                frame = frame.assign(CreateDate=format_dates(frame["CreateDate"]))
            if name == "stock":
                frame = frame.assign(available=frame["available"].map(format_qty))
            _replace(path, lambda temporary, frame=frame: frame.to_csv(
                temporary, index=False, encoding="utf-8"))
        counts[name] = len(frame)
    return counts


# ----------------------------------------------------------------------
# Reading
# ----------------------------------------------------------------------

# Read an optional file; a missing one yields None (the website then shows less).
def _optional(path, **options):
    path = Path(path)
    return pd.read_csv(path, low_memory=False, **options) if path.exists() else None


# Read a required file, with a clear message when it is missing.
def _required(path, **options):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing: write the CSV files with `python src/database.py --save-csv`, "
            "or set DATA_SOURCE=database.")
    return pd.read_csv(path, low_memory=False, **options)


# Read the tables from csv_dir as a SourceData. The generic groups are
# computed from the catalog's codes and the current overrides, as when
# reading the database.
def load_csv(csv_dir=None, overrides_path=GENERIC_OVERRIDES_CSV, log=print):
    csv_dir = Path(csv_dir if csv_dir is not None else CSV_DIR)
    log(f"Reading the CSV files in {csv_dir} ...")
    customers = _required(csv_dir / FILES["customers"])
    customers["MainAccount_ID"] = customers["MainAccount_ID"].astype("int64")
    for column in ("LatitudePoint", "LongitudePoint"):
        customers[column] = pd.to_numeric(customers[column], errors="coerce")

    # Rows with invalid dates become NaT and are dropped by data_preparation.load_sales.
    sales = _required(csv_dir / FILES["sales"], header=None, names=SALES_COLUMNS,
                      dtype={"SalesOrders_ID": "int64", "MainAccount_ID": "int64",
                             "ProductMain_ID": "int64", "Qty": "float64", "CreateDate": str})
    sales["CreateDate"] = pd.to_datetime(sales["CreateDate"], errors="coerce", format="mixed")

    products = _optional(csv_dir / FILES["products"], dtype={c: str for c in PRODUCT_TEXT})
    mapping = {}
    if products is not None:
        products["ProductMain_ID"] = products["ProductMain_ID"].astype("int64")
        if "generic_code" not in products:
            products["generic_code"] = None   # every product a group of its own
        for column in ("is_active", "is_deleted"):
            products[column] = products[column].fillna(False).astype(bool)
        for column in ("price_toman", "consumer_price_toman"):
            products[column] = products[column].astype("Int64")
        mapping = real_generic_mapping(products, overrides=load_overrides(overrides_path))
        products["generic_id"] = products["ProductMain_ID"].map(mapping)

    stock = _optional(csv_dir / FILES["stock"])
    if stock is not None:
        stock = stock.astype({"WareHouse_ID": "int64", "ProductMain_ID": "int64", "available": "float64"})

    pharmacies = _optional(csv_dir / FILES["pharmacies"], dtype={c: str for c in PHARMACY_TEXT})
    if pharmacies is not None:
        pharmacies["MainAccount_ID"] = pharmacies["MainAccount_ID"].astype("int64")
        pharmacies["warehouse_id"] = pharmacies["warehouse_id"].astype("Int64")

    orders = _optional(csv_dir / FILES["orders"], dtype={"status": str})
    if orders is not None:
        orders = orders.astype({"SalesOrders_ID": "int64", "MainAccount_ID": "int64"})
        orders["WareHouse_ID"] = orders["WareHouse_ID"].astype("Int64")
        orders["net_amount_toman"] = orders["net_amount_toman"].astype("Int64")
        orders["CreateDate"] = pd.to_datetime(orders["CreateDate"], format="mixed")

    log(f"Read {len(sales):,} sales lines from the CSV files.")
    return SourceData(customers=customers, sales=sales, products=products, generic_mapping=mapping,
                      stock=stock, pharmacies=pharmacies, orders=orders)
