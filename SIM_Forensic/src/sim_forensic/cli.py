from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from .extractors import scan_evidence
from .report import generate_reports


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sim-forensic", description="SIM forensic artifact extraction and reporting")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="Scan an evidence folder and generate reports")
    scan_parser.add_argument("evidence_dir", type=Path, help="Folder containing SIM-related evidence exports")
    scan_parser.add_argument("--output", type=Path, default=Path("reports"), help="Output directory for reports")
    scan_parser.add_argument("--case-name", default=None, help="Case display name")

    return parser


def run_scan(evidence_dir: Path, output_dir: Path, case_name: str | None = None) -> dict[str, Path]:
    case = scan_evidence(evidence_dir, case_name=case_name)
    return generate_reports(case, output_dir)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "scan":
        outputs = run_scan(args.evidence_dir, args.output, args.case_name)
        print(f"JSON report: {outputs['json']}")
        print(f"CSV report: {outputs['csv']}")
        print(f"HTML report: {outputs['html']}")
        return 0

    parser.error("Unknown command")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
