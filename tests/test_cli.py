"""End-to-end console menu tests for SafeDriveCLI."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from safedrive.cli import SafeDriveCLI


class CLIIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_interactive_flow_seed_add_trip_report_export_and_exit(self) -> None:
        inputs = iter(
            [
                # 6 -> Utilities -> 2 -> Load Sample Data -> yes -> 0 Back
                "6",
                "2",
                "yes",
                "0",
                # 1 -> Trip Manager -> 1 -> Add Trip -> VEH-002, DRV-001, ...
                "1",
                "1",
                "VEH-002",
                "DRV-001",
                "Secunderabad",
                "Kukatpally",
                "Commute",
                "2026-12-14",
                "",  # start odometer (use current 28640)
                "28662",  # end odometer
                "Evening return",
                "0",  # Back to main menu
                # 5 -> Reports -> 1 Fleet Summary -> 5 Export -> 0 Back
                "5",
                "1",
                "5",
                "0",
                # 0 -> Exit
                "0",
            ]
        )
        outputs: list[str] = []

        cli = SafeDriveCLI(
            data_file=self.root / "data" / "safedrive.json",
            export_dir=self.root / "exports",
            log_file=self.root / "logs" / "safedrive.log",
            input_fn=lambda _prompt: next(inputs),
            output_fn=outputs.append,
        )
        cli.run()

        full_output = "\n".join(outputs)
        self.assertIn("Sample dataset loaded and saved.", full_output)
        self.assertIn("Trip created: TRP-004 [Completed] (22.0 km)", full_output)
        self.assertIn("Total Distance   : 105.00 km", full_output)
        self.assertIn("Data saved. Goodbye!", full_output)

        # Verify persisted files exist
        self.assertTrue((self.root / "data" / "safedrive.json").exists())
        self.assertTrue((self.root / "exports" / "safedrive_summary.txt").exists())
        self.assertTrue((self.root / "exports" / "trips_export.csv").exists())
        self.assertTrue((self.root / "exports" / "expenses_export.csv").exists())
        self.assertTrue((self.root / "logs" / "safedrive.log").exists())


if __name__ == "__main__":
    unittest.main()
