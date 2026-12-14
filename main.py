"""Entry point for SafeDrive – Vehicle Trip Logger."""

from __future__ import annotations

from pathlib import Path

from safedrive.cli import SafeDriveCLI
from safedrive.sample_data import seed_sample_data


def create_app(base_dir: str | Path | None = None) -> SafeDriveCLI:
    """Create a configured SafeDriveCLI instance and seed sample data on first launch."""
    root = Path(base_dir) if base_dir else Path(__file__).resolve().parent
    data_file = root / "data" / "safedrive_data.json"
    export_dir = root / "exports"
    log_file = root / "logs" / "safedrive.log"

    first_run = not data_file.exists()
    app = SafeDriveCLI(data_file=data_file, export_dir=export_dir, log_file=log_file)
    if first_run:
        seed_sample_data(app.store, app.storage, app.logger)
    return app


def main() -> None:
    app = create_app()
    app.run()


if __name__ == "__main__":
    main()
