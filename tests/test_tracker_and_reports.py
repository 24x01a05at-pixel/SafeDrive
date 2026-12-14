"""Unit tests for GPSExpenseTracker, ReportGenerator, and sample data."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from safedrive.logger import AppLogger
from safedrive.reports import ReportGenerator
from safedrive.sample_data import seed_sample_data
from safedrive.storage import StorageManager, empty_store
from safedrive.tracker import GPSExpenseTracker


class TrackerAndReportsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.storage = StorageManager(root / "data.json", root / "exports")
        self.logger = AppLogger(root / "app.log")
        self.store = empty_store()
        seed_sample_data(self.store, self.storage, self.logger)
        self.tracker = GPSExpenseTracker(self.store, self.storage, self.logger)
        self.reports = ReportGenerator(self.store, self.storage, self.logger)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_gps_coordinates_waypoints_and_expenses(self) -> None:
        gps = self.tracker.log_gps_coordinates("TRP-002", 17.56, 78.45, 17.44, 78.37)
        self.assertGreater(gps["gps_distance_km"], 10.0)

        updated = self.tracker.add_waypoint("TRP-002", 17.50, 78.40, "Midpoint")
        self.assertEqual(len(updated["waypoints"]), 1)

        exp = self.tracker.add_expense("TRP-002", "Toll", 85.5, "2026-12-11", "ORR Toll")
        self.assertEqual(exp["id"], "EXP-005")
        self.assertEqual(self.tracker.total_expenses("TRP-002"), 145.5)

        self.tracker.update_expense("EXP-005", amount=90.0)
        self.assertEqual(self.tracker.total_expenses("TRP-002"), 150.0)

        self.tracker.delete_expense("EXP-005")
        self.assertEqual(self.tracker.total_expenses("TRP-002"), 60.0)

    def test_reports_and_exports(self) -> None:
        kpi = self.reports.fleet_summary_data()
        self.assertEqual(kpi["total_vehicles"], 3)
        self.assertEqual(kpi["total_drivers"], 3)
        self.assertEqual(kpi["total_trips"], 3)
        self.assertEqual(kpi["total_distance_km"], 83.0)
        self.assertEqual(kpi["total_expenses"], 2930.0)

        self.assertIn("TS09EF1234", self.reports.format_vehicle_report())
        self.assertIn("Ravi Kumar", self.reports.format_driver_report())
        self.assertIn("Fuel", self.reports.format_expense_report())

        txt_path = self.reports.export_summary_txt()
        trips_csv = self.reports.export_trips_csv()
        exp_csv = self.reports.export_expenses_csv()
        self.assertTrue(txt_path.exists())
        self.assertTrue(trips_csv.exists())
        self.assertTrue(exp_csv.exists())


if __name__ == "__main__":
    unittest.main()
