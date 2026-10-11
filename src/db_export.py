"""Export model inputs and website data from the sales database to Data/.

Reads the SQL Server database configured in .env (DB_HOST, DB_PORT, DB_USER,
DB_PASSWORD, DB_NAME), usually through an SSH tunnel, with read-only queries.
Writes the files the pipeline already reads (SalesResult.csv, Customers.csv),
the real generic mapping, and the product, stock, pharmacy and order files
used by the website.
"""

import csv
import json
from pathlib import Path
import re

import pandas as pd

from config import (
    CATCH_ALL_GENERIC_CODES,
    CUSTOMER_COMPANY_TYPE,
    CUSTOMERS_CSV,
    DATA_DIR,
    EXPORT_START_DATE,
    GENERIC_MAPPING_PATH,
    ORDERS_CSV,
    PHARMACIES_CSV,
    PRODUCTS_CSV,
    RIAL_PER_TOMAN,
    SALES_CSV,
    SERVING_WAREHOUSE_DAYS,
    STOCK_CSV,
)
from products import own_group

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

# ----------------------------------------------------------------------
# Queries. Every query only reads, and uses NOLOCK so that the export never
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


# Open a connection with the DB_* settings; fail clearly when one is missing.
def connect(env_path=ENV_PATH):
    import pymssql

    settings = read_env(env_path)
    missing = [key for key in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")
               if not settings.get(key)]
    if missing:
        raise RuntimeError(f"Set {', '.join(missing)} in {env_path}.")
    return pymssql.connect(
        server=settings["DB_HOST"], port=int(settings["DB_PORT"]),
        user=settings["DB_USER"], password=settings["DB_PASSWORD"],
        database=settings["DB_NAME"], login_timeout=30, timeout=3600, charset="UTF-8",
    )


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


# Format a quantity without a trailing ".0" when it is a whole number.
def format_qty(qty):
    value = float(qty)
    return str(int(value)) if value.is_integer() else str(value)


# Format a timestamp like the sales CSV: "2025-03-29 10:33:03.140".
def format_date(value):
    return pd.Timestamp(value).isoformat(sep=" ", timespec="milliseconds")


# ----------------------------------------------------------------------
# Derived data
# ----------------------------------------------------------------------

# Map each product to "GEN-<GenericCode>", or to a group of its own when it has
# no code, the placeholder code "0", or a catch-all category code.
def real_generic_mapping(products, catch_all=CATCH_ALL_GENERIC_CODES):
    mapping = {}
    for product_id, code in zip(products["ProductMain_ID"], products["generic_code"]):
        code = clean_text(code)
        if code is None or code == "0" or code in catch_all:
            mapping[int(product_id)] = own_group(product_id)
        else:
            mapping[int(product_id)] = f"GEN-{code}"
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
# Writing
# ----------------------------------------------------------------------

# Write a file through a temporary sibling so readers never see a partial file.
def _replace(path, write):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    write(temporary)
    temporary.replace(path)


# Stream the sales lines into the headerless sales CSV and return the row count.
def export_sales(conn, path, start, company_type):
    count = 0

    def write(temporary):
        nonlocal count
        cursor = conn.cursor()
        cursor.execute(SALES_SQL, {"start": start, "company_type": company_type})
        with open(temporary, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            for order_id, pharmacy_id, product_id, qty, created in cursor:
                writer.writerow([order_id, pharmacy_id, product_id, format_qty(qty), format_date(created)])
                count += 1

    _replace(path, write)
    return count


# Write a DataFrame as a CSV with a header row.
def write_csv(frame, path):
    _replace(path, lambda temporary: frame.to_csv(temporary, index=False, encoding="utf-8"))


# Export every file and return the number of rows written per file.
def export_all(conn, output_dir=DATA_DIR, start=EXPORT_START_DATE,
               company_type=CUSTOMER_COMPANY_TYPE, log=print):
    output_dir = Path(output_dir)
    paths = {name: output_dir / Path(default).name for name, default in (
        ("sales", SALES_CSV), ("customers", CUSTOMERS_CSV), ("mapping", GENERIC_MAPPING_PATH),
        ("products", PRODUCTS_CSV), ("stock", STOCK_CSV), ("pharmacies", PHARMACIES_CSV),
        ("orders", ORDERS_CSV))}
    params = {"start": start, "company_type": company_type}
    counts = {}

    log("Products ...")
    products = read_frame(conn, PRODUCTS_SQL)
    for column in ("name", "generic_code", "generic_name", "category", "producer"):
        products[column] = products[column].map(clean_text)
    products["generic_id"] = products["ProductMain_ID"].map(real_generic_mapping(products))
    products["price_toman"] = products.pop("price_rial").map(to_toman).astype("Int64")
    products["consumer_price_toman"] = products.pop("consumer_price_rial").map(to_toman).astype("Int64")
    mapping = dict(zip(products["ProductMain_ID"].astype(int), products["generic_id"]))
    _replace(paths["mapping"], lambda temporary: temporary.write_text(
        json.dumps({str(k): v for k, v in sorted(mapping.items())}, indent=2) + "\n", encoding="utf-8"))
    write_csv(products, paths["products"])
    counts["products"] = len(products)

    log("Customers ...")
    customers = read_frame(conn, CUSTOMERS_SQL, params)
    for column in ("LatitudePoint", "LongitudePoint"):
        customers[column] = pd.to_numeric(customers[column], errors="coerce")
    write_csv(customers, paths["customers"])
    counts["customers"] = len(customers)

    log("Orders ...")
    orders = read_frame(conn, ORDERS_SQL, params)
    orders["status"] = orders["status"].map(clean_text)
    orders["net_amount_toman"] = orders.pop("net_amount_rial").map(to_toman).astype("Int64")
    orders["CreateDate"] = orders["CreateDate"].map(format_date)
    write_csv(orders, paths["orders"])
    counts["orders"] = len(orders)

    log("Pharmacies ...")
    pharmacies = read_frame(conn, PHARMACIES_SQL, params)
    for column in ("name", "address", "phone", "mobile", "town", "province"):
        pharmacies[column] = pharmacies[column].map(clean_text)
    warehouses = read_frame(conn, WAREHOUSES_SQL)
    warehouses["warehouse_title"] = warehouses["warehouse_title"].map(clean_text)
    pharmacies = pharmacies.join(serving_warehouses(orders), on="MainAccount_ID")
    pharmacies["warehouse_id"] = pharmacies["warehouse_id"].astype("Int64")
    pharmacies = pharmacies.merge(warehouses.rename(columns={"WareHouse_ID": "warehouse_id"}),
                                  on="warehouse_id", how="left")
    write_csv(pharmacies, paths["pharmacies"])
    counts["pharmacies"] = len(pharmacies)

    log("Stock ...")
    stock = read_frame(conn, STOCK_SQL)
    stock["available"] = pd.to_numeric(stock["available"]).map(format_qty)
    write_csv(stock, paths["stock"])
    counts["stock"] = len(stock)

    log("Sales lines (the largest query) ...")
    counts["sales"] = export_sales(conn, paths["sales"], start, company_type)
    return counts


if __name__ == "__main__":
    import argparse
    import time

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default=EXPORT_START_DATE,
                        help="First invoice date to export (YYYY-MM-DD).")
    parser.add_argument("--output-dir", default=str(DATA_DIR),
                        help="Folder to write the files to.")
    args = parser.parse_args()
    began = time.time()
    with connect() as connection:
        result = export_all(connection, args.output_dir, args.start)
    for name, rows in result.items():
        print(f"  {name:11s} {rows:>12,} rows")
    print(f"Done in {time.time() - began:.0f}s.")
