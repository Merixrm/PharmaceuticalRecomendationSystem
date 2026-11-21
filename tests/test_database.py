"""Check the database reader's value cleaning, derived data and tables without a database."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import database
from database import (
    CUSTOMERS_SQL,
    ORDERS_SQL,
    PHARMACIES_SQL,
    PRODUCTS_SQL,
    SALES_SQL,
    STOCK_SQL,
    WAREHOUSES_SQL,
    category_codes,
    clean_text,
    db_settings,
    is_category_name,
    load_from_database,
    load_overrides,
    read_env,
    read_sales,
    real_generic_mapping,
    serving_warehouses,
    to_toman,
)


# A stand-in for a pymssql connection: each query returns fixed rows.
class FakeConnection:
    def __init__(self, results):
        self.results = results    # SQL text -> (column names, rows)
        self.executed = []

    def cursor(self):
        return FakeCursor(self)


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection
        self.rows = []

    def execute(self, sql, params):
        self.connection.executed.append((sql, params))
        columns, self.rows = self.connection.results[sql]
        self.description = [(column,) for column in columns]

    def fetchall(self):
        rows, self.rows = self.rows, []
        return rows

    def fetchmany(self, size):
        rows, self.rows = self.rows[:size], self.rows[size:]
        return rows


# Verify the helpers and table reading of src/database.py.
class DatabaseTests(unittest.TestCase):
    # Real codes group brands; catch-all, placeholder and missing codes do not.
    def test_real_generic_mapping(self):
        products = pd.DataFrame({
            "ProductMain_ID": [1, 2, 3, 4, 5, 6],
            "generic_code": ["571", " 571\t", "2101", None, "0", "8256"],
        })
        self.assertEqual(real_generic_mapping(products, frozenset({"2101"})), {
            1: "GEN-571", 2: "GEN-571", 3: "P-3", 4: "P-4", 5: "P-5", 6: "GEN-8256"})

    # Codes whose products mostly carry a category name are categories too; a real
    # generic with one mislabeled product stays a group, a code at exactly half is a
    # category, and placeholder names such as "1" are not counted.
    def test_category_codes(self):
        products = pd.DataFrame({
            "ProductMain_ID": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
            "generic_code": ["80017", "80017", "80017", "1913", "1913", "1913", "80022", "80022",
                             None, "80025", "80025", "80025"],
            "generic_name": ["FOOD SUPPLEMENTS", "_food suplemant", "OMEGA 3",
                             "CELECOXIB 100MG CAP", "Food suplemant", "CELEXIB 100MG CAP",
                             "'FOODSUPPLEMENT", "Folic Acid", "HERBAL MEDICINES",
                             "FOOD SUPPLEMENT", "1", "1"],
        })
        self.assertEqual(category_codes(products), {"80017", "80022", "80025"})
        self.assertEqual(real_generic_mapping(products, frozenset()), {
            1: "P-1", 2: "P-2", 3: "P-3", 4: "GEN-1913", 5: "GEN-1913", 6: "GEN-1913",
            7: "P-7", 8: "P-8", 9: "P-9", 10: "P-10", 11: "P-11", 12: "P-12"})
        self.assertTrue(is_category_name(" Medical Devices "))
        self.assertFalse(is_category_name("ADULT COLD PREPARATION TAB"))
        self.assertFalse(is_category_name(None))

    # Checked corrections move a product to another group or give it its own,
    # whatever its code says; a malformed group is refused.
    def test_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "generic_overrides.csv"
            path.write_text("ProductMain_ID,new_group,name,reason,checked_by\n"
                            "2,GEN-10,b,wrong dose,\n3,own,c,unrelated,\n", encoding="utf-8")
            overrides = load_overrides(path)
            self.assertEqual(overrides, {2: "GEN-10", 3: "own"})
            products = pd.DataFrame({"ProductMain_ID": [1, 2, 3, 4],
                                     "generic_code": ["5", "5", "5", None]})
            self.assertEqual(real_generic_mapping(products, frozenset(), overrides),
                             {1: "GEN-5", 2: "GEN-10", 3: "P-3", 4: "P-4"})
            self.assertEqual(load_overrides(Path(tmp) / "missing.csv"), {})
            path.write_text("ProductMain_ID,new_group\n2,10\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_overrides(path)

    # The warehouse with most recent orders wins; older orders and ties are handled.
    def test_serving_warehouses(self):
        orders = pd.DataFrame([
            (1, 10, "2025-01-01", 7), (2, 10, "2025-01-02", 7), (3, 10, "2025-01-03", 7),
            (4, 10, "2025-06-01", 8), (5, 10, "2025-06-02", 8),        # older orders fall outside 90 days
            (6, 20, "2025-03-01", 1), (7, 20, "2025-03-05", 2),        # tie: the latest order wins
            (8, 30, "2025-03-01", None),
        ], columns=["SalesOrders_ID", "MainAccount_ID", "CreateDate", "WareHouse_ID"])
        result = serving_warehouses(orders, days=90)
        self.assertEqual(result.to_dict(), {10: 8, 20: 2})

    # Database text and money are normalized.
    def test_value_cleaning(self):
        self.assertEqual(clean_text(" قرص\tفوروزمايد \n 40 "), "قرص فوروزمايد 40")
        self.assertIsNone(clean_text("  "))
        self.assertEqual(to_toman(1211970), 121197)
        self.assertIsNone(to_toman(None))

    # The sales lines are fetched in chunks and typed: integer IDs, float
    # quantities (the database returns Decimal) and datetimes.
    def test_read_sales_in_chunks(self):
        rows = [(i, 10, 100 + i, Decimal("2.5") if i == 1 else Decimal(1), datetime(2025, 3, i, 9))
                for i in range(1, 6)]
        conn = FakeConnection({SALES_SQL: (database.SALES_COLUMNS, rows)})
        sales = read_sales(conn, "2025-01-01", 5, chunk_rows=2)
        self.assertEqual(conn.executed[0][1], {"start": "2025-01-01", "company_type": 5})
        self.assertEqual(len(sales), 5)
        self.assertEqual(sales["Qty"].tolist(), [2.5, 1.0, 1.0, 1.0, 1.0])
        self.assertEqual(str(sales["ProductMain_ID"].dtype), "int64")
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(sales["CreateDate"]))
        empty = read_sales(FakeConnection({SALES_SQL: (database.SALES_COLUMNS, [])}))
        self.assertTrue(empty.empty)
        self.assertEqual(list(empty.columns), database.SALES_COLUMNS)

    # load_from_database reads every table into memory, in the shape the model and the
    # website read: prices in Toman, generic groups, the serving warehouse.
    def test_load_from_database(self):
        conn = FakeConnection({
            PRODUCTS_SQL: (["ProductMain_ID", "name", "generic_code", "generic_name", "category", "producer",
                            "is_active", "is_deleted", "price_rial", "consumer_price_rial"],
                           [(1, " قرص  الف ", "571", "X 10MG TAB", "مسکن", "شرکت", True, False,
                             Decimal("120000"), None),
                            (2, "قرص ب", "571", "X 10MG TAB", None, None, True, True, None, None),
                            (3, "پماد", None, None, None, None, False, False, Decimal("5000"), None)]),
            CUSTOMERS_SQL: (["MainAccount_ID", "LatitudePoint", "LongitudePoint", "CompanyType_ID", "DepID"],
                            [(10, Decimal("35.7"), Decimal("51.4"), 5, 1), (20, None, None, 5, 1)]),
            ORDERS_SQL: (["SalesOrders_ID", "MainAccount_ID", "CreateDate", "WareHouse_ID", "status",
                          "net_amount_rial"],
                         [(1, 10, datetime(2025, 3, 1), 7, " پايان ", Decimal("420000")),
                          (2, 10, datetime(2025, 3, 2), None, None, None)]),
            PHARMACIES_SQL: (["MainAccount_ID", "name", "address", "phone", "mobile", "town", "province"],
                             [(10, "داروخانه الف", None, None, None, "تهران", "تهران"),
                              (20, "داروخانه ب", None, None, None, None, None)]),
            WAREHOUSES_SQL: (["WareHouse_ID", "warehouse_title"], [(7, "انبار ۷")]),
            STOCK_SQL: (["WareHouse_ID", "ProductMain_ID", "available"], [(7, 1, Decimal("12"))]),
            SALES_SQL: (database.SALES_COLUMNS, [(1, 10, 1, Decimal(2), datetime(2025, 3, 1))]),
        })
        with tempfile.TemporaryDirectory() as tmp:
            source = load_from_database(conn, overrides_path=Path(tmp) / "none.csv", log=lambda _: None)
        self.assertEqual(source.generic_mapping, {1: "GEN-571", 2: "GEN-571", 3: "P-3"})
        products = source.products.set_index("ProductMain_ID")
        self.assertEqual(products.loc[1, "name"], "قرص الف")
        self.assertEqual(products.loc[1, "price_toman"], 12000)
        self.assertTrue(pd.isna(products.loc[2, "price_toman"]))
        self.assertEqual(products["generic_id"].tolist(), ["GEN-571", "GEN-571", "P-3"])
        self.assertEqual(source.orders["net_amount_toman"].tolist()[0], 42000)
        self.assertEqual(source.orders["status"].tolist()[0], "پايان")
        pharmacies = source.pharmacies.set_index("MainAccount_ID")
        self.assertEqual(pharmacies.loc[10, "warehouse_id"], 7)
        self.assertEqual(pharmacies.loc[10, "warehouse_title"], "انبار ۷")
        self.assertTrue(pd.isna(pharmacies.loc[20, "warehouse_id"]))
        self.assertEqual(source.stock["available"].tolist(), [12.0])
        self.assertEqual(source.customers["LatitudePoint"].tolist()[0], 35.7)
        self.assertEqual(len(source.sales), 1)

    # Environment variables win over .env, so a container can point DB_HOST elsewhere.
    def test_environment_overrides_env_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("DB_HOST=127.0.0.1\nDB_PORT=6033\n", encoding="utf-8")
            with mock.patch.dict(database.os.environ, {"DB_HOST": "host.docker.internal"}):
                self.assertEqual(db_settings(path), {"DB_HOST": "host.docker.internal", "DB_PORT": "6033"})
            with mock.patch.dict(database.os.environ, {"DB_USER": "reader"}, clear=True):
                self.assertEqual(db_settings(Path(tmp) / "missing"), {"DB_USER": "reader"})

    # .env parsing skips comments and keeps values with "=" in them.
    def test_read_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("# comment\nDB_HOST=127.0.0.1\n\nDB_PASSWORD='a=b'\n", encoding="utf-8")
            self.assertEqual(read_env(path), {"DB_HOST": "127.0.0.1", "DB_PASSWORD": "a=b"})


if __name__ == "__main__":
    unittest.main()
