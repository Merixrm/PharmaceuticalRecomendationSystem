"""Check the CSV files: written tables read back the same, and DATA_SOURCE picks the source."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import data_source
from csv_store import load_csv, save_csv
from test_service import make_source


# Verify src/csv_store.py and src/data_source.py.
class CsvStoreTests(unittest.TestCase):
    # Every table survives writing and reading with its values and types.
    def test_round_trip(self):
        source = make_source()
        source.products["generic_code"] = ["10", "11", "100", "100", None]
        with tempfile.TemporaryDirectory() as tmp:
            counts = save_csv(source, tmp)
            self.assertEqual(counts["sales"], len(source.sales))
            loaded = load_csv(tmp, overrides_path=Path(tmp) / "none.csv", log=lambda _: None)
        for name in ("customers", "sales", "stock", "pharmacies", "orders"):
            expected = getattr(source, name).reset_index(drop=True)
            actual = getattr(loaded, name)[list(expected.columns)]
            if name == "orders":
                # The file keeps milliseconds, like the database's timestamps.
                expected = expected.assign(CreateDate=expected["CreateDate"].dt.floor("ms"))
            if name in ("sales", "stock"):
                pd.testing.assert_frame_equal(actual, expected, obj=name)
            else:
                # Text columns come back as str with NaN for missing values.
                same = lambda frame: frame.astype(object).where(frame.notna(), None)
                pd.testing.assert_frame_equal(same(actual), same(expected), obj=name)
        self.assertEqual(loaded.generic_mapping, {1: "GEN-10", 2: "GEN-11", 3: "GEN-100", 5: "GEN-100",
                                                  9: "P-9"})
        self.assertTrue(pd.isna(loaded.products.set_index("ProductMain_ID").loc[3, "price_toman"]))

    # Files in the format of the earlier exports are read as they are: a
    # headerless sales file, phone numbers keep their leading zero.
    def test_reads_earlier_export_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "SalesResult.csv").write_text(
                "1,10,5,19,2025-04-06 14:45:49.770\n1,10,6,2.5,2025-04-06 14:45:49.770\n"
                "2,10,6,1,not a date\n", encoding="utf-8")
            (root / "Customers.csv").write_text(
                "MainAccount_ID,LatitudePoint,LongitudePoint,CompanyType_ID,DepID\n10,32.3,50.8,5,8\n",
                encoding="utf-8")
            (root / "Pharmacies.csv").write_text(
                "MainAccount_ID,name,address,phone,mobile,town,province,warehouse_id,warehouse_title\n"
                "10,الف,,03812222140,09395998409,شهرکرد,,,\n", encoding="utf-8")
            loaded = load_csv(root, log=lambda _: None)
        self.assertEqual(loaded.sales["Qty"].tolist(), [19.0, 2.5, 1.0])
        self.assertEqual(loaded.sales["CreateDate"].isna().tolist(), [False, False, True])
        self.assertEqual(loaded.pharmacies.loc[0, "phone"], "03812222140")
        self.assertTrue(pd.isna(loaded.pharmacies.loc[0, "warehouse_id"]))
        self.assertIsNone(loaded.products)
        self.assertIsNone(loaded.orders)

    # Without the sales file, the message says how to write it.
    def test_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(FileNotFoundError, "--save-csv"):
                load_csv(tmp, log=lambda _: None)

    # The environment wins over .env, which wins over config.py.
    def test_data_source_setting(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / ".env"
            env.write_text("DATA_SOURCE=csv\n", encoding="utf-8")
            with mock.patch.dict(data_source.os.environ, {}, clear=True):
                self.assertEqual(data_source.data_source(env), "csv")
                self.assertEqual(data_source.data_source(Path(tmp) / "missing"), "database")
            with mock.patch.dict(data_source.os.environ, {"DATA_SOURCE": "Database"}):
                self.assertEqual(data_source.data_source(env), "database")
            with mock.patch.dict(data_source.os.environ, {"DATA_SOURCE": "excel"}):
                with self.assertRaises(ValueError):
                    data_source.data_source(env)


    # The service records where its data came from, for /rec-api/meta.
    def test_service_reports_csv_source(self):
        from service import RecommendationService

        with tempfile.TemporaryDirectory() as tmp:
            save_csv(make_source(), tmp)
            with mock.patch.dict(data_source.os.environ, {"DATA_SOURCE": "csv"}), \
                    mock.patch("csv_store.CSV_DIR", Path(tmp)):
                service = RecommendationService.build(feedback_path=Path(tmp) / "feedback.sqlite")
        self.assertEqual(service.meta()["dataSource"], "csv")
        self.assertEqual(service.meta()["pharmacyCount"], 5)


if __name__ == "__main__":
    unittest.main()
