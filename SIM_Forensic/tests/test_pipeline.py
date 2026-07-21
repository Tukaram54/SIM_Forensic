from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sim_forensic.cli import run_scan
from sim_forensic.extractors import scan_evidence
from sim_forensic.report import generate_reports


class PipelineTests(unittest.TestCase):
    def test_extracts_json_contact_and_generates_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir) / "evidence"
            root.mkdir()
            (root / "contacts.json").write_text(
                json.dumps([
                    {"name": "Alex Morgan", "phone": "+15551234567", "email": "alex@example.com"}
                ]),
                encoding="utf-8",
            )

            case = scan_evidence(root, case_name="Test Case")
            self.assertGreaterEqual(len(case.artifacts), 1)
            self.assertEqual(case.artifacts[0].artifact_type.value, "contact")

            output_dir = Path(tmp_dir) / "reports"
            outputs = generate_reports(case, output_dir)

            self.assertTrue(outputs["json"].exists())
            self.assertTrue(outputs["csv"].exists())
            self.assertTrue(outputs["html"].exists())

    def test_run_scan_entry_point(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir) / "evidence"
            root.mkdir()
            (root / "notes.txt").write_text("contact: Jordan\nsms: Meet at 7", encoding="utf-8")

            output_dir = Path(tmp_dir) / "reports"
            outputs = run_scan(root, output_dir, case_name="Entry Point Case")

            self.assertTrue(outputs["json"].exists())
            self.assertTrue(outputs["csv"].exists())
            self.assertTrue(outputs["html"].exists())


if __name__ == "__main__":
    unittest.main()
