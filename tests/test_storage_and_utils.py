"""Unit tests for StorageManager, AppLogger, and shared utilities."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from safedrive.logger import AppLogger
from safedrive.storage import StorageManager, empty_store
from safedrive.utils import (
    format_table,
    generate_next_id,
    haversine_km,
    validate_coordinates,
    validate_date,
    validate_number,
)


class StorageAndUtilsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_storage_load_save_and_exports(self) -> None:
        storage = StorageManager(
            data_file=self.root / "data" / "store.json",
            export_dir=self.root / "exports",
        )
        self.assertEqual(storage.load(), empty_store())

        store = empty_store()
        store["vehicles"].append({"id": "VEH-001", "plate_number": "TS09AB1234"})
        storage.save(store)

        reloaded = storage.load()
        self.assertEqual(len(reloaded["vehicles"]), 1)
        self.assertEqual(reloaded["vehicles"][0]["plate_number"], "TS09AB1234")

        csv_path = storage.export_csv("vehicles.csv", store["vehicles"], ["id", "plate_number"])
        with csv_path.open("r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(rows, [{"id": "VEH-001", "plate_number": "TS09AB1234"}])

        txt_path = storage.export_txt("summary.txt", "SafeDrive Summary")
        self.assertEqual(txt_path.read_text(encoding="utf-8"), "SafeDrive Summary")

    def test_storage_rejects_corrupted_json(self) -> None:
        bad_file = self.root / "bad.json"
        bad_file.write_text("{not valid json", encoding="utf-8")
        storage = StorageManager(data_file=bad_file, export_dir=self.root)
        with self.assertRaises(ValueError):
            storage.load()

    def test_logger_append_read_and_clear(self) -> None:
        logger = AppLogger(self.root / "logs" / "app.log")
        logger.log("TestMod", "ADD", "item 1")
        logger.log("TestMod", "UPDATE", "item 2")
        recent = logger.read_recent(1)
        self.assertEqual(len(recent), 1)
        self.assertIn("[TestMod] UPDATE | item 2", recent[0])
        logger.clear()
        self.assertEqual(logger.read_recent(), [])

    def test_utils_validation_and_haversine(self) -> None:
        self.assertEqual(generate_next_id([{"id": "TRP-001"}, {"id": "TRP-004"}], "TRP"), "TRP-005")
        self.assertEqual(validate_date("2026-12-14"), "2026-12-14")
        with self.assertRaises(ValueError):
            validate_date("14-12-2026")

        self.assertEqual(validate_number("12.5", "Dist", min_value=0.0), 12.5)
        with self.assertRaises(ValueError):
            validate_number("-5", "Dist", min_value=0.0)

        self.assertEqual(validate_coordinates(17.385, 78.4867), (17.385, 78.4867))
        with self.assertRaises(ValueError):
            validate_coordinates(95.0, 78.0)

        dist = haversine_km(17.385, 78.4867, 17.2403, 78.4294)
        self.assertGreater(dist, 15.0)
        self.assertLess(dist, 20.0)

        table = format_table([{"id": "1", "name": "Alpha"}], [("id", "ID"), ("name", "Name")])
        self.assertIn("Alpha", table)
        self.assertEqual(format_table([], [("id", "ID")], "Empty!"), "Empty!")


if __name__ == "__main__":
    unittest.main()
