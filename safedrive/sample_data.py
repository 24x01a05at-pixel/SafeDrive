"""Sample dataset generator for SafeDrive – Vehicle Trip Logger."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from .logger import AppLogger
from .storage import StorageManager

SAMPLE_STORE: dict[str, list[dict[str, Any]]] = {
    "vehicles": [
        {
            "id": "VEH-001",
            "plate_number": "TS09EF1234",
            "make": "Toyota",
            "model": "Innova Crysta",
            "vehicle_type": "SUV",
            "fuel_type": "Diesel",
            "odometer_km": 42350.0,
            "status": "Active",
        },
        {
            "id": "VEH-002",
            "plate_number": "TS07GH5678",
            "make": "Maruti Suzuki",
            "model": "Dzire",
            "vehicle_type": "Sedan",
            "fuel_type": "Petrol",
            "odometer_km": 28640.0,
            "status": "Active",
        },
        {
            "id": "VEH-003",
            "plate_number": "TS08JK9012",
            "make": "Tata",
            "model": "Ace Gold",
            "vehicle_type": "Van",
            "fuel_type": "Diesel",
            "odometer_km": 61210.0,
            "status": "Maintenance",
        },
    ],
    "drivers": [
        {
            "id": "DRV-001",
            "name": "Ravi Kumar",
            "license_number": "TS0920190011223",
            "license_type": "LMV",
            "phone": "9876543210",
            "status": "Available",
        },
        {
            "id": "DRV-002",
            "name": "Ananya Sharma",
            "license_number": "TS0720200044556",
            "license_type": "COMMERCIAL",
            "phone": "9848012345",
            "status": "On Trip",
        },
        {
            "id": "DRV-003",
            "name": "Suresh Reddy",
            "license_number": "TS0820180077889",
            "license_type": "HMV",
            "phone": "9123456780",
            "status": "Available",
        },
    ],
    "trips": [
        {
            "id": "TRP-001",
            "vehicle_id": "VEH-001",
            "driver_id": "DRV-001",
            "date": "2026-12-10",
            "origin": "Secunderabad",
            "destination": "RGIA Airport",
            "category": "Business",
            "start_odometer": 42210.0,
            "end_odometer": 42258.0,
            "distance_km": 48.0,
            "status": "Completed",
            "gps_log": {
                "start": {"lat": 17.4399, "lon": 78.4983},
                "end": {"lat": 17.2403, "lon": 78.4294},
                "waypoints": [{"lat": 17.3616, "lon": 78.4747, "label": "Charminar Bypass"}],
                "gps_distance_km": 23.85,
            },
            "notes": "Client airport pickup",
        },
        {
            "id": "TRP-002",
            "vehicle_id": "VEH-002",
            "driver_id": "DRV-003",
            "date": "2026-12-11",
            "origin": "Maisammaguda",
            "destination": "Hitech City",
            "category": "Commute",
            "start_odometer": 28605.0,
            "end_odometer": 28640.0,
            "distance_km": 35.0,
            "status": "Completed",
            "gps_log": {
                "start": {"lat": 17.5608, "lon": 78.4552},
                "end": {"lat": 17.4435, "lon": 78.3772},
                "waypoints": [],
                "gps_distance_km": 15.44,
            },
            "notes": "Campus to IT corridor shuttle",
        },
        {
            "id": "TRP-003",
            "vehicle_id": "VEH-001",
            "driver_id": "DRV-002",
            "date": "2026-12-14",
            "origin": "Hyderabad",
            "destination": "Warangal",
            "category": "Delivery",
            "start_odometer": 42258.0,
            "end_odometer": None,
            "distance_km": 0.0,
            "status": "In Progress",
            "gps_log": {
                "start": {"lat": 17.385, "lon": 78.4867},
                "end": None,
                "waypoints": [{"lat": 17.515, "lon": 78.891, "label": "Bhongir Checkpost"}],
                "gps_distance_km": 45.28,
            },
            "notes": "Equipment dispatch currently en route",
        },
    ],
    "expenses": [
        {
            "id": "EXP-001",
            "trip_id": "TRP-001",
            "category": "Fuel",
            "amount": 950.0,
            "date": "2026-12-10",
            "description": "Diesel refill near ORR",
        },
        {
            "id": "EXP-002",
            "trip_id": "TRP-001",
            "category": "Toll",
            "amount": 120.0,
            "date": "2026-12-10",
            "description": "Outer Ring Road toll",
        },
        {
            "id": "EXP-003",
            "trip_id": "TRP-002",
            "category": "Parking",
            "amount": 60.0,
            "date": "2026-12-11",
            "description": "Cyber Towers visitor parking",
        },
        {
            "id": "EXP-004",
            "trip_id": "TRP-003",
            "category": "Fuel",
            "amount": 1800.0,
            "date": "2026-12-14",
            "description": "Full tank before highway departure",
        },
    ],
}


def build_sample_store() -> dict[str, list[dict[str, Any]]]:
    """Return a deep copy of the sample store."""
    return deepcopy(SAMPLE_STORE)


def seed_sample_data(
    store: dict[str, list[dict[str, Any]]],
    storage: StorageManager,
    logger: AppLogger,
) -> dict[str, list[dict[str, Any]]]:
    """Replace the active store contents with sample data and persist to disk."""
    fresh = build_sample_store()
    store.clear()
    store.update(fresh)
    storage.save(store)
    logger.log("SampleData", "SEED", "Loaded sample vehicles, drivers, trips, and expenses")
    return store
