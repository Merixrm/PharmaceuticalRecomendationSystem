"""Read the model's and the website's data straight from the sales database.

Reads the SQL Server database configured in .env (DB_HOST, DB_PORT, DB_USER,
DB_PASSWORD, DB_NAME; environment variables of the same name win), usually
through an SSH tunnel, with read-only queries. load_from_database returns every
table the model and the website need as in-memory DataFrames; nothing is
written to disk. With DATA_SOURCE "database" the API calls it each time it
builds the model; with "csv" it reads the files --save-csv writes.

Run by hand:
    python src/database.py              # read everything and print the row counts
    python src/database.py --save-csv   # also write the tables as CSV files in Data/
    python src/database.py --review     # also write Data/generic_review.csv for a pharmacist
"""

from dataclasses import dataclass
import os
from pathlib import Path
import re

import pandas as pd

from config import (
    CATCH_ALL_GENERIC_CODES,
    CATCH_ALL_GENERIC_NAME,
    CATCH_ALL_MIN_SHARE,
    CUSTOMER_COMPANY_TYPE,
    DATA_START_DATE,
    GENERIC_OVERRIDES_CSV,
    GENERIC_REVIEW_CSV,
    RIAL_PER_TOMAN,
    SALES_CHUNK_ROWS,
    SALES_COLUMNS,
    SERVING_WAREHOUSE_DAYS,
)
from products import own_group

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

# ----------------------------------------------------------------------
# Queries. Every query only reads, and uses NOLOCK so that reading never
# blocks the live database. %(name)s values are passed as parameters.
# ----------------------------------------------------------------------

# Paid purchase lines of the served pharmacies: undeleted, non-draft orders,
# undeleted lines with a positive quantity, without free gift lines.
SALES_SQL = """
SELECT s.SalesOrders_ID, s.MainAccount_ID, b.ProductMain_ID, d.Qty, s.CreateDate
FROM WM.SalesOrders s WITH (NOLOCK)
JOIN Accounts.MainAccount m WITH (NOLOCK) ON m.MainAccount_ID = s.MainAccount_ID
JOIN WM.SalesOrderDetails d WITH (NOLOCK) ON d.SalesOrders_ID = s.SalesOrders_ID
JOIN Product.BarcodeMain b WITH (NOLOCK) ON b.BarcodeMain_ID = d.BarcodeMain_ID
WHERE s.IsDeleted = 0 AND s.IsDraft = 0 AND s.CreateDate >= %(start)s
  AND m.CompanyType_ID = %(company_type)s
  AND d.IsDeleted = 0 AND d.Qty > 0 AND ISNULL(d.IsSysOffer, 0) = 0
"""

# Location of every served pharmacy (missing coordinates are dropped later).
CUSTOMERS_SQL = """
SELECT MainAccount_ID, LatitudePoint, LongitudePoint, CompanyType_ID, DepID
FROM Accounts.MainAccount WITH (NOLOCK)
WHERE CompanyType_ID = %(company_type)s
"""

# Order headers of the served pharmacies, for purchase history and warehouses.
ORDERS_SQL = """
SELECT s.SalesOrders_ID, s.MainAccount_ID, s.CreateDate, s.WareHouse_ID,
       st.Title AS status, s.SalesOrderDetailsSumSOItemNetAmount AS net_amount_rial
FROM WM.SalesOrders s WITH (NOLOCK)
JOIN Accounts.MainAccount m WITH (NOLOCK) ON m.MainAccount_ID = s.MainAccount_ID
LEFT JOIN WM.SalesOrders_StateInfo st WITH (NOLOCK) ON st.SalesOrders_StateInfo_ID = s.StateID
WHERE s.IsDeleted = 0 AND s.IsDraft = 0 AND s.CreateDate >= %(start)s
  AND m.CompanyType_ID = %(company_type)s
"""

