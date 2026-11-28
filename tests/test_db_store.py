"""Check the copy in the database schema without a database: settings, column types and JSON rows."""

import gzip
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import db_store
from test_service import make_source


# Verify src/db_store.py.
class DbStoreTests(unittest.TestCase):
    # The environment wins over .env; empty or missing turns the copy off; only plain names pass.
    def test_store_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / ".env"
            env.write_text("DB_STORE_SCHEMA=rec\n", encoding="utf-8")
            with mock.patch.dict(db_store.os.environ, {}, clear=True):
                self.assertEqual(db_store.store_schema(env), "rec")
                self.assertIsNone(db_store.store_schema(Path(tmp) / "absent.env"))
            with mock.patch.dict(db_store.os.environ, {"DB_STORE_SCHEMA": ""}):
                self.assertIsNone(db_store.store_schema(env))
            with mock.patch.dict(db_store.os.environ, {"DB_STORE_SCHEMA": "rec]; DROP TABLE x;--"}):
                with self.assertRaises(ValueError):
                    db_store.store_schema(env)

    # Every table of the local store gets a SQL Server type per column.
    def test_column_types(self):
        frames = db_store._frames(make_source())
        self.assertEqual(set(frames), set(db_store.TABLES))
        types = {name: dict(db_store._columns(frame)) for name, frame in frames.items()}
        self.assertEqual(types["sales"]["MainAccount_ID"], "BIGINT")
        self.assertEqual(types["sales"]["Qty"], "FLOAT")
        self.assertEqual(types["sales"]["CreateDate"], "DATETIME2(3)")
        self.assertEqual(types["orders"]["net_amount_toman"], "BIGINT")
        self.assertTrue(types["products"]["name"].startswith("NVARCHAR("))
        self.assertEqual(db_store._sql_type(pd.Series([True, False])), "BIT")
        self.assertEqual(db_store._sql_type(pd.Series(["x" * 5000])), "NVARCHAR(MAX)")
        self.assertEqual(db_store._sql_type(pd.Series([None, None], dtype=object)), "NVARCHAR(1)")

    # Rows go out as ASCII JSON arrays: dates with milliseconds, Persian text escaped, NA as null.
    def test_json_rows(self):
        frame = pd.DataFrame({"id": [1, 2], "name": ["داروخانه", None],
                              "when": pd.to_datetime(["2026-11-01 10:00:00.123456", None]),
                              "amount": pd.array([5, None], dtype="Int64")})
        text = db_store._json_rows(frame)
        text.encode("ascii")
        self.assertEqual(json.loads(text), [[1, "داروخانه", "2026-11-01T10:00:00.123", 5],
                                            [2, None, None, None]])
        gzip.compress(text.encode("ascii"))

    # Without a schema nothing is written; a failed copy is logged, never raised.
    def test_save_configured(self):
        messages = []
        with mock.patch.object(db_store, "store_schema", return_value=None), \
                mock.patch.object(db_store, "save_data") as save:
            self.assertIsNone(db_store.save_configured(make_source(), "database", log=messages.append))
            save.assert_not_called()
        with mock.patch.object(db_store, "store_schema", return_value="rec"), \
                mock.patch.object(db_store, "save_data", side_effect=RuntimeError("no access")):
            self.assertIsNone(db_store.save_configured(make_source(), "database", log=messages.append))
        self.assertIn("WARNING", messages[-1])
        self.assertIn("no access", messages[-1])


if __name__ == "__main__":
    unittest.main()
