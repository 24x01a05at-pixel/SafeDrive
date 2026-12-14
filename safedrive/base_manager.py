"""Shared base manager providing common CRUD, persistence, and logging helpers."""

from __future__ import annotations

from typing import Any

from .logger import AppLogger
from .storage import StorageManager
from .utils import delete_by_id, filter_records, find_by_id, generate_next_id


class BaseEntityManager:
    """Common operations over a named collection inside the shared data store."""

    collection_key: str = ""
    id_prefix: str = ""
    module_name: str = "Manager"

    def __init__(
        self,
        store: dict[str, list[dict[str, Any]]],
        storage: StorageManager,
        logger: AppLogger,
    ) -> None:
        self.store = store
        self.storage = storage
        self.logger = logger

    @property
    def records(self) -> list[dict[str, Any]]:
        return self.store.setdefault(self.collection_key, [])

    def list_all(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Return all records matching optional exact filters."""
        return filter_records(self.records, filters)

    def get(self, record_id: str) -> dict[str, Any] | None:
        """Retrieve a single record by ID."""
        return find_by_id(self.records, record_id)

    def _require(self, record_id: str, label: str) -> dict[str, Any]:
        record = self.get(record_id)
        if record is None:
            raise ValueError(f"{label} '{record_id}' not found.")
        return record

    def _next_id(self) -> str:
        return generate_next_id(self.records, self.id_prefix)

    def _save_and_log(self, action: str, details: str) -> None:
        self.storage.save(self.store)
        self.logger.log(self.module_name, action, details)

    def _delete_record(self, record_id: str, label: str) -> dict[str, Any]:
        removed = delete_by_id(self.records, record_id)
        if removed is None:
            raise ValueError(f"{label} '{record_id}' not found.")
        self._save_and_log("DELETE", f"Removed {label} {removed['id']}")
        return removed