# Product catalog with the price of the newest priced barcode of each product.
PRODUCTS_SQL = """
SELECT p.ProductMain_ID, p.K_Name AS name, p.GenericCode AS generic_code,
       p.GenericName AS generic_name, rc.Title AS category, pr.ProducerName AS producer,
       p.IsActive AS is_active, p.IsDeleted AS is_deleted,
       price.BarcodeSalePrice AS price_rial, price.BarcodeEndUserPrice AS consumer_price_rial
FROM Product.ProductMain p WITH (NOLOCK)
LEFT JOIN Product.RemedyCategory rc WITH (NOLOCK) ON rc.RemedyCategory_ID = p.RemedyCategory_ID
LEFT JOIN Accounts.Producer pr WITH (NOLOCK) ON pr.Producer_ID = p.Producer_ID
OUTER APPLY (
    SELECT TOP 1 b.BarcodeSalePrice, b.BarcodeEndUserPrice
    FROM Product.BarcodeMain b WITH (NOLOCK)
    WHERE b.ProductMain_ID = p.ProductMain_ID AND b.IsDeleted = 0 AND b.BarcodeSalePrice > 0
    ORDER BY b.BarcodeMain_ID DESC
) price
"""

# Sellable stock (on hand minus reserved) per warehouse and product.
STOCK_SQL = """
SELECT WareHouse_ID, ProductMain_ID, SUM(Mojodi - ISNULL(MojodiReserve, 0)) AS available
FROM WM.Stock WITH (NOLOCK)
WHERE IsDeleted = 0
GROUP BY WareHouse_ID, ProductMain_ID
HAVING SUM(Mojodi - ISNULL(MojodiReserve, 0)) > 0
"""

# Profile of every served pharmacy.
PHARMACIES_SQL = """
SELECT m.MainAccount_ID, m.AccountName AS name, m.DefaultAddress AS address,
       m.DefaultTel AS phone, m.DefaultMobile AS mobile,
       t.Title AS town, pv.Title AS province
FROM Accounts.MainAccount m WITH (NOLOCK)
LEFT JOIN General.Towns t WITH (NOLOCK) ON t.Towns_ID = m.Towns_ID
LEFT JOIN General.Provinces pv WITH (NOLOCK) ON pv.Provinces_ID = m.Provinces_ID
WHERE m.CompanyType_ID = %(company_type)s
"""

WAREHOUSES_SQL = """
SELECT WareHouse_ID, WareHouseTitle AS warehouse_title FROM Accounting.WareHouse WITH (NOLOCK)
"""


# ----------------------------------------------------------------------
# Connection
# ----------------------------------------------------------------------

# Read KEY=value lines of a .env file, ignoring comments and blank lines.
def read_env(path=ENV_PATH):
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


# The database could not be reached or a query failed on the way; the API
# retries the build later (see api.py).
class DatabaseUnavailable(RuntimeError):
    pass


# Return the DB_* settings: environment variables win over the .env file
# (a missing .env file is fine when the environment has them all).
def db_settings(env_path=ENV_PATH):
    path = Path(env_path)
    settings = read_env(path) if path.exists() else {}
    for key in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME"):
        if os.environ.get(key):
            settings[key] = os.environ[key]
    return settings


# Open a connection with the DB_* settings; fail clearly when one is missing.
def connect(env_path=ENV_PATH):
    import pymssql

    settings = db_settings(env_path)
    missing = [key for key in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")
               if not settings.get(key)]
    if missing:
        raise RuntimeError(f"Set {', '.join(missing)} in {env_path}.")
    try:
        return pymssql.connect(
            server=settings["DB_HOST"], port=int(settings["DB_PORT"]),
            user=settings["DB_USER"], password=settings["DB_PASSWORD"],
            database=settings["DB_NAME"], login_timeout=30, timeout=3600, charset="UTF-8",
        )
    except pymssql.Error as error:
        raise DatabaseUnavailable(
            f"Can't connect to the database at {settings['DB_HOST']}:{settings['DB_PORT']} "
            f"(is the SSH tunnel open?): {error}") from error


# Run a query and return its rows as a DataFrame.
def read_frame(conn, sql, params=None):
    cursor = conn.cursor()
    cursor.execute(sql, params or {})
    columns = [column[0] for column in cursor.description]
    return pd.DataFrame(cursor.fetchall(), columns=columns)


# ----------------------------------------------------------------------
# Value cleaning
# ----------------------------------------------------------------------

