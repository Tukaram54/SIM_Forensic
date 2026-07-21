from __future__ import annotations

import csv
import json
from html import escape
from pathlib import Path

from .analyzer import analyze_case
from .models import CaseResult


def generate_reports(case: CaseResult, output_dir: Path) -> dict[str, Path]:
    analyzed = analyze_case(case)
    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / "case_report.json"
    csv_path = output_dir / "artifacts.csv"
    html_path = output_dir / "report.html"

    json_path.write_text(json.dumps(analyzed.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    _write_csv(analyzed, csv_path)
    html_path.write_text(_render_html(analyzed), encoding="utf-8")

    return {"json": json_path, "csv": csv_path, "html": html_path}


def _write_csv(case: CaseResult, csv_path: Path) -> None:
    fieldnames = ["artifact_type", "title", "timestamp", "source_format", "source_path", "content", "attributes"]
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for artifact in case.artifacts:
            writer.writerow(
                {
                    "artifact_type": artifact.artifact_type.value,
                    "title": artifact.title,
                    "timestamp": artifact.timestamp or "",
                    "source_format": artifact.source_format,
                    "source_path": artifact.source_path,
                    "content": artifact.content or "",
                    "attributes": json.dumps(artifact.attributes, ensure_ascii=False),
                }
            )


def _render_html(case: CaseResult) -> str:
    summary = case.summary
    artifact_rows = "\n".join(
        "<tr>"
        f"<td>{escape(artifact.artifact_type.value)}</td>"
        f"<td>{escape(artifact.title)}</td>"
        f"<td>{escape(artifact.timestamp or '')}</td>"
        f"<td>{escape(artifact.source_format)}</td>"
        f"<td>{escape(artifact.source_path)}</td>"
        f"<td>{escape(artifact.content or '')}</td>"
        "</tr>"
        for artifact in case.artifacts
    ) or "<tr><td colspan='6'>No artifacts extracted.</td></tr>"

    inventory_rows = "\n".join(
        "<tr>"
        f"<td>{escape(entry.path)}</td>"
        f"<td>{entry.size_bytes}</td>"
        f"<td>{escape(entry.detected_format)}</td>"
        f"<td>{escape(entry.sha256)}</td>"
        "</tr>"
        for entry in case.inventory
    ) or "<tr><td colspan='4'>No evidence files found.</td></tr>"

    type_cards = "".join(
        f"<div class='card'><strong>{escape(name)}</strong><span>{count}</span></div>"
        for name, count in sorted(summary.get("artifact_types", {}).items())
    ) or "<div class='card'><strong>Artifacts</strong><span>0</span></div>"

    return f"""<!doctype html>
<html lang='en'>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <title>{escape(case.case_name)} - SIM Forensic Report</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f4f1ea;
      --panel: #ffffff;
      --ink: #17202a;
      --muted: #5a6572;
      --accent: #0f766e;
      --accent-soft: #d9f2ef;
      --line: #d9ddd7;
      --shadow: 0 18px 40px rgba(23, 32, 42, 0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, Segoe UI, Arial, sans-serif;
      background: radial-gradient(circle at top left, #fff7e8, transparent 30%), linear-gradient(180deg, #f7f5ef, #eef2f4 70%);
      color: var(--ink);
    }}
    header {{ padding: 48px 24px 20px; max-width: 1280px; margin: 0 auto; }}
    h1 {{ margin: 0 0 10px; font-size: clamp(2rem, 4vw, 3.5rem); }}
    .subtitle {{ color: var(--muted); max-width: 70ch; line-height: 1.5; }}
    main {{ max-width: 1280px; margin: 0 auto; padding: 0 24px 48px; }}
    .grid {{ display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); margin: 24px 0; }}
    .card {{ background: var(--panel); border: 1px solid var(--line); border-radius: 18px; padding: 18px; box-shadow: var(--shadow); }}
    .card strong {{ display: block; font-size: 0.9rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }}
    .card span {{ display: block; font-size: 2rem; font-weight: 700; margin-top: 6px; color: var(--accent); }}
    section {{ background: rgba(255, 255, 255, 0.82); backdrop-filter: blur(8px); border: 1px solid var(--line); border-radius: 24px; padding: 20px; box-shadow: var(--shadow); margin-bottom: 22px; }}
    h2 {{ margin-top: 0; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }}
    th {{ font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }}
    .muted {{ color: var(--muted); }}
    .two-col {{ display: grid; grid-template-columns: 1.2fr 0.8fr; gap: 16px; }}
    @media (max-width: 900px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <header>
    <h1>{escape(case.case_name)}</h1>
    <p class='subtitle'>SIM forensic extraction and analysis report for {escape(case.source_root)}.</p>
  </header>
  <main>
    <div class='grid'>
      <div class='card'><strong>Evidence files</strong><span>{summary.get('file_count', 0)}</span></div>
      <div class='card'><strong>Artifacts</strong><span>{summary.get('artifact_count', 0)}</span></div>
      <div class='card'><strong>Total bytes</strong><span>{summary.get('total_bytes', 0)}</span></div>
      <div class='card'><strong>Formats</strong><span>{len(summary.get('format_counts', {}))}</span></div>
    </div>

    <section>
      <h2>Artifact Breakdown</h2>
      <div class='grid'>
        {type_cards}
      </div>
    </section>

    <section class='two-col'>
      <div>
        <h2>Artifacts</h2>
        <table>
          <thead>
            <tr><th>Type</th><th>Title</th><th>Timestamp</th><th>Format</th><th>Source</th><th>Content</th></tr>
          </thead>
          <tbody>
            {artifact_rows}
          </tbody>
        </table>
      </div>
      <div>
        <h2>Evidence Inventory</h2>
        <table>
          <thead>
            <tr><th>Path</th><th>Size</th><th>Format</th><th>SHA-256</th></tr>
          </thead>
          <tbody>
            {inventory_rows}
          </tbody>
        </table>
      </div>
    </section>
  </main>
</body>
</html>
"""
