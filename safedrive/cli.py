"""Menu-driven console interface for SafeDrive – Vehicle Trip Logger."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from .driver_manager import VALID_DRIVER_STATUSES, DriverManager
from .logger import AppLogger
from .reports import ReportGenerator
from .sample_data import seed_sample_data
from .storage import StorageManager
from .tracker import EXPENSE_CATEGORIES, GPSExpenseTracker
from .trip_manager import TRIP_CATEGORIES, TRIP_STATUSES, TripManager
from .utils import (
    format_table,
    prompt_with_validation,
    validate_date,
    validate_non_empty,
    validate_number,
)
from .vehicle_manager import VALID_VEHICLE_STATUSES, VehicleManager


class SafeDriveCLI:
    """Interactive menu-driven console application coordinating all modules."""

    def __init__(
        self,
        data_file: str | Path = "data/safedrive_data.json",
        export_dir: str | Path = "exports",
        log_file: str | Path = "logs/safedrive.log",
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self.input_fn = input_fn
        self.output_fn = output_fn
        self.storage = StorageManager(data_file=data_file, export_dir=export_dir)
        self.logger = AppLogger(log_file=log_file)
        self.store = self.storage.load()

        self.vehicles = VehicleManager(self.store, self.storage, self.logger)
        self.drivers = DriverManager(self.store, self.storage, self.logger)
        self.trips = TripManager(self.store, self.storage, self.logger)
        self.tracker = GPSExpenseTracker(self.store, self.storage, self.logger)
        self.reports = ReportGenerator(self.store, self.storage, self.logger)

    def run(self) -> None:
        """Start the main interactive console menu loop."""
        self.logger.log("CLI", "START", "Application session started")
        self.output_fn("\n==========================================")
        self.output_fn("   SafeDrive - Vehicle Trip Logger")
        self.output_fn("==========================================")

        menu_actions = {
            "1": self._trip_menu,
            "2": self._vehicle_menu,
            "3": self._driver_menu,
            "4": self._tracker_menu,
            "5": self._reports_menu,
            "6": self._utilities_menu,
        }

        while True:
            self.output_fn(
                "\nMain Menu:\n"
                "  1. Trip Manager\n"
                "  2. Vehicle Manager\n"
                "  3. Driver Manager\n"
                "  4. GPS & Expense Tracker\n"
                "  5. Summaries & Reports\n"
                "  6. Utilities & Audit Logs\n"
                "  0. Exit"
            )
            choice = self.input_fn("Select an option: ").strip()
            if choice == "0":
                self.storage.save(self.store)
                self.logger.log("CLI", "EXIT", "Application session ended")
                self.output_fn("Data saved. Goodbye!")
                break
            handler = menu_actions.get(choice)
            if handler is None:
                self.output_fn("Invalid choice. Please enter a number from 0 to 6.")
                continue
            handler()

    def _run_submenu(self, title: str, options: list[tuple[str, str, Callable[[], None]]]) -> None:
        dispatch = {key: fn for key, _, fn in options}
        while True:
            self.output_fn(f"\n--- {title} ---")
            for key, label, _ in options:
                self.output_fn(f"  {key}. {label}")
            self.output_fn("  0. Back to Main Menu")
            choice = self.input_fn("Choose action: ").strip()
            if choice == "0":
                return
            action = dispatch.get(choice)
            if action is None:
                self.output_fn("Invalid option.")
                continue
            try:
                action()
            except ValueError as exc:
                self.output_fn(f"Error: {exc}")

    # ---------------- Trip Menu ----------------
    def _trip_menu(self) -> None:
        self._run_submenu(
            "Trip Manager",
            [
                ("1", "Add New Trip", self._add_trip),
                ("2", "Complete In-Progress Trip", self._complete_trip),
                ("3", "List / Filter Trips", self._list_trips),
                ("4", "Update Trip", self._update_trip),
                ("5", "Delete Trip", self._delete_trip),
            ],
        )

    def _add_trip(self) -> None:
        self._show_vehicles_brief()
        vehicle_id = self._prompt_text("Vehicle ID")
        self._show_drivers_brief()
        driver_id = self._prompt_text("Driver ID")
        origin = self._prompt_text("Origin")
        destination = self._prompt_text("Destination")
        category = self._prompt_text(
            f"Category ({'/'.join(TRIP_CATEGORIES)})", default="Business"
        )
        trip_date = prompt_with_validation(
            self.input_fn,
            self.output_fn,
            "Trip Date (YYYY-MM-DD, blank for today)",
            lambda v: validate_date(v, "Trip date"),
            allow_blank=True,
        )
        start_odo = self._prompt_float("Start Odometer km (blank for vehicle current)", allow_blank=True)
        end_odo = self._prompt_float("End Odometer km (blank if In Progress)", allow_blank=True)
        notes = self.input_fn("Notes (optional): ").strip()

        trip = self.trips.add_trip(
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            origin=origin,
            destination=destination,
            category=category,
            trip_date=trip_date,
            start_odometer=start_odo,
            end_odometer=end_odo,
            notes=notes,
        )
        self.output_fn(f"Trip created: {trip['id']} [{trip['status']}] ({trip['distance_km']} km)")

    def _complete_trip(self) -> None:
        in_progress = self.trips.filter_trips(status="In Progress")
        self._print_trips_table(in_progress)
        if not in_progress:
            return
        trip_id = self._prompt_text("Trip ID to complete")
        end_odo = self._prompt_float("End Odometer (km)")
        notes = self.input_fn("Completion notes (optional, blank to keep): ").strip() or None
        trip = self.trips.complete_trip(trip_id, end_odo, notes=notes)
        self.output_fn(f"Trip {trip['id']} marked Completed. Distance: {trip['distance_km']} km.")

    def _list_trips(self) -> None:
        self.output_fn("Filter options (press Enter to skip any filter):")
        category = self.input_fn(f"  Category ({'/'.join(TRIP_CATEGORIES)}): ").strip() or None
        status = self.input_fn(f"  Status ({'/'.join(TRIP_STATUSES)}): ").strip() or None
        vehicle_id = self.input_fn("  Vehicle ID: ").strip() or None
        driver_id = self.input_fn("  Driver ID: ").strip() or None
        start_date = self.input_fn("  From Date (YYYY-MM-DD): ").strip() or None
        end_date = self.input_fn("  To Date (YYYY-MM-DD): ").strip() or None
        query = self.input_fn("  Keyword (origin/destination/notes): ").strip() or None

        rows = self.trips.filter_trips(
            category=category,
            status=status,
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            start_date=start_date,
            end_date=end_date,
            query=query,
        )
        self._print_trips_table(rows)

    def _update_trip(self) -> None:
        self._print_trips_table(self.trips.list_all())
        trip_id = self._prompt_text("Trip ID to update")
        self.output_fn("Leave blank to keep existing value:")
        origin = self.input_fn("New Origin: ").strip() or None
        destination = self.input_fn("New Destination: ").strip() or None
        category = self.input_fn(f"New Category ({'/'.join(TRIP_CATEGORIES)}): ").strip() or None
        status = self.input_fn(f"New Status ({'/'.join(TRIP_STATUSES)}): ").strip() or None
        notes = self.input_fn("New Notes: ").strip()
        notes_val = notes if notes else None

        trip = self.trips.update_trip(
            trip_id,
            origin=origin,
            destination=destination,
            category=category,
            status=status,
            notes=notes_val,
        )
        self.output_fn(f"Updated trip {trip['id']}.")

    def _delete_trip(self) -> None:
        self._print_trips_table(self.trips.list_all())
        trip_id = self._prompt_text("Trip ID to delete")
        removed = self.trips.delete_trip(trip_id)
        self.output_fn(f"Deleted trip {removed['id']} and its linked expenses.")

    # ---------------- Vehicle Menu ----------------
    def _vehicle_menu(self) -> None:
        self._run_submenu(
            "Vehicle Manager",
            [
                ("1", "Add Vehicle", self._add_vehicle),
                ("2", "List / Search Vehicles", self._list_vehicles),
                ("3", "Update Vehicle", self._update_vehicle),
                ("4", "Delete Vehicle", self._delete_vehicle),
            ],
        )

    def _add_vehicle(self) -> None:
        plate = self._prompt_text("Plate Number")
        make = self._prompt_text("Make")
        model = self._prompt_text("Model")
        v_type = self._prompt_text("Vehicle Type", default="Sedan")
        fuel = self._prompt_text("Fuel Type", default="Petrol")
        odo = self._prompt_float("Current Odometer (km)", default="0")
        status = self._prompt_text(f"Status ({'/'.join(VALID_VEHICLE_STATUSES)})", default="Active")
        vehicle = self.vehicles.add_vehicle(plate, make, model, v_type, fuel, odo, status)
        self.output_fn(f"Vehicle added: {vehicle['id']} ({vehicle['plate_number']})")

    def _list_vehicles(self) -> None:
        query = self.input_fn("Search keyword (blank for all): ").strip()
        rows = self.vehicles.search(query)
        self._show_vehicles_brief(rows)

    def _update_vehicle(self) -> None:
        self._show_vehicles_brief()
        vehicle_id = self._prompt_text("Vehicle ID to update")
        self.output_fn("Leave blank to keep existing value:")
        make = self.input_fn("New Make: ").strip() or None
        model = self.input_fn("New Model: ").strip() or None
        status = self.input_fn(f"New Status ({'/'.join(VALID_VEHICLE_STATUSES)}): ").strip() or None
        odo = self._prompt_float("New Odometer (km)", allow_blank=True)
        vehicle = self.vehicles.update_vehicle(
            vehicle_id, make=make, model=model, status=status, odometer_km=odo
        )
        self.output_fn(f"Updated vehicle {vehicle['id']}.")

    def _delete_vehicle(self) -> None:
        self._show_vehicles_brief()
        vehicle_id = self._prompt_text("Vehicle ID to delete")
        removed = self.vehicles.delete_vehicle(vehicle_id)
        self.output_fn(f"Deleted vehicle {removed['id']}.")

    # ---------------- Driver Menu ----------------
    def _driver_menu(self) -> None:
        self._run_submenu(
            "Driver Manager",
            [
                ("1", "Add Driver", self._add_driver),
                ("2", "List / Search Drivers", self._list_drivers),
                ("3", "Update Driver", self._update_driver),
                ("4", "Delete Driver", self._delete_driver),
            ],
        )

    def _add_driver(self) -> None:
        name = self._prompt_text("Driver Name")
        lic_no = self._prompt_text("License Number")
        lic_type = self._prompt_text("License Type (LMV/HMV/Commercial)", default="LMV")
        phone = self.input_fn("Phone Number (optional): ").strip()
        status = self._prompt_text(f"Status ({'/'.join(VALID_DRIVER_STATUSES)})", default="Available")
        driver = self.drivers.add_driver(name, lic_no, lic_type, phone, status)
        self.output_fn(f"Driver added: {driver['id']} ({driver['name']})")

    def _list_drivers(self) -> None:
        query = self.input_fn("Search keyword (blank for all): ").strip()
        rows = self.drivers.search(query)
        self._show_drivers_brief(rows)

    def _update_driver(self) -> None:
        self._show_drivers_brief()
        driver_id = self._prompt_text("Driver ID to update")
        self.output_fn("Leave blank to keep existing value:")
        name = self.input_fn("New Name: ").strip() or None
        phone = self.input_fn("New Phone: ").strip() or None
        status = self.input_fn(f"New Status ({'/'.join(VALID_DRIVER_STATUSES)}): ").strip() or None
        driver = self.drivers.update_driver(driver_id, name=name, phone=phone, status=status)
        self.output_fn(f"Updated driver {driver['id']}.")

    def _delete_driver(self) -> None:
        self._show_drivers_brief()
        driver_id = self._prompt_text("Driver ID to delete")
        removed = self.drivers.delete_driver(driver_id)
        self.output_fn(f"Deleted driver {removed['id']}.")

    # ---------------- GPS & Expense Tracker Menu ----------------
    def _tracker_menu(self) -> None:
        self._run_submenu(
            "GPS & Expense Tracker",
            [
                ("1", "Log Start/End GPS Coordinates for Trip", self._log_gps),
                ("2", "Add GPS Waypoint to Trip", self._add_waypoint),
                ("3", "View Trip GPS Log", self._view_gps),
                ("4", "Add Trip Expense", self._add_expense),
                ("5", "List Expenses", self._list_expenses),
                ("6", "Delete Expense", self._delete_expense),
            ],
        )

    def _log_gps(self) -> None:
        self._print_trips_table(self.trips.list_all())
        trip_id = self._prompt_text("Trip ID")
        s_lat = self._prompt_float("Start Latitude (-90 to 90)", min_val=-90.0, max_val=90.0)
        s_lon = self._prompt_float("Start Longitude (-180 to 180)", min_val=-180.0, max_val=180.0)
        e_lat = self._prompt_float("End Latitude (blank if ongoing)", allow_blank=True, min_val=-90.0, max_val=90.0)
        e_lon = None
        if e_lat is not None:
            e_lon = self._prompt_float("End Longitude (-180 to 180)", min_val=-180.0, max_val=180.0)
        gps_log = self.tracker.log_gps_coordinates(trip_id, s_lat, s_lon, e_lat, e_lon)
        self.output_fn(f"GPS saved. Computed route distance: {gps_log['gps_distance_km']} km.")

    def _add_waypoint(self) -> None:
        self._print_trips_table(self.trips.list_all())
        trip_id = self._prompt_text("Trip ID")
        lat = self._prompt_float("Waypoint Latitude (-90 to 90)", min_val=-90.0, max_val=90.0)
        lon = self._prompt_float("Waypoint Longitude (-180 to 180)", min_val=-180.0, max_val=180.0)
        label = self.input_fn("Waypoint Label (optional): ").strip()
        gps_log = self.tracker.add_waypoint(trip_id, lat, lon, label)
        self.output_fn(
            f"Waypoint added. Total waypoints: {len(gps_log['waypoints'])}, GPS dist: {gps_log['gps_distance_km']} km."
        )

    def _view_gps(self) -> None:
        trip_id = self._prompt_text("Trip ID")
        trip = self.trips.get(trip_id)
        if trip is None:
            raise ValueError(f"Trip '{trip_id}' not found.")
        gps = trip.get("gps_log")
        if not gps:
            self.output_fn(f"No GPS data recorded for {trip['id']}.")
            return
        self.output_fn(f"GPS Log for {trip['id']}:")
        self.output_fn(f"  Start     : {gps.get('start')}")
        self.output_fn(f"  End       : {gps.get('end')}")
        self.output_fn(f"  Waypoints : {len(gps.get('waypoints', []))}")
        for wp in gps.get("waypoints", []):
            self.output_fn(f"    - ({wp['lat']}, {wp['lon']}) {wp.get('label', '')}".rstrip())
        self.output_fn(f"  GPS Dist  : {gps.get('gps_distance_km', 0.0)} km")

    def _add_expense(self) -> None:
        self._print_trips_table(self.trips.list_all())
        trip_id = self._prompt_text("Trip ID")
        category = self._prompt_text(f"Category ({'/'.join(EXPENSE_CATEGORIES)})", default="Fuel")
        amount = self._prompt_float("Amount", min_val=0.01)
        exp_date = prompt_with_validation(
            self.input_fn,
            self.output_fn,
            "Expense Date (YYYY-MM-DD, blank for today)",
            lambda v: validate_date(v, "Expense date"),
            allow_blank=True,
        )
        desc = self.input_fn("Description (optional): ").strip()
        exp = self.tracker.add_expense(trip_id, category, amount, exp_date, desc)
        self.output_fn(f"Expense recorded: {exp['id']} ({exp['category']} - {exp['amount']:.2f})")

    def _list_expenses(self) -> None:
        trip_id = self.input_fn("Filter by Trip ID (blank for all): ").strip()
        rows = self.tracker.get_trip_expenses(trip_id) if trip_id else self.tracker.list_all()
        columns = [
            ("id", "ID"),
            ("trip_id", "Trip"),
            ("date", "Date"),
            ("category", "Category"),
            ("amount", "Amount"),
            ("description", "Description"),
        ]
        self.output_fn(format_table(rows, columns, "No expenses found."))

    def _delete_expense(self) -> None:
        self._list_expenses()
        exp_id = self._prompt_text("Expense ID to delete")
        removed = self.tracker.delete_expense(exp_id)
        self.output_fn(f"Deleted expense {removed['id']}.")

    # ---------------- Reports Menu ----------------
    def _reports_menu(self) -> None:
        self._run_submenu(
            "Summaries & Reports",
            [
                ("1", "Fleet & Trip Summary", lambda: self.output_fn("\n" + self.reports.format_fleet_summary())),
                ("2", "Vehicle Utilization Report", lambda: self.output_fn("\n" + self.reports.format_vehicle_report())),
                ("3", "Driver Activity Report", lambda: self.output_fn("\n" + self.reports.format_driver_report())),
                ("4", "Expense Breakdown", lambda: self.output_fn("\n" + self.reports.format_expense_report())),
                ("5", "Export Summary (TXT) & Data (CSV)", self._export_all_reports),
            ],
        )

    def _export_all_reports(self) -> None:
        txt_path = self.reports.export_summary_txt()
        trips_csv = self.reports.export_trips_csv()
        exp_csv = self.reports.export_expenses_csv()
        self.output_fn(f"Exported summary TXT : {txt_path}")
        self.output_fn(f"Exported trips CSV   : {trips_csv}")
        self.output_fn(f"Exported expenses CSV: {exp_csv}")

    # ---------------- Utilities Menu ----------------
    def _utilities_menu(self) -> None:
        self._run_submenu(
            "Utilities & Audit Logs",
            [
                ("1", "View Recent Activity Logs", self._view_logs),
                ("2", "Load / Reset Sample Data", self._load_sample_data),
                ("3", "Save Store Now", self._save_now),
            ],
        )

    def _view_logs(self) -> None:
        lines = self.logger.read_recent(20)
        if not lines:
            self.output_fn("No log entries yet.")
            return
        self.output_fn("\n".join(lines))

    def _load_sample_data(self) -> None:
        confirm = self.input_fn("Replace current data with sample dataset? (yes/no): ").strip().lower()
        if confirm not in ("y", "yes"):
            self.output_fn("Sample data load cancelled.")
            return
        seed_sample_data(self.store, self.storage, self.logger)
        self.output_fn("Sample dataset loaded and saved.")

    def _save_now(self) -> None:
        path = self.storage.save(self.store)
        self.logger.log("CLI", "MANUAL_SAVE", str(path))
        self.output_fn(f"Store saved to {path}")

    # ---------------- Shared Display & Input Helpers ----------------
    def _prompt_text(self, label: str, default: str | None = None) -> str:
        return str(
            prompt_with_validation(
                self.input_fn,
                self.output_fn,
                label,
                lambda v: validate_non_empty(v, label),
                default=default,
            )
        )

    def _prompt_float(
        self,
        label: str,
        default: str | None = None,
        allow_blank: bool = False,
        min_val: float = 0.0,
        max_val: float | None = None,
    ) -> Any:
        return prompt_with_validation(
            self.input_fn,
            self.output_fn,
            label,
            lambda v: float(validate_number(v, label, min_value=min_val, max_value=max_val)),
            default=default,
            allow_blank=allow_blank,
        )

    def _show_vehicles_brief(self, rows: list[dict[str, Any]] | None = None) -> None:
        data = self.vehicles.list_all() if rows is None else rows
        columns = [
            ("id", "ID"),
            ("plate_number", "Plate"),
            ("make", "Make"),
            ("model", "Model"),
            ("vehicle_type", "Type"),
            ("odometer_km", "Odometer"),
            ("status", "Status"),
        ]
        self.output_fn(format_table(data, columns, "No vehicles registered."))

    def _show_drivers_brief(self, rows: list[dict[str, Any]] | None = None) -> None:
        data = self.drivers.list_all() if rows is None else rows
        columns = [
            ("id", "ID"),
            ("name", "Name"),
            ("license_number", "License No"),
            ("license_type", "Type"),
            ("phone", "Phone"),
            ("status", "Status"),
        ]
        self.output_fn(format_table(data, columns, "No drivers registered."))

    def _print_trips_table(self, rows: list[dict[str, Any]]) -> None:
        columns = [
            ("id", "ID"),
            ("date", "Date"),
            ("vehicle_id", "Vehicle"),
            ("driver_id", "Driver"),
            ("origin", "Origin"),
            ("destination", "Destination"),
            ("category", "Category"),
            ("distance_km", "Dist(km)"),
            ("status", "Status"),
        ]
        self.output_fn(format_table(rows, columns, "No matching trips found."))
