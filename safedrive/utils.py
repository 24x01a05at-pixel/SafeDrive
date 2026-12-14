"""Shared utility functions for ID generation, validation, filtering, and formatting."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Callable


def generate_next_id(records: list[dict[str, Any]], prefix: str) -> str:
    """Generate the next sequential ID like VEH-001 from existing records."""
    max_num = 0
    expected_prefix = f"{prefix}-"
    for record in records:
        rec_id = str(record.get("id", ""))
        if rec_id.startswith(expected_prefix):
            tail = rec_id[len(expected_prefix) :]
            if tail.isdigit():
                max_num = max(max_num, int(tail))
    return f"{prefix}-{max_num + 1:03d}"


def find_by_id(records: list[dict[str, Any]], record_id: str) -> dict[str, Any] | None:
    """Find a record by case-insensitive ID match."""
    needle = record_id.strip().upper()
    for record in records:
        if str(record.get("id", "")).upper() == needle:
            return record
    return None


def delete_by_id(records: list[dict[str, Any]], record_id: str) -> dict[str, Any] | None:
    """Remove and return the matching record by ID, or None if not found."""
    needle = record_id.strip().upper()
    for index, record in enumerate(records):
        if str(record.get("id", "")).upper() == needle:
            return records.pop(index)
    return None


def filter_records(
    records: list[dict[str, Any]],
    filters: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Filter records by exact case-insensitive string or value match for non-None fields."""
    if not filters:
        return list(records)

    active = {k: v for k, v in filters.items() if v is not None and v != ""}
    if not active:
        return list(records)

    results: list[dict[str, Any]] = []
    for record in records:
        if all(_matches(record.get(key), expected) for key, expected in active.items()):
            results.append(record)
    return results


def _matches(actual: Any, expected: Any) -> bool:
    if isinstance(actual, str) and isinstance(expected, str):
        return actual.strip().lower() == expected.strip().lower()
    return actual == expected


def validate_non_empty(value: str, field_name: str) -> str:
    """Validate and strip a required text field."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty.")
    return cleaned


def validate_date(date_str: str, field_name: str = "Date") -> str:
    """Validate YYYY-MM-DD date strings."""
    cleaned = date_str.strip()
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"{field_name} must be in YYYY-MM-DD format.") from exc
    return cleaned


def validate_number(
    value: Any,
    field_name: str,
    min_value: float | None = None,
    max_value: float | None = None,
    as_int: bool = False,
) -> float | int:
    """Parse and range-check a numeric value."""
    try:
        num = int(value) if as_int else float(value)
    except (TypeError, ValueError) as exc:
        kind = "integer" if as_int else "number"
        raise ValueError(f"{field_name} must be a valid {kind}.") from exc

    if min_value is not None and num < min_value:
        raise ValueError(f"{field_name} must be at least {min_value}.")
    if max_value is not None and num > max_value:
        raise ValueError(f"{field_name} must be at most {max_value}.")
    return num


def validate_coordinates(lat: float, lon: float) -> tuple[float, float]:
    """Validate geographic latitude and longitude coordinates."""
    lat_val = float(validate_number(lat, "Latitude", min_value=-90.0, max_value=90.0))
    lon_val = float(validate_number(lon, "Longitude", min_value=-180.0, max_value=180.0))
    return (round(lat_val, 6), round(lon_val, 6))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two GPS points."""
    radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(radius_km * c, 2)


def format_table(
    rows: list[dict[str, Any]],
    columns: list[tuple[str, str]],
    empty_message: str = "No records found.",
) -> str:
    """Format a list of dicts into an aligned ASCII table."""
    if not rows:
        return empty_message

    headers = [label for _, label in columns]
    keys = [key for key, _ in columns]
    matrix = [[str(row.get(key, "")) for key in keys] for row in rows]
    widths = [
        max([len(headers[i])] + [len(r[i]) for r in matrix])
        for i in range(len(columns))
    ]

    def _fmt_row(values: list[str]) -> str:
        return " | ".join(val.ljust(widths[i]) for i, val in enumerate(values))

    separator = "-+-".join("-" * w for w in widths)
    lines = [_fmt_row(headers), separator]
    lines.extend(_fmt_row(row) for row in matrix)
    return "\n".join(lines)


def prompt_with_validation(
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
    prompt: str,
    validator: Callable[[str], Any],
    default: str | None = None,
    allow_blank: bool = False,
) -> Any:
    """Repeatedly prompt user input until `validator` succeeds or blank is allowed."""
    suffix = f" [{default}]" if default is not None else ""
    while True:
        raw = input_fn(f"{prompt}{suffix}: ").strip()
        if not raw:
            if default is not None:
                raw = default
            elif allow_blank:
                return None
        try:
            return validator(raw)
        except ValueError as exc:
            output_fn(f"Invalid input: {exc}")
