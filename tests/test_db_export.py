"""Check the database export's value cleaning and derived data without a database."""

from pathlib import Path
import sys
import tempfile
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from db_export import (
    category_codes,
    clean_text,
    export_sales,
    incremental_start,
    format_date,
    format_qty,
    is_category_name,
    load_overrides,
    read_env,
    real_generic_mapping,
    serving_warehouses,
    to_toman,
)


# Verify the pure helpers of src/db_export.py.
class DbExportTests(unittest.TestCase):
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

    # Database text, money, quantities and dates are normalized for the CSV files.
    def test_value_cleaning(self):
        self.assertEqual(clean_text(" قرص\tفوروزمايد \n 40 "), "قرص فوروزمايد 40")
        self.assertIsNone(clean_text("  "))
        self.assertEqual(to_toman(1211970), 121197)
        self.assertIsNone(to_toman(None))
        self.assertEqual(format_qty(12.0), "12")
        self.assertEqual(format_qty(2.5), "2.5")
        self.assertEqual(format_date(pd.Timestamp("2025-03-29 10:33:03.14")), "2025-03-29 10:33:03.140")

    # An incremental run keeps the lines before the overlap window and reads the
    # rest again, so a line deleted in the database inside the window disappears.
    def test_incremental_sales_export(self):
        class Cursor:
            def execute(self, sql, params):
                self.params = params
                Connection.params = params
            def __iter__(self):
                return iter([(3, 10, 7, 2.0, pd.Timestamp("2025-03-20 09:00")),
                             (4, 10, 8, 1.0, pd.Timestamp("2025-03-28 10:00"))])

        class Connection:
            params = None
            def cursor(self):
                return Cursor()

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SalesResult.csv"
            self.assertIsNone(incremental_start(path))
            path.write_text("1,10,5,1,2025-02-01 08:00:00.000\n"
                            "2,10,6,1,2025-03-20 08:00:00.000\n"
                            "9,10,6,1,2025-03-25 08:00:00.000\n", encoding="utf-8")
            since = incremental_start(path, overlap_days=10)
            self.assertEqual(since, "2025-03-15")
            count = export_sales(Connection(), path, "2025-01-01", 5, keep_before=since)
            self.assertEqual(Connection.params["start"], "2025-03-15")
            self.assertEqual(count, 3)
            self.assertEqual(path.read_text(encoding="utf-8").splitlines(), [
                "1,10,5,1,2025-02-01 08:00:00.000",
                "3,10,7,2,2025-03-20 09:00:00.000",
                "4,10,8,1,2025-03-28 10:00:00.000"])

    # .env parsing skips comments and keeps values with "=" in them.
    def test_read_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("# comment\nDB_HOST=127.0.0.1\n\nDB_PASSWORD='a=b'\n", encoding="utf-8")
            self.assertEqual(read_env(path), {"DB_HOST": "127.0.0.1", "DB_PASSWORD": "a=b"})


if __name__ == "__main__":
    unittest.main()
