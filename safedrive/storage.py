"""Persistent Storage Layer supporting JSON, CSV, and TXT formats."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

DEFAULT_DATA_KEYS = ("vehicles", "drivers", "trips", "expenses")


def empty_store() -> dict[str, list[dict[str, Any]]]:
    """Return a fresh empty in-memory store structure."""
    return {key: [] for key in DEFAULT_DATA_KEYS}


class StorageManager:
    """Manages loading/saving application state and exporting CSV/TXT files."""

    def __init__(
        self,
        data_file: str | Path = "data/safedrive_data.json",
        export_dir: str | Path = "exports",
    ) -> None:
        self.data_file = Path(data_file)
        self.export_dir = Path(export_dir)
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        self.export_dir.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict[str, list[dict[str, Any]]]:
        """Load JSON data from disk, returning an empty store if missing."""
        if not self.data_file.exists():
            return empty_store()

        raw = self.data_file.read_text(encoding="utf-8").strip()
        if not raw:
            return empty_store()

        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Corrupted JSON store at {self.data_file}: {exc}") from exc

        if not isinstance(loaded, dict):
            raise ValueError(f"Expected JSON object in {self.data_file}")

        store = empty_store()
        for key in DEFAULT_DATA_KEYS:
            items = loaded.get(key, [])
            if isinstance(items, list):
                store[key] = items
        return store

    def save(self, store: dict[str, list[dict[str, Any]]]) -> Path:
        """Persist the full store dictionary to JSON."""
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        normalized = {key: list(store.get(key, [])) for key in DEFAULT_DATA_KEYS}
        temp_file = self.data_file.with_suffix(".tmp")
        temp_file.write_text(json.dumps(normalized, indent=2), encoding="utf-8")
        temp_file.replace(self.data_file)
        return self.data_file

    def export_csv(
        self,
        filename: str,
        records: list[dict[str, Any]],
        fieldnames: list[str] | None = None,
    ) -> Path:
        """Export a list of dictionaries to a CSV file inside `export_dir`."""
        self.export_dir.mkdir(parents=True, exist_ok=True)
        target = self.export_dir / filename
        headers = fieldnames or (list(records[0].keys()) if records else [])
        with target.open("w", newline="", encoding="utf-8") as handle:
            if headers:
                writer = csv.DictWriter(handle, fieldnames=headers, extrasaction="ignore")
                writer.writeheader()
                for row in records:
                    flat_row = {
                        k: (json.dumps(v) if isinstance(v, (list, dict)) else v)
                        for k, v in row.items()
                    }
                    writer.writerow(flat_row)
        return target

    def export_txt(self, filename: str, content: str) -> Path:
        """Write a formatted plain-text report to `export_dir`."""
        self.export_dir.mkdir(parents=True, exist_ok=True)
        target = self.export_dir / filename
        target.write_text(content, encoding="utf-8")
        return target
