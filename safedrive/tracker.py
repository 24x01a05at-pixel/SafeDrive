"""GPS & Expense Tracker module for SafeDrive Core Operations."""

from __future__ import annotations

from datetime import date
from typing import Any

from .base_manager import BaseEntityManager
from .utils import (
    find_by_id,
    haversine_km,
    validate_coordinates,
    validate_date,
    validate_non_empty,
    validate_number,
)

EXPENSE_CATEGORIES = ("Fuel", "Toll", "Parking", "Maintenance", "Food", "Other")


class GPSExpenseTracker(BaseEntityManager):
    """Tracks trip GPS coordinates/waypoints and trip-related expenses."""

    collection_key = "expenses"
    id_prefix = "EXP"
    module_name = "GPSExpenseTracker"

    def log_gps_coordinates(
        self,
        trip_id: str,
        start_lat: float,
        start_lon: float,
        end_lat: float | None = None,
        end_lon: float | None = None,
        waypoints: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Attach or update GPS coordinates and route distance for a trip."""
        trip = self._require_trip(trip_id)
        s_lat, s_lon = validate_coordinates(start_lat, start_lon)

        end_point: dict[str, float] | None = None
        if end_lat is not None and end_lon is not None:
            e_lat, e_lon = validate_coordinates(end_lat, end_lon)
            end_point = {"lat": e_lat, "lon": e_lon}

        clean_waypoints: list[dict[str, Any]] = []
        for wp in waypoints or []:
            w_lat, w_lon = validate_coordinates(wp["lat"], wp["lon"])
            clean_waypoints.append(
                {
                    "lat": w_lat,
                    "lon": w_lon,
                    "label": str(wp.get("label", "")).strip(),
                }
            )

        gps_distance = self._compute_route_distance(
            {"lat": s_lat, "lon": s_lon}, clean_waypoints, end_point
        )
        gps_log = {
            "start": {"lat": s_lat, "lon": s_lon},
            "end": end_point,
            "waypoints": clean_waypoints,
            "gps_distance_km": gps_distance,
        }
        trip["gps_log"] = gps_log
        if trip.get("distance_km", 0.0) == 0.0 and gps_distance > 0.0:
            trip["distance_km"] = gps_distance

        self._save_and_log("GPS_LOG", f"{trip['id']} ({gps_distance} km)")
        return gps_log

    def add_waypoint(
        self, trip_id: str, lat: float, lon: float, label: str = ""
    ) -> dict[str, Any]:
        """Append a GPS waypoint to an existing trip's GPS log."""
        trip = self._require_trip(trip_id)
        w_lat, w_lon = validate_coordinates(lat, lon)
        gps_log = trip.get("gps_log")
        if not gps_log or not gps_log.get("start"):
            return self.log_gps_coordinates(trip_id, w_lat, w_lon)

        gps_log.setdefault("waypoints", []).append(
            {"lat": w_lat, "lon": w_lon, "label": label.strip()}
        )
        gps_log["gps_distance_km"] = self._compute_route_distance(
            gps_log["start"], gps_log["waypoints"], gps_log.get("end")
        )
        self._save_and_log("GPS_WAYPOINT", f"{trip['id']} (+1 waypoint)")
        return gps_log

    def add_expense(
        self,
        trip_id: str,
        category: str,
        amount: float,
        expense_date: str | None = None,
        description: str = "",
    ) -> dict[str, Any]:
        """Record a categorized expense linked to a trip."""
        trip = self._require_trip(trip_id)
        clean_cat = self._validate_category(category)
        amt = round(float(validate_number(amount, "Amount", min_value=0.01)), 2)
        clean_date = validate_date(expense_date or date.today().isoformat(), "Expense date")

        expense = {
            "id": self._next_id(),
            "trip_id": trip["id"],
            "category": clean_cat,
            "amount": amt,
            "date": clean_date,
            "description": description.strip(),
        }
        self.records.append(expense)
        self._save_and_log("ADD_EXPENSE", f"{expense['id']} {clean_cat} {amt:.2f} -> {trip['id']}")
        return expense

    def update_expense(self, expense_id: str, **updates: Any) -> dict[str, Any]:
        """Update fields of an existing expense."""
        expense = self._require(expense_id, "Expense")

        if "category" in updates and updates["category"] is not None:
            expense["category"] = self._validate_category(str(updates["category"]))
        if "amount" in updates and updates["amount"] is not None:
            expense["amount"] = round(
                float(validate_number(updates["amount"], "Amount", min_value=0.01)), 2
            )
        if "date" in updates and updates["date"] is not None:
            expense["date"] = validate_date(str(updates["date"]), "Expense date")
        if "description" in updates and updates["description"] is not None:
            expense["description"] = str(updates["description"]).strip()

        self._save_and_log("UPDATE_EXPENSE", expense["id"])
        return expense

    def delete_expense(self, expense_id: str) -> dict[str, Any]:
        """Delete an expense record."""
        return self._delete_record(expense_id, "Expense")

    def get_trip_expenses(self, trip_id: str) -> list[dict[str, Any]]:
        """Return all expenses linked to a specific trip."""
        needle = trip_id.strip().upper()
        return [e for e in self.records if e.get("trip_id", "").upper() == needle]

    def total_expenses(self, trip_id: str | None = None) -> float:
        """Sum expenses across all trips or a single trip."""
        items = self.get_trip_expenses(trip_id) if trip_id else self.records
        return round(sum(float(e.get("amount", 0.0)) for e in items), 2)

    def _require_trip(self, trip_id: str) -> dict[str, Any]:
        trip = find_by_id(self.store.get("trips", []), trip_id)
        if trip is None:
            raise ValueError(f"Trip '{trip_id}' not found.")
        return trip

    @staticmethod
    def _validate_category(category: str) -> str:
        cleaned = validate_non_empty(category, "Expense category").title()
        if cleaned not in EXPENSE_CATEGORIES:
            raise ValueError(
                f"Expense category must be one of: {', '.join(EXPENSE_CATEGORIES)}."
            )
        return cleaned

    @staticmethod
    def _compute_route_distance(
        start: dict[str, float],
        waypoints: list[dict[str, Any]],
        end: dict[str, float] | None,
    ) -> float:
        points = [start] + waypoints + ([end] if end else [])
        if len(points) < 2:
            return 0.0
        total = 0.0
        for idx in range(len(points) - 1):
            p1, p2 = points[idx], points[idx + 1]
            total += haversine_km(p1["lat"], p1["lon"], p2["lat"], p2["lon"])
        return round(total, 2)
