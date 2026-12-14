"""Vehicle Manager module for SafeDrive Core Operations."""

from __future__ import annotations

from typing import Any

from .base_manager import BaseEntityManager
from .utils import validate_non_empty, validate_number

VALID_VEHICLE_STATUSES = ("Active", "Maintenance", "Inactive")


class VehicleManager(BaseEntityManager):
    """Handles CRUD, filtering, and odometer updates for vehicles."""

    collection_key = "vehicles"
    id_prefix = "VEH"
    module_name = "VehicleManager"

    def add_vehicle(
        self,
        plate_number: str,
        make: str,
        model: str,
        vehicle_type: str = "Sedan",
        fuel_type: str = "Petrol",
        odometer_km: float = 0.0,
        status: str = "Active",
    ) -> dict[str, Any]:
        """Register a new vehicle after validating uniqueness and numeric bounds."""
        plate = validate_non_empty(plate_number, "Plate number").upper()
        if any(v["plate_number"].upper() == plate for v in self.records):
            raise ValueError(f"Vehicle with plate '{plate}' already exists.")

        clean_status = self._validate_status(status)
        odo = float(validate_number(odometer_km, "Odometer (km)", min_value=0.0))

        vehicle = {
            "id": self._next_id(),
            "plate_number": plate,
            "make": validate_non_empty(make, "Make"),
            "model": validate_non_empty(model, "Model"),
            "vehicle_type": validate_non_empty(vehicle_type, "Vehicle type"),
            "fuel_type": validate_non_empty(fuel_type, "Fuel type"),
            "odometer_km": round(odo, 2),
            "status": clean_status,
        }
        self.records.append(vehicle)
        self._save_and_log("ADD", f"{vehicle['id']} ({plate})")
        return vehicle

    def update_vehicle(self, vehicle_id: str, **updates: Any) -> dict[str, Any]:
        """Update allowed fields on an existing vehicle."""
        vehicle = self._require(vehicle_id, "Vehicle")

        if "plate_number" in updates and updates["plate_number"] is not None:
            new_plate = validate_non_empty(str(updates["plate_number"]), "Plate number").upper()
            conflict = any(
                v["plate_number"].upper() == new_plate and v["id"] != vehicle["id"]
                for v in self.records
            )
            if conflict:
                raise ValueError(f"Plate '{new_plate}' is already assigned to another vehicle.")
            vehicle["plate_number"] = new_plate

        for field, label in (
            ("make", "Make"),
            ("model", "Model"),
            ("vehicle_type", "Vehicle type"),
            ("fuel_type", "Fuel type"),
        ):
            if field in updates and updates[field] is not None:
                vehicle[field] = validate_non_empty(str(updates[field]), label)

        if "odometer_km" in updates and updates["odometer_km"] is not None:
            vehicle["odometer_km"] = round(
                float(validate_number(updates["odometer_km"], "Odometer (km)", min_value=0.0)),
                2,
            )

        if "status" in updates and updates["status"] is not None:
            vehicle["status"] = self._validate_status(str(updates["status"]))

        self._save_and_log("UPDATE", f"{vehicle['id']} ({vehicle['plate_number']})")
        return vehicle

    def delete_vehicle(self, vehicle_id: str, force: bool = False) -> dict[str, Any]:
        """Delete a vehicle unless referenced by trips (unless `force=True`)."""
        vehicle = self._require(vehicle_id, "Vehicle")
        if not force:
            linked_trips = [
                t["id"]
                for t in self.store.get("trips", [])
                if t.get("vehicle_id", "").upper() == vehicle["id"].upper()
            ]
            if linked_trips:
                raise ValueError(
                    f"Cannot delete {vehicle['id']}: referenced by trip(s) {', '.join(linked_trips)}."
                )
        return self._delete_record(vehicle["id"], "Vehicle")

    def search(self, query: str) -> list[dict[str, Any]]:
        """Search vehicles by ID, plate number, make, model, or type."""
        needle = query.strip().lower()
        if not needle:
            return list(self.records)
        fields = ("id", "plate_number", "make", "model", "vehicle_type", "fuel_type", "status")
        return [
            v for v in self.records if any(needle in str(v.get(f, "")).lower() for f in fields)
        ]

    @staticmethod
    def _validate_status(status: str) -> str:
        cleaned = validate_non_empty(status, "Status").title()
        if cleaned not in VALID_VEHICLE_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(VALID_VEHICLE_STATUSES)}.")
        return cleaned
