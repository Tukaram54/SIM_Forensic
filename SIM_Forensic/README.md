# SIM Forensic Suite

SIM Forensic Suite is a lightweight Python toolkit for SIM-related forensic work. It scans exported evidence folders, extracts common artifacts, analyzes the result set, and generates review-friendly reports in JSON, CSV, and HTML.

## What it handles

- Evidence inventory and hashing
- Heuristic extraction from JSON, CSV, XML, SQLite, VCF, and plain text exports
- Artifact types such as contacts, SMS, calls, calendar items, and generic files
- Summary analysis for quick triage
- Report generation for manual review or case handoff

## Install

```bash
python -m pip install -e .
```

## Run

```bash
sim-forensic scan path\to\evidence --output path\to\report-output --case-name "SIM Case 001"
```

The command writes:

- `case_report.json`
- `artifacts.csv`
- `report.html`

## Input expectations

The scanner works best with exported SIM data folders, backups, or parsed extractions. It does not require a specific vendor format. It looks for common field names and structure in the evidence files and falls back to a file inventory when it cannot infer structured artifacts.

## Next steps

This repository is structured so you can extend it with:

- Device-specific parsers
- Chain-of-custody logging
- PDF export
- A GUI or web dashboard
