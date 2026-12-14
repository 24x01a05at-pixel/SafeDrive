"""Output Display module generating summaries, reports, and TXT/CSV exports."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from .logger import AppLogger
from .storage import StorageManager
from .utils import format_table


class ReportGenerator:
    """Computes and formats operational summaries and exports reports."""

    def __init__(
        self,
        store: dict[str, list[dict[str, Any]]],
        storage: StorageManager,
        logger: AppLogger,
    ) -> None:
        self.store = store
        self.storage = storage
        self.logger = logger

    def fleet_summary_data(self) -> dict[str, Any]:
        """Compute high-level fleet, trip, distance, and expense KPIs."""
        vehicles = self.store.get("vehicles", [])
        drivers = self.store.get("drivers", [])
        trips = self.store.get("trips", [])
        expenses = self.store.get("expenses", [])

        total_distance = round(sum(float(t.get("distance_km", 0.0)) for t in trips), 2)
        total_expenses = round(sum(float(e.get("amount", 0.0)) for e in expenses), 2)
        cost_per_km = round(total_expenses / total_distance, 2) if total_distance > 0 else 0.0

        status_counts: dict[str, int] = {}
        category_distance: dict[str, float] = {}
        for trip in trips:
            st = trip.get("status", "Unknown")
            status_counts[st] = status_counts.get(st, 0) + 1
            cat = trip.get("category", "Other")
            category_distance[cat] = round(
                category_distance.get(cat, 0.0) + float(trip.get("distance_km", 0.0)), 2
            )

        return {
            "total_vehicles": len(vehicles),
            "active_vehicles": sum(1 for v in vehicles if v.get("status") == "Active"),
            "total_drivers": len(drivers),
            "available_drivers": sum(1 for d in drivers if d.get("status") == "Available"),
            "total_trips": len(trips),
            "trip_status_counts": status_counts,
            "total_distance_km": total_distance,
            "total_expenses": total_expenses,
            "cost_per_km": cost_per_km,
            "distance_by_category": category_distance,
        }

    def vehicle_report_rows(self) -> list[dict[str, Any]]:
        """Aggregate trip count, distance, and expense metrics per vehicle."""
        trips = self.store.get("trips", [])
        expenses = self.store.get("expenses", [])
        trip_to_vehicle = {t["id"]: t.get("vehicle_id") for t in trips}

        rows: list[dict[str, Any]] = []
        for vehicle in self.store.get("vehicles", []):
            vid = vehicle["id"]
            v_trips = [t for t in trips if t.get("vehicle_id") == vid]
            v_distance = round(sum(float(t.get("distance_km", 0.0)) for t in v_trips), 2)
            v_expenses = round(
                sum(
                    float(e.get("amount", 0.0))
                    for e in expenses
                    if trip_to_vehicle.get(e.get("trip_id")) == vid
                ),
                2,
            )
            cost_per_km = round(v_expenses / v_distance, 2) if v_distance > 0 else 0.0
            rows.append(
                {
                    "id": vid,
                    "plate_number": vehicle.get("plate_number", ""),
                    "vehicle": f"{vehicle.get('make', '')} {vehicle.get('model', '')}".strip(),
                    "trips": len(v_trips),
                    "distance_km": f"{v_distance:.2f}",
                    "expenses": f"{v_expenses:.2f}",
                    "cost_per_km": f"{cost_per_km:.2f}",
                    "odometer_km": f"{float(vehicle.get('odometer_km', 0.0)):.2f}",
                    "status": vehicle.get("status", ""),
                }
            )
        return rows

    def driver_report_rows(self) -> list[dict[str, Any]]:
        """Aggregate trip count, completion count, and distance per driver."""
        trips = self.store.get("trips", [])
        rows: list[dict[str, Any]] = []
        for driver in self.store.get("drivers", []):
            did = driver["id"]
            d_trips = [t for t in trips if t.get("driver_id") == did]
            completed = sum(1 for t in d_trips if t.get("status") == "Completed")
            distance = round(sum(float(t.get("distance_km", 0.0)) for t in d_trips), 2)
            rows.append(
                {
                    "id": did,
                    "name": driver.get("name", ""),
                    "license_type": driver.get("license_type", ""),
                    "trips": len(d_trips),
                    "completed": completed,
                    "distance_km": f"{distance:.2f}",
                    "status": driver.get("status", ""),
                }
            )
        return rows

    def expense_breakdown_rows(self) -> list[dict[str, Any]]:
        """Group expenses by category with item count and totals."""
        grouped: dict[str, dict[str, Any]] = {}
        for exp in self.store.get("expenses", []):
            cat = exp.get("category", "Other")
            bucket = grouped.setdefault(cat, {"category": cat, "count": 0, "total": 0.0})
            bucket["count"] += 1
            bucket["total"] = round(bucket["total"] + float(exp.get("amount", 0.0)), 2)

        rows = sorted(grouped.values(), key=lambda r: r["total"], reverse=True)
        for row in rows:
            row["total"] = f"{row['total']:.2f}"
        return rows

    def format_fleet_summary(self) -> str:
        """Render the full fleet summary as a multi-section text report."""
        kpi = self.fleet_summary_data()
        lines = [
            "=== SafeDrive Fleet & Trip Summary ===",
            f"Generated        : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Vehicles         : {kpi['total_vehicles']} total ({kpi['active_vehicles']} Active)",
            f"Drivers          : {kpi['total_drivers']} total ({kpi['available_drivers']} Available)",
            f"Trips            : {kpi['total_trips']} total",
            f"Total Distance   : {kpi['total_distance_km']:.2f} km",
            f"Total Expenses   : {kpi['total_expenses']:.2f}",
            f"Avg Cost / km    : {kpi['cost_per_km']:.2f}",
            "",
            "-- Trips by Status --",
        ]
        if kpi["trip_status_counts"]:
            for status, count in sorted(kpi["trip_status_counts"].items()):
                lines.append(f"  {status:<15}: {count}")
        else:
            lines.append("  No trips recorded.")

        lines.append("")
        lines.append("-- Distance by Category --")
        if kpi["distance_by_category"]:
            for cat, dist in sorted(kpi["distance_by_category"].items()):
                lines.append(f"  {cat:<15}: {dist:.2f} km")
        else:
            lines.append("  No distance recorded.")
        return "\n".join(lines)

    def format_vehicle_report(self) -> str:
        """Render the vehicle utilization table."""
        columns = [
            ("id", "ID"),
            ("plate_number", "Plate"),
            ("vehicle", "Vehicle"),
            ("trips", "Trips"),
            ("distance_km", "Dist (km)"),
            ("expenses", "Expenses"),
            ("cost_per_km", "Cost/km"),
            ("odometer_km", "Odometer"),
            ("status", "Status"),
        ]
        return format_table(self.vehicle_report_rows(), columns, "No vehicles available.")

    def format_driver_report(self) -> str:
        """Render the driver activity table."""
        columns = [
            ("id", "ID"),
            ("name", "Driver"),
            ("license_type", "License"),
            ("trips", "Trips"),
            ("completed", "Completed"),
            ("distance_km", "Dist (km)"),
            ("status", "Status"),
        ]
        return format_table(self.driver_report_rows(), columns, "No drivers available.")

    def format_expense_report(self) -> str:
        """Render the expense category breakdown table."""
        columns = [
            ("category", "Category"),
            ("count", "Entries"),
            ("total", "Total Amount"),
        ]
        table = format_table(self.expense_breakdown_rows(), columns, "No expenses recorded.")
        overall = sum(float(e.get("amount", 0.0)) for e in self.store.get("expenses", []))
        return f"{table}\n\nOverall Expenses: {overall:.2f}"

    def export_summary_txt(self, filename: str = "safedrive_summary.txt") -> Path:
        """Export combined fleet, vehicle, driver, and expense reports to a TXT file."""
        content = "\n\n".join(
            [
                self.format_fleet_summary(),
                "=== Vehicle Utilization Report ===\n" + self.format_vehicle_report(),
                "=== Driver Activity Report ===\n" + self.format_driver_report(),
                "=== Expense Breakdown ===\n" + self.format_expense_report(),
            ]
        )
        path = self.storage.export_txt(filename, content)
        self.logger.log("ReportGenerator", "EXPORT_TXT", str(path))
        return path

    def export_trips_csv(self, filename: str = "trips_export.csv") -> Path:
        """Export all trips to CSV."""
        fields = [
            "id",
            "date",
            "vehicle_id",
            "driver_id",
            "origin",
            "destination",
            "category",
            "start_odometer",
            "end_odometer",
            "distance_km",
            "status",
            "notes",
        ]
        path = self.storage.export_csv(filename, self.store.get("trips", []), fields)
        self.logger.log("ReportGenerator", "EXPORT_TRIPS_CSV", str(path))
        return path

    def export_expenses_csv(self, filename: str = "expenses_export.csv") -> Path:
        """Export all expenses to CSV."""
        fields = ["id", "trip_id", "category", "amount", "date", "description"]
        path = self.storage.export_csv(filename, self.store.get("expenses", []), fields)
        self.logger.log("ReportGenerator", "EXPORT_EXPENSES_CSV", str(path))
        return path
