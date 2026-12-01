"""Check what src/db_store.py writes, with a stand-in connection instead of a database."""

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
from feedback import FeedbackStore
from service import RecommendationService
from test_service import make_source


# A stand-in connection: records every statement and decodes the rows sent.
class FakeConnection:
    def __init__(self):
        self.statements, self.rows, self.commits, self.rollbacks = [], {}, 0, 0

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        pass


class FakeCursor:
    def __init__(self, conn):
        self.conn, self.result = conn, []

    def execute(self, sql, params=None):
        self.conn.statements.append((sql, params))
        self.result = []
        if "OUTPUT INSERTED.RunID" in sql:
            self.result = [(7,)]
        elif "OPENJSON" in sql:
            table = sql.split("INSERT INTO ")[1].split(" ")[0].split(".")[1].strip("[]")
            self.conn.rows.setdefault(table, []).extend(json.loads(gzip.decompress(params[0])))

    def fetchone(self):
        return self.result[0] if self.result else None

    def fetchall(self):
        return self.result


# Verify src/db_store.py.
class DbStoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.service = RecommendationService.build(make_source(), feedback_path=Path(cls.tmp.name) / "f.sqlite")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # The environment wins over .env; empty or missing turns it off; only plain names pass.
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

    # Every table is created only when missing, with its primary key.
    def test_ensure_tables(self):
        conn = FakeConnection()
        db_store.ensure_tables(conn.cursor(), "rec")
        sql = "\n".join(statement for statement, _ in conn.statements)
        for table in ("ModelRuns", *db_store.COLUMNS):
            self.assertIn(f"IF OBJECT_ID('[rec].[{table}]', 'U') IS NULL", sql)
        self.assertIn("CONSTRAINT [PK_UserFeedback] PRIMARY KEY ([SourceID], [LocalEventID])", sql)

    # Rows go out as ASCII JSON arrays: dates with milliseconds, Persian text escaped, NA as null.
    def test_json_rows(self):
        frame = pd.DataFrame({"id": [1, 2], "name": ["داروخانه", None],
                              "when": pd.to_datetime(["2026-11-01 10:00:00.123456", None]),
                              "amount": pd.array([5, None], dtype="Int64")})
        text = db_store._json_rows(frame)
        text.encode("ascii")
        self.assertEqual(json.loads(text), [[1, "داروخانه", "2026-11-01T10:00:00.123", 5],
                                            [2, None, None, None]])

    # A run writes the lists of every pharmacy as the website shows them, then completes.
    def test_export_outputs(self):
        conn = FakeConnection()
        counts = db_store.export_outputs(self.service, "rec", conn=conn, log=lambda _: None)
        self.assertEqual(counts["run_id"], 7)
        columns = {table: [name for name, _ in cols] for table, cols in db_store.COLUMNS.items()}

        suggestions = pd.DataFrame(conn.rows["PharmacySuggestions"], columns=columns["PharmacySuggestions"])
        shown = self.service.suggestions(10, 12)["items"]
        mine = suggestions[suggestions["MainAccount_ID"] == 10].sort_values("Position")
        self.assertEqual(mine["ProductMain_ID"].tolist(), [item["productId"] for item in shown])
        self.assertTrue((suggestions["RunID"] == 7).all())
        self.assertEqual(len(suggestions), counts["suggestions"])

        reminders = pd.DataFrame(conn.rows["ReorderReminders"], columns=columns["ReorderReminders"])
        due = self.service.reorders(10)["items"]
        self.assertEqual(reminders[reminders["MainAccount_ID"] == 10]["ProductMain_ID"].tolist(),
                         [item["productId"] for item in due])
        self.assertTrue(due, "pharmacy 10 buys on a five-day cycle")
        self.assertIsNotNone(reminders.iloc[0]["IntervalDays"])

        rules = pd.DataFrame(conn.rows["BasketRules"], columns=columns["BasketRules"])
        self.assertEqual(len(rules), len(self.service.site.rules_list))
        items = pd.DataFrame(conn.rows.get("BasketRuleItems", []), columns=columns["BasketRuleItems"])
        self.assertTrue(set(items["RuleID"]) <= set(rules["RuleID"]))

        similar = pd.DataFrame(conn.rows["SimilarPharmacies"], columns=columns["SimilarPharmacies"])
        self.assertFalse((similar["MainAccount_ID"] == similar["SimilarMainAccount_ID"]).any())
        self.assertTrue(similar.groupby("MainAccount_ID")["Rank"].apply(
            lambda r: list(r) == list(range(1, len(r) + 1))).all())

        # Integer columns go out as whole numbers or null, never 1.0 (SQL Server refuses that).
        for table, rows in conn.rows.items():
            for i, (name, kind) in enumerate(db_store.COLUMNS[table]):
                if kind in ("INT", "BIGINT"):
                    self.assertTrue(all(row[i] is None or isinstance(row[i], int) for row in rows),
                                    f"{table}.{name}")
        self.assertTrue(suggestions["Rank"].isna().any() or (suggestions["RecommendationType"] == "regular").all())

        sql = [statement for statement, _ in conn.statements]
        self.assertTrue(any("SET Status = 'complete'" in s for s in sql))
        self.assertTrue(any("DELETE FROM [rec].[PharmacySuggestions]" in s for s in sql))

    # A failure marks the run failed and removes its rows.
    def test_export_failure(self):
        conn = FakeConnection()
        with mock.patch.object(db_store, "similar_frame", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                db_store.export_outputs(self.service, "rec", conn=conn, log=lambda _: None)
        sql = [statement for statement, _ in conn.statements]
        self.assertTrue(any("SET Status = 'failed'" in s for s in sql))
        self.assertTrue(any("WHERE RunID = 7" in s for s in sql))

    # Without a schema nothing starts; a failed export is logged, never raised.
    def test_background_export(self):
        with mock.patch.object(db_store, "store_schema", return_value=None):
            self.assertIsNone(db_store.export_in_background(self.service))
        messages = []
        with mock.patch.object(db_store, "store_schema", return_value="rec"), \
                mock.patch.object(db_store, "export_outputs", side_effect=RuntimeError("no access")):
            db_store.export_in_background(self.service, log=messages.append).join(10)
        self.assertIn("WARNING", messages[-1])

    # Each event is sent once; the next call sends only newer ones.
    def test_feedback_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "feedback.sqlite"
            store = FeedbackStore(path)
            store.record(10, [{"event": "impression", "product_id": 1, "reasons": ["cycle"]},
                              {"event": "dislike", "product_id": 2}])
            sync = db_store.FeedbackSync("rec", path)
            conn = FakeConnection()
            self.assertEqual(sync.sync_once(conn), 2)
            self.assertEqual(sync.sync_once(conn), 0)
            store.record(10, [{"event": "click", "product_id": 1}])
            self.assertEqual(sync.sync_once(conn), 1)
            store.close()
        sent = pd.DataFrame(conn.rows["UserFeedback"], columns=[n for n, _ in db_store.COLUMNS["UserFeedback"]])
        self.assertEqual(sent["EventType"].tolist(), ["impression", "dislike", "click"])
        self.assertEqual(sent["LocalEventID"].tolist(), [1, 2, 3])
        self.assertEqual(sent["SourceID"].nunique(), 1)
        self.assertEqual(sent["ReasonCodes"].iloc[0], "cycle")
        self.assertTrue(sent["ReasonCodes"].iloc[1:].isna().all())
        # Sending again never doubles a row: the insert skips existing keys.
        self.assertTrue(all("WHERE NOT EXISTS" in s for s, _ in conn.statements if "UserFeedback" in s))


if __name__ == "__main__":
    unittest.main()
