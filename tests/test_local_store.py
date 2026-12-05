"""Check the local store: saved data reads back the same, and the saved model survives restarts."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import local_store
import service as service_module
from database import DatabaseUnavailable
from service import RecommendationService
from test_service import make_source


# Verify src/local_store.py and RecommendationService.start.
class LocalStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.paths = {"feedback_path": root / "feedback.sqlite", "model_path": root / "model.pkl",
                      "store_path": root / "local_store.sqlite", "rebuild_flag": root / ".rebuild"}
        self.reads = 0
        self.exports = 0

    def tearDown(self):
        self.tmp.cleanup()

    # Every table survives the store with its values and types.
    def test_data_round_trip(self):
        source = make_source()
        local_store.save_data(source, "database", self.paths["store_path"])
        loaded = local_store.load_data(self.paths["store_path"])
        for name in local_store.TABLES:
            expected = getattr(source, name).reset_index(drop=True)
            actual = getattr(loaded, name)[list(expected.columns)]
            same = lambda frame: frame.astype(object).where(frame.notna(), None)
            pd.testing.assert_frame_equal(same(actual), same(expected), obj=name)
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(loaded.sales["CreateDate"]))
        self.assertEqual(str(loaded.products["price_toman"].dtype), "Int64")
        self.assertEqual(loaded.generic_mapping, source.generic_mapping)
        info = local_store.store_info(self.paths["store_path"])
        self.assertEqual((info["data_origin"], info["sales_rows"]), ("database", str(len(source.sales))))
        self.assertIsNone(local_store.load_data(Path(self.tmp.name) / "absent.sqlite"))

    # A saved model is only loaded by the code that made it, and a broken file is ignored.
    def test_model_fingerprint(self):
        local_store.save_data(make_source(), "database", self.paths["store_path"])
        local_store.save_model({"model": 1}, self.paths["model_path"], self.paths["store_path"], "abc")
        load = lambda fingerprint: local_store.load_model(
            self.paths["model_path"], self.paths["store_path"], fingerprint, log=lambda _: None)
        self.assertEqual(load("abc"), {"model": 1})
        self.assertIsNone(load("other code"))
        self.paths["model_path"].write_bytes(b"not a pickle")
        self.assertIsNone(load("abc"))
        # Saving the data again keeps the record of the saved model.
        local_store.save_data(make_source(), "csv", self.paths["store_path"])
        self.assertEqual(local_store.store_info(self.paths["store_path"])["model_fingerprint"], "abc")

    # Only the code in the model changes the fingerprint.
    def test_fingerprint_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            (src / "engine.py").write_text("a = 1\n")
            (src / "db_store.py").write_text("b = 1\n")
            first = local_store.code_fingerprint(src)
            (src / "db_store.py").write_text("b = 2\n")
            self.assertEqual(local_store.code_fingerprint(src), first)
            (src / "engine.py").write_text("a = 2\n")
            self.assertNotEqual(local_store.code_fingerprint(src), first)

    # Read the data the way load_data would, counting the reads.
    def fake_read(self, _origin, log=None):
        self.reads += 1
        return make_source()

    # Start the service; writing its outputs to the database schema is faked (self.exports).
    def start(self, read=None):
        with mock.patch.object(service_module, "data_source", return_value="database"), \
                mock.patch.object(service_module, "load_data", side_effect=read or self.fake_read), \
                mock.patch.object(service_module.db_store, "export_in_background") as export:
            started = RecommendationService.start(log=lambda _: None, **self.paths)
        self.exports += export.call_count
        return started

    # The first start builds and saves; the next loads the saved model without
    # reading; a rebuild request reads and trains again.
    def test_start_saves_and_reloads(self):
        first = self.start()
        self.assertEqual((first.meta()["model"], first.meta()["dataSource"], self.reads), ("built", "database", 1))
        self.assertTrue(self.paths["model_path"].exists())

        second = self.start()
        self.assertEqual((second.meta()["model"], self.reads), ("saved", 1))
        self.assertEqual(second.meta()["pharmacyCount"], first.meta()["pharmacyCount"])
        self.assertIsNotNone(second.feedback)
        self.assertTrue(second.suggestions(10, 3)["items"])

        local_store.request_rebuild(self.paths["rebuild_flag"])
        third = self.start()
        self.assertEqual((third.meta()["model"], self.reads), ("built", 2))
        self.assertFalse(self.paths["rebuild_flag"].exists())
        # Each built model's outputs go to the database schema, a reloaded one's not again.
        self.assertEqual(self.exports, 2)

    # With the database down, a rebuild keeps the saved model and stays requested.
    def test_unreachable_database_keeps_saved_model(self):
        self.start()
        local_store.request_rebuild(self.paths["rebuild_flag"])
        down = mock.Mock(side_effect=DatabaseUnavailable("tunnel closed."))
        self.assertEqual(self.start(down).meta()["model"], "saved")
        self.assertTrue(self.paths["rebuild_flag"].exists())

    # With the database down and no saved model, the local store's data is used;
    # with neither, the error is raised (the API then retries).
    def test_unreachable_database_trains_on_local_data(self):
        down = mock.Mock(side_effect=DatabaseUnavailable("tunnel closed."))
        with self.assertRaises(DatabaseUnavailable):
            self.start(down)
        local_store.save_data(make_source(), "database", self.paths["store_path"])
        started = self.start(down)
        self.assertEqual((started.meta()["model"], started.meta()["dataSource"]), ("built", "local"))
        # A model built on the local store's data is new: its outputs are written too.
        self.assertEqual(self.exports, 1)


if __name__ == "__main__":
    unittest.main()
