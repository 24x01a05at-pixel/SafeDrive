"""Unit tests for VehicleManager, DriverManager, and TripManager."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from safedrive.driver_manager import DriverManager
from safedrive.logger import AppLogger
from safedrive.storage import StorageManager, empty_store
from safedrive.trip_manager import TripManager
from safedrive.vehicle_manager import VehicleManager


class ManagersTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.storage = StorageManager(root / "data.json", root / "exports")
        self.logger = AppLogger(root / "app.log")
        self.store = empty_store()
        self.vehicles = VehicleManager(self.store, self.storage, self.logger)
        self.drivers = DriverManager(self.store, self.storage, self.logger)
        self.trips = TripManager(self.store, self.storage, self.logger)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_vehicle_crud_and_uniqueness(self) -> None:
        v1 = self.vehicles.add_vehicle("ts09ab1111", "Toyota", "Etios", odometer_km=1000.0)
        self.assertEqual(v1["id"], "VEH-001")
        self.assertEqual(v1["plate_number"], "TS09AB1111")

        with self.assertRaises(ValueError):
            self.vehicles.add_vehicle("TS09AB1111", "Honda", "City")

        self.vehicles.update_vehicle("VEH-001", status="Maintenance", odometer_km=1250.0)
        self.assertEqual(self.vehicles.get("VEH-001")["status"], "Maintenance")
        self.assertEqual(len(self.vehicles.search("Etios")), 1)

        removed = self.vehicles.delete_vehicle("VEH-001")
        self.assertEqual(removed["id"], "VEH-001")
        self.assertEqual(self.vehicles.list_all(), [])

    def test_driver_crud_and_uniqueness(self) -> None:
        d1 = self.drivers.add_driver("Ravi", "LIC-100", "LMV", "9999999999")
        self.assertEqual(d1["id"], "DRV-001")

        with self.assertRaises(ValueError):
            self.drivers.add_driver("Duplicate", "lic-100")

        self.drivers.update_driver("DRV-001", name="Ravi Kumar", status="Inactive")
        self.assertEqual(self.drivers.get("DRV-001")["name"], "Ravi Kumar")
        self.assertEqual(len(self.drivers.search("Kumar")), 1)

        self.drivers.delete_driver("DRV-001")
        self.assertEqual(self.drivers.list_all(), [])

    def test_trip_lifecycle_filters_and_referential_checks(self) -> None:
        v1 = self.vehicles.add_vehicle("TS09XY2222", "Maruti", "Swift", odometer_km=5000.0)
        d1 = self.drivers.add_driver("Ananya", "LIC-200", "LMV")

        # Start an in-progress trip
        t1 = self.trips.add_trip(
            vehicle_id=v1["id"],
            driver_id=d1["id"],
            origin="Hyderabad",
            destination="Nalgonda",
            category="Business",
            trip_date="2026-12-10",
        )
        self.assertEqual(t1["status"], "In Progress")
        self.assertEqual(self.drivers.get(d1["id"])["status"], "On Trip")

        # Cannot delete referenced vehicle or driver while trip exists
        with self.assertRaises(ValueError):
            self.vehicles.delete_vehicle(v1["id"])
        with self.assertRaises(ValueError):
            self.drivers.delete_driver(d1["id"])

        # Complete trip -> distance computed, vehicle odometer & driver status updated
        self.trips.complete_trip(t1["id"], end_odometer=5120.0, notes="Reached safely")
        self.assertEqual(t1["distance_km"], 120.0)
        self.assertEqual(t1["status"], "Completed")
        self.assertEqual(self.vehicles.get(v1["id"])["odometer_km"], 5120.0)
        self.assertEqual(self.drivers.get(d1["id"])["status"], "Available")

        # Second trip directly completed
        t2 = self.trips.add_trip(
            vehicle_id=v1["id"],
            driver_id=d1["id"],
            origin="Nalgonda",
            destination="Suryapet",
            category="Delivery",
            trip_date="2026-12-12",
            end_odometer=5175.0,
        )
        self.assertEqual(t2["distance_km"], 55.0)

        # Filtering by category, date range, and keyword
        self.assertEqual(len(self.trips.filter_trips(category="Delivery")), 1)
        self.assertEqual(
            len(self.trips.filter_trips(start_date="2026-12-11", end_date="2026-12-13")), 1
        )
        self.assertEqual(len(self.trips.filter_trips(query="Nalgonda")), 2)

        self.trips.delete_trip(t1["id"])
        self.assertEqual(len(self.trips.list_all()), 1)


if __name__ == "__main__":
    unittest.main()
