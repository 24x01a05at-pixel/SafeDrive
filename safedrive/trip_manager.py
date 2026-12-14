"""Trip Manager module for SafeDrive Core Operations."""

from __future__ import annotations

from datetime import date
from typing import Any

from .base_manager import BaseEntityManager
from .utils import find_by_id, validate_date, validate_non_empty, validate_number

TRIP_CATEGORIES = ("Business", "Personal", "Delivery", "Commute", "Maintenance", "Emergency")
TRIP_STATUSES = ("In Progress", "Completed", "Cancelled")


class TripManager(BaseEntityManager):
    """Manages trip logging, updates, completion, deletion, and multi-criteria filtering."""

    collection_key = "trips"
    id_prefix = "TRP"
    module_name = "TripManager"

    def add_trip(
        self,
        vehicle_id: str,
        driver_id: str,
        origin: str,
        destination: str,
        category: str = "Business",
        trip_date: str | None = None,
        start_odometer: float | None = None,
        end_odometer: float | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        """Log a new trip; marks it Completed if `end_odometer` is supplied."""
        vehicle = self._require_vehicle(vehicle_id)
        driver = self._require_driver(driver_id)

        clean_cat = self._validate_category(category)
        clean_date = validate_date(trip_date or date.today().isoformat(), "Trip date")
        start_odo = (
            float(vehicle["odometer_km"])
            if start_odometer is None
            else float(validate_number(start_odometer, "Start odometer", min_value=0.0))
        )

        status = "In Progress"
        distance_km = 0.0
        clean_end: float | None = None
        if end_odometer is not None:
            clean_end = round(
                float(validate_number(end_odometer, "End odometer", min_value=start_odo)), 2
            )
            distance_km = round(clean_end - start_odo, 2)
            status = "Completed"
            if clean_end > float(vehicle["odometer_km"]):
                vehicle["odometer_km"] = clean_end
        else:
            driver["status"] = "On Trip"

        trip = {
            "id": self._next_id(),
            "vehicle_id": vehicle["id"],
            "driver_id": driver["id"],
            "date": clean_date,
            "origin": validate_non_empty(origin, "Origin"),
            "destination": validate_non_empty(destination, "Destination"),
            "category": clean_cat,
            "start_odometer": round(start_odo, 2),
            "end_odometer": clean_end,
            "distance_km": distance_km,
            "status": status,
            "gps_log": None,
            "notes": notes.strip(),
        }
        self.records.append(trip)
        self._save_and_log("ADD", f"{trip['id']} ({trip['origin']} -> {trip['destination']})")
        return trip

    def complete_trip(self, trip_id: str, end_odometer: float, notes: str | None = None) -> dict[str, Any]:
        """Complete an in-progress trip and update the vehicle odometer and driver status."""
        trip = self._require(trip_id, "Trip")
        if trip["status"] == "Cancelled":
            raise ValueError(f"Trip '{trip['id']}' is cancelled and cannot be completed.")

        start_odo = float(trip["start_odometer"])
        end_odo = round(float(validate_number(end_odometer, "End odometer", min_value=start_odo)), 2)

        trip["end_odometer"] = end_odo
        trip["distance_km"] = round(end_odo - start_odo, 2)
        trip["status"] = "Completed"
        if notes is not None:
            trip["notes"] = notes.strip()

        vehicle = find_by_id(self.store.get("vehicles", []), trip["vehicle_id"])
        if vehicle and end_odo > float(vehicle["odometer_km"]):
            vehicle["odometer_km"] = end_odo

        driver = find_by_id(self.store.get("drivers", []), trip["driver_id"])
        if driver and driver.get("status") == "On Trip":
            driver["status"] = "Available"

        self._save_and_log("COMPLETE", f"{trip['id']} ({trip['distance_km']} km)")
        return trip

    def update_trip(self, trip_id: str, **updates: Any) -> dict[str, Any]:
        """Update editable trip fields while preserving odometer/distance consistency."""
        trip = self._require(trip_id, "Trip")

        if "vehicle_id" in updates and updates["vehicle_id"] is not None:
            trip["vehicle_id"] = self._require_vehicle(str(updates["vehicle_id"]))["id"]
        if "driver_id" in updates and updates["driver_id"] is not None:
            trip["driver_id"] = self._require_driver(str(updates["driver_id"]))["id"]
        if "date" in updates and updates["date"] is not None:
            trip["date"] = validate_date(str(updates["date"]), "Trip date")
        if "origin" in updates and updates["origin"] is not None:
            trip["origin"] = validate_non_empty(str(updates["origin"]), "Origin")
        if "destination" in updates and updates["destination"] is not None:
            trip["destination"] = validate_non_empty(str(updates["destination"]), "Destination")
        if "category" in updates and updates["category"] is not None:
            trip["category"] = self._validate_category(str(updates["category"]))
        if "notes" in updates and updates["notes"] is not None:
            trip["notes"] = str(updates["notes"]).strip()

        start_odo = float(trip["start_odometer"])
        if "start_odometer" in updates and updates["start_odometer"] is not None:
            start_odo = round(
                float(validate_number(updates["start_odometer"], "Start odometer", min_value=0.0)), 2
            )
            trip["start_odometer"] = start_odo

        if "end_odometer" in updates and updates["end_odometer"] is not None:
            end_odo = round(
                float(validate_number(updates["end_odometer"], "End odometer", min_value=start_odo)), 2
            )
            trip["end_odometer"] = end_odo
            trip["distance_km"] = round(end_odo - start_odo, 2)
        elif trip["end_odometer"] is not None:
            if float(trip["end_odometer"]) < start_odo:
                raise ValueError("Start odometer cannot exceed existing end odometer.")
            trip["distance_km"] = round(float(trip["end_odometer"]) - start_odo, 2)

        if "status" in updates and updates["status"] is not None:
            clean_status = validate_non_empty(str(updates["status"]), "Status").title()
            if clean_status not in TRIP_STATUSES:
                raise ValueError(f"Status must be one of: {', '.join(TRIP_STATUSES)}.")
            trip["status"] = clean_status
            if clean_status == "Cancelled":
                driver = find_by_id(self.store.get("drivers", []), trip["driver_id"])
                if driver and driver.get("status") == "On Trip":
                    driver["status"] = "Available"

        self._save_and_log("UPDATE", trip["id"])
        return trip

    def delete_trip(self, trip_id: str, cascade_expenses: bool = True) -> dict[str, Any]:
        """Delete a trip and optionally remove its linked expenses."""
        removed = self._delete_record(trip_id, "Trip")
        if cascade_expenses:
            expenses = self.store.get("expenses", [])
            self.store["expenses"] = [
                e for e in expenses if e.get("trip_id", "").upper() != removed["id"].upper()
            ]
            self.storage.save(self.store)
        return removed

    def filter_trips(
        self,
        category: str | None = None,
        status: str | None = None,
        vehicle_id: str | None = None,
        driver_id: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        """Filter trips by category, status, vehicle, driver, date range, or keyword."""
        if start_date:
            validate_date(start_date, "Start date")
        if end_date:
            validate_date(end_date, "End date")

        results = self.list_all(
            {
                "category": category,
                "status": status,
                "vehicle_id": vehicle_id,
                "driver_id": driver_id,
            }
        )
        if start_date:
            results = [t for t in results if t.get("date", "") >= start_date]
        if end_date:
            results = [t for t in results if t.get("date", "") <= end_date]
        if query and query.strip():
            needle = query.strip().lower()
            results = [
                t
                for t in results
                if any(
                    needle in str(t.get(f, "")).lower()
                    for f in ("id", "origin", "destination", "category", "notes")
                )
            ]
        return results

    def _require_vehicle(self, vehicle_id: str) -> dict[str, Any]:
        vehicle = find_by_id(self.store.get("vehicles", []), vehicle_id)
        if vehicle is None:
            raise ValueError(f"Vehicle '{vehicle_id}' not found.")
        return vehicle

    def _require_driver(self, driver_id: str) -> dict[str, Any]:
        driver = find_by_id(self.store.get("drivers", []), driver_id)
        if driver is None:
            raise ValueError(f"Driver '{driver_id}' not found.")
        return driver

    @staticmethod
    def _validate_category(category: str) -> str:
        cleaned = validate_non_empty(category, "Trip category").title()
        if cleaned not in TRIP_CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(TRIP_CATEGORIES)}.")
        return cleaned
