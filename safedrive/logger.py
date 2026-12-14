"""Operational audit logger writing structured TXT logs."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path


class AppLogger:
    """Appends timestamped activity logs to a plain-text log file."""

    def __init__(self, log_file: str | Path = "logs/safedrive.log") -> None:
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def log(self, module: str, action: str, details: str = "", level: str = "INFO") -> str:
        """Write a single formatted log line and return it."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        suffix = f" | {details}" if details else ""
        entry = f"[{timestamp}] [{level.upper()}] [{module}] {action}{suffix}"
        with self.log_file.open("a", encoding="utf-8") as handle:
            handle.write(entry + "\n")
        return entry

    def read_recent(self, limit: int = 20) -> list[str]:
        """Return up to the last `limit` log lines."""
        if not self.log_file.exists() or limit <= 0:
            return []
        lines = self.log_file.read_text(encoding="utf-8").splitlines()
        return lines[-limit:]

    def clear(self) -> None:
        """Truncate the log file."""
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.log_file.write_text("", encoding="utf-8")
