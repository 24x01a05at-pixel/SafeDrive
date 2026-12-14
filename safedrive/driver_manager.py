"""Driver Manager module for SafeDrive Core Operations."""

from __future__ import annotations

from typing import Any

from .base_manager import BaseEntityManager
from .utils import validate_non_empty

VALID_DRIVER_STATUSES = ("Available", "On Trip", "Inactive")


class DriverManager(BaseEntityManager):
    """Handles CRUD, search, and status management for drivers."""

    collection_key = "drivers"
    id_prefix = "DRV"
    module_name = "DriverManager"

    def add_driver(
        self,
        name: str,
        license_number: str,
        license_type: str = "LMV",
        phone: str = "",
        status: str = "Available",
    ) -> dict[str, Any]:
        """Register a new driver with unique license validation."""
        lic = validate_non_empty(license_number, "License number").upper()
        if any(d["license_number"].upper() == lic for d in self.records):
            raise ValueError(f"Driver with license '{lic}' already exists.")

        driver = {
            "id": self._next_id(),
            "name": validate_non_empty(name, "Driver name"),
            "license_number": lic,
            "license_type": validate_non_empty(license_type, "License type").upper(),
            "phone": phone.strip(),
            "status": self._validate_status(status),
        }
        self.records.append(driver)
        self._save_and_log("ADD", f"{driver['id']} ({driver['name']})")
        return driver

    def update_driver(self, driver_id: str, **updates: Any) -> dict[str, Any]:
        """Update allowed fields on an existing driver."""
        driver = self._require(driver_id, "Driver")

        if "license_number" in updates and updates["license_number"] is not None:
            new_lic = validate_non_empty(str(updates["license_number"]), "License number").upper()
            conflict = any(
                d["license_number"].upper() == new_lic and d["id"] != driver["id"]
                for d in self.records
            )
            if conflict:
                raise ValueError(f"License '{new_lic}' belongs to another driver.")
            driver["license_number"] = new_lic

        if "name" in updates and updates["name"] is not None:
            driver["name"] = validate_non_empty(str(updates["name"]), "Driver name")

        if "license_type" in updates and updates["license_type"] is not None:
            driver["license_type"] = validate_non_empty(
                str(updates["license_type"]), "License type"
            ).upper()

        if "phone" in updates and updates["phone"] is not None:
            driver["phone"] = str(updates["phone"]).strip()

        if "status" in updates and updates["status"] is not None:
            driver["status"] = self._validate_status(str(updates["status"]))

        self._save_and_log("UPDATE", f"{driver['id']} ({driver['name']})")
        return driver

    def delete_driver(self, driver_id: str, force: bool = False) -> dict[str, Any]:
        """Delete a driver unless referenced by trips (unless `force=True`)."""
        driver = self._require(driver_id, "Driver")
        if not force:
            linked_trips = [
                t["id"]
                for t in self.store.get("trips", [])
                if t.get("driver_id", "").upper() == driver["id"].upper()
            ]
            if linked_trips:
                raise ValueError(
                    f"Cannot delete {driver['id']}: referenced by trip(s) {', '.join(linked_trips)}."
                )
        return self._delete_record(driver["id"], "Driver")

    def search(self, query: str) -> list[dict[str, Any]]:
        """Search drivers by ID, name, license number, type, or status."""
        needle = query.strip().lower()
        if not needle:
            return list(self.records)
        fields = ("id", "name", "license_number", "license_type", "phone", "status")
        return [
            d for d in self.records if any(needle in str(d.get(f, "")).lower() for f in fields)
        ]

    @staticmethod
    def _validate_status(status: str) -> str:
        cleaned = validate_non_empty(status, "Status").title()
        if cleaned not in VALID_DRIVER_STATUSES:
            raise ValueError(f"Status must be one of: {', '.join(VALID_DRIVER_STATUSES)}.")
        return cleaned
