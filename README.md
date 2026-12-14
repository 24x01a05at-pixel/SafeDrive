# SafeDrive – Vehicle Trip Logger

A modular, menu-driven Python console application for logging vehicles, drivers, trips, GPS routes, and trip expenses, with persistent JSON/TXT/CSV storage and formatted summary reports.

## Architecture (Mapped to Block Diagram)

- **User Interface (`safedrive/cli.py`, `main.py`)**: Menu-driven console interface (`SafeDriveCLI`).
- **Core Operations**:
  - `safedrive/trip_manager.py` (**Trip Manager**): Log, complete, update, delete, and filter trips by category, status, vehicle, driver, date range, and keyword.
  - `safedrive/vehicle_manager.py` (**Vehicle Manager**): Register, search, update, and delete vehicles with odometer tracking and referential checks.
  - `safedrive/driver_manager.py` (**Driver Manager**): Register, search, update, and delete drivers with license and availability tracking.
  - `safedrive/tracker.py` (**GPS & Expense Tracker**): Log start/end GPS coordinates, route waypoints (Haversine distance), and categorized trip expenses.
  - `safedrive/utils.py` & `safedrive/logger.py` (**Utilities & Logger**): Input validation, ID generation, ASCII tables, Haversine distance, and plain-text audit logging (`logs/safedrive.log`).
- **Storage Layer (`safedrive/storage.py`)**:
  - Persistent JSON data store (`data/safedrive_data.json`).
  - CSV exports (`exports/trips_export.csv`, `exports/expenses_export.csv`).
  - TXT report exports (`exports/safedrive_summary.txt`) and TXT activity logs.
- **Output Display (`safedrive/reports.py`)**: Fleet KPIs, vehicle utilization & cost/km, driver activity, and expense breakdowns.

## Running the Application

```bash
cd safedrive
python main.py
```

On first launch, sample vehicles, drivers, trips, and expenses are automatically seeded into `data/safedrive_data.json`.

## Running Tests

```bash
cd safedrive
python -m unittest discover -s tests -v
```