# Collapse tabs, line breaks and repeated spaces in a database text value.
def clean_text(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


# Convert a Rial amount to whole Toman; missing amounts stay missing.
def to_toman(rial):
    if rial is None or pd.isna(rial):
        return None
    return int(round(float(rial) / RIAL_PER_TOMAN))


# ----------------------------------------------------------------------
# Derived data
# ----------------------------------------------------------------------

# Tell whether a GenericName is a broad category such as "FOOD SUPPLEMENTS".
def is_category_name(name):
    letters = " ".join(re.sub(r"[^A-Z]", " ", str(name).upper()).split())
    return bool(letters) and re.fullmatch(CATCH_ALL_GENERIC_NAME, letters) is not None


# Return the codes that are categories by name: at least min_share of their
# products with a GenericName carry a category name. Placeholder names without
# letters, such as "1", do not count as names.
def category_codes(products, min_share=CATCH_ALL_MIN_SHARE):
    if "generic_name" not in products:
        return set()
    named = pd.DataFrame({"code": products["generic_code"].map(clean_text),
                          "name": products["generic_name"].map(clean_text)}).dropna()
    named = named[named["name"].str.contains(r"[^\W\d_]", regex=True)]
    if named.empty:
        return set()
    share = named["name"].map(is_category_name).groupby(named["code"]).mean()
    return set(share[share >= min_share].index)


# Read the hand-checked corrections: product ID -> "own" (a group of its own)
# or the "GEN-<code>" group it belongs to. A missing file corrects nothing.
def load_overrides(path=GENERIC_OVERRIDES_CSV):
    path = Path(path) if path is not None else None
    if path is None or not path.exists():
        return {}
    rows = pd.read_csv(path, usecols=["ProductMain_ID", "new_group"], dtype=str)
    overrides = {}
    for product_id, group in zip(rows["ProductMain_ID"], rows["new_group"]):
        group = clean_text(group)
        if group != "own" and not (group or "").startswith("GEN-"):
            raise ValueError(f"{path}: new_group of product {product_id} must be "
                             f"'own' or 'GEN-<code>', not {group!r}.")
        overrides[int(product_id)] = group
    return overrides


# Map each product to "GEN-<GenericCode>", or to a group of its own when it has
# no code, the placeholder code "0", or a catch-all category code (listed in
# catch_all or found by category_codes); hand-checked overrides win.
def real_generic_mapping(products, catch_all=CATCH_ALL_GENERIC_CODES, overrides=None):
    catch_all = set(catch_all) | category_codes(products)
    overrides = overrides or {}
    mapping = {}
    for product_id, code in zip(products["ProductMain_ID"], products["generic_code"]):
        product_id, code = int(product_id), clean_text(code)
        if product_id in overrides:
            group = overrides[product_id]
            mapping[product_id] = own_group(product_id) if group == "own" else group
        elif code is None or code == "0" or code in catch_all:
            mapping[product_id] = own_group(product_id)
        else:
            mapping[product_id] = f"GEN-{code}"
    return mapping


# Pick each pharmacy's serving warehouse: the one it ordered from most often in
# the last `days` days before its latest order; ties go to the latest order.
def serving_warehouses(orders, days=SERVING_WAREHOUSE_DAYS):
    if orders.empty:
        return pd.Series(dtype="Int64", name="warehouse_id")
    orders = orders.dropna(subset=["WareHouse_ID"]).copy()
    orders["CreateDate"] = pd.to_datetime(orders["CreateDate"])
    latest = orders.groupby("MainAccount_ID")["CreateDate"].transform("max")
    recent = orders[orders["CreateDate"] >= latest - pd.Timedelta(days=days)]
    counts = recent.groupby(["MainAccount_ID", "WareHouse_ID"]).agg(
        orders=("SalesOrders_ID", "size"), last=("CreateDate", "max")).reset_index()
    counts = counts.sort_values(["MainAccount_ID", "orders", "last"], ascending=[True, False, False])
    best = counts.drop_duplicates("MainAccount_ID").set_index("MainAccount_ID")["WareHouse_ID"]
    return best.astype("int64").rename("warehouse_id")


# ----------------------------------------------------------------------
# Reading the tables
# ----------------------------------------------------------------------

# Every table the model and the website read, as read from the database.
@dataclass
class SourceData:
    customers: pd.DataFrame    # MainAccount_ID, LatitudePoint, LongitudePoint, CompanyType_ID, DepID
    sales: pd.DataFrame        # SALES_COLUMNS: paid purchase lines, CreateDate as datetime
    products: pd.DataFrame     # catalog: name, generic_code, generic_name, generic_id, category,
                               # producer, is_active, is_deleted, price_toman, consumer_price_toman
    generic_mapping: dict      # product ID -> generic group ("GEN-<code>" or "P-<id>")
    stock: pd.DataFrame        # WareHouse_ID, ProductMain_ID, available
    pharmacies: pd.DataFrame   # profile, warehouse_id, warehouse_title
    orders: pd.DataFrame       # SalesOrders_ID, MainAccount_ID, CreateDate, WareHouse_ID, status,
                               # net_amount_toman


# Give the sales lines compact types: integer IDs, float quantities, datetimes.
def _typed_sales(frame):
    return frame.astype({"SalesOrders_ID": "int64", "MainAccount_ID": "int64",
                         "ProductMain_ID": "int64", "Qty": "float64"}).assign(
        CreateDate=pd.to_datetime(frame["CreateDate"]))


# Read the paid purchase lines in chunks of chunk_rows, so that only one chunk
# at a time is held as Python objects.
def read_sales(conn, start=DATA_START_DATE, company_type=CUSTOMER_COMPANY_TYPE,
               chunk_rows=SALES_CHUNK_ROWS):
    cursor = conn.cursor()
    cursor.execute(SALES_SQL, {"start": start, "company_type": company_type})
    parts = []
    while True:
        rows = cursor.fetchmany(chunk_rows)
        if not rows:
            break
        parts.append(_typed_sales(pd.DataFrame(rows, columns=SALES_COLUMNS)))
    if not parts:
        return _typed_sales(pd.DataFrame(columns=SALES_COLUMNS))
    return pd.concat(parts, ignore_index=True)


# Read the product catalog with prices in Toman, and group the products into
# generics (hand-checked overrides applied); return the catalog and mapping.
def read_products(conn, overrides_path=GENERIC_OVERRIDES_CSV):
    products = read_frame(conn, PRODUCTS_SQL)
    products["ProductMain_ID"] = products["ProductMain_ID"].astype("int64")
    for column in ("name", "generic_code", "generic_name", "category", "producer"):
        products[column] = products[column].map(clean_text)
    for column in ("is_active", "is_deleted"):
        products[column] = products[column].fillna(False).astype(bool)
    products["price_toman"] = products.pop("price_rial").map(to_toman).astype("Int64")
    products["consumer_price_toman"] = products.pop("consumer_price_rial").map(to_toman).astype("Int64")
    mapping = real_generic_mapping(products, overrides=load_overrides(overrides_path))
    products["generic_id"] = products["ProductMain_ID"].map(mapping)
    return products, mapping


# Read the served pharmacies' locations.
def read_customers(conn, company_type=CUSTOMER_COMPANY_TYPE):
    customers = read_frame(conn, CUSTOMERS_SQL, {"company_type": company_type})
    customers["MainAccount_ID"] = customers["MainAccount_ID"].astype("int64")
    for column in ("LatitudePoint", "LongitudePoint"):
        customers[column] = pd.to_numeric(customers[column], errors="coerce")
    return customers


# Read the order headers with their status and paid total in Toman.
def read_orders(conn, start=DATA_START_DATE, company_type=CUSTOMER_COMPANY_TYPE):
    orders = read_frame(conn, ORDERS_SQL, {"start": start, "company_type": company_type})
    orders = orders.astype({"SalesOrders_ID": "int64", "MainAccount_ID": "int64"})
    orders["WareHouse_ID"] = orders["WareHouse_ID"].astype("Int64")
    orders["CreateDate"] = pd.to_datetime(orders["CreateDate"])
    orders["status"] = orders["status"].map(clean_text)
    orders["net_amount_toman"] = orders.pop("net_amount_rial").map(to_toman).astype("Int64")
    return orders


# Read the pharmacy profiles with the serving warehouse picked from orders.
def read_pharmacies(conn, orders, company_type=CUSTOMER_COMPANY_TYPE):
    pharmacies = read_frame(conn, PHARMACIES_SQL, {"company_type": company_type})
    pharmacies["MainAccount_ID"] = pharmacies["MainAccount_ID"].astype("int64")
    for column in ("name", "address", "phone", "mobile", "town", "province"):
        pharmacies[column] = pharmacies[column].map(clean_text)
    warehouses = read_frame(conn, WAREHOUSES_SQL)
    warehouses["WareHouse_ID"] = warehouses["WareHouse_ID"].astype("Int64")
    warehouses["warehouse_title"] = warehouses["warehouse_title"].map(clean_text)
    pharmacies = pharmacies.join(serving_warehouses(orders), on="MainAccount_ID")
    pharmacies["warehouse_id"] = pharmacies["warehouse_id"].astype("Int64")
    return pharmacies.merge(warehouses.rename(columns={"WareHouse_ID": "warehouse_id"}),
                            on="warehouse_id", how="left")


# Read the sellable stock per warehouse and product.
def read_stock(conn):
    stock = read_frame(conn, STOCK_SQL)
    return stock.astype({"WareHouse_ID": "int64", "ProductMain_ID": "int64"}).assign(
        available=pd.to_numeric(stock["available"]).astype("float64"))


# Read every table from the database. Without conn, a connection is opened
# with the .env settings and closed again. A failure of the connection or of
# a query is raised as DatabaseUnavailable.
def load_from_database(conn=None, start=DATA_START_DATE, company_type=CUSTOMER_COMPANY_TYPE,
                overrides_path=GENERIC_OVERRIDES_CSV, log=print):
    if conn is None:
        with connect() as connection:
            return load_from_database(connection, start, company_type, overrides_path, log)
    import pymssql

    try:
        log("Reading products ...")
        products, mapping = read_products(conn, overrides_path)
        log("Reading customers ...")
        customers = read_customers(conn, company_type)
        log("Reading orders ...")
        orders = read_orders(conn, start, company_type)
        log("Reading pharmacies ...")
        pharmacies = read_pharmacies(conn, orders, company_type)
        log("Reading stock ...")
        stock = read_stock(conn)
        log("Reading sales lines (the largest query) ...")
        sales = read_sales(conn, start, company_type)
    except pymssql.Error as error:
        raise DatabaseUnavailable(f"Reading from the database failed: {error}") from error
    log(f"Read {len(sales):,} sales lines, {len(orders):,} orders, {len(products):,} products.")
    return SourceData(customers=customers, sales=sales, products=products,
                      generic_mapping=mapping, stock=stock, pharmacies=pharmacies, orders=orders)


# ----------------------------------------------------------------------
# Review list for a pharmacist
# ----------------------------------------------------------------------

# Write the list of products that look misgrouped (see src/name_check.py),
# leaving out products already in the overrides; return the number of rows.
def write_review(source, review_path=GENERIC_REVIEW_CSV, overrides_path=GENERIC_OVERRIDES_CSV):
    from name_check import review_groups

    counts = source.sales["ProductMain_ID"].value_counts().to_dict()
    review = review_groups(source.products, counts, skip=set(load_overrides(overrides_path)))
    path = Path(review_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    review.to_csv(path, index=False, encoding="utf-8")
    return len(review)


if __name__ == "__main__":
    import argparse
    import time

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default=DATA_START_DATE,
                        help="First invoice date to read (YYYY-MM-DD).")
    parser.add_argument("--save-csv", action="store_true",
                        help="Write the tables as CSV files in Data/ (read when DATA_SOURCE is csv).")
    parser.add_argument("--review", action="store_true",
                        help=f"Write the products that look misgrouped to {GENERIC_REVIEW_CSV} "
                             "for a pharmacist.")
    args = parser.parse_args()
    began = time.time()
    data = load_from_database(start=args.start)
    for name in ("customers", "sales", "products", "stock", "pharmacies", "orders"):
        print(f"  {name:11s} {len(getattr(data, name)):>12,} rows")
    if args.save_csv:
        from csv_store import save_csv

        save_csv(data)
        print("Wrote the CSV files in Data/.")
    if args.review:
        count = write_review(data)
        print(f"Listed {count:,} products to check in {GENERIC_REVIEW_CSV}.")
    print(f"Done in {time.time() - began:.0f}s.")
