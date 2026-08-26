"""Self-contained HTML report rendering for migration outcomes."""

from __future__ import annotations

from collections import Counter
from html import escape
from pathlib import Path

from .report import MigrationReport


def render_html(report: MigrationReport) -> str:
    counts = Counter(result.status.value for result in report.results)
    total = len(report.results)
    rows: list[str] = []
    for result in report.results:
        score = "—" if result.match is None else f"{result.match.score:.0%}"
        rows.append(
            "<tr>"
            f"<td><code>{escape(result.annotation_id)}</code></td>"
            f"<td>{escape(result.subtype)}</td>"
            f"<td><span class=\"status status-{escape(result.status.value.casefold())}\">"
            f"{escape(result.status.value)}</span></td>"
            f"<td>{score}</td>"
            f"<td>{len(result.candidates)}</td>"
            f"<td>{escape(result.explanation)}</td>"
            "</tr>"
        )
    body = "".join(rows) or '<tr><td colspan="6">Aucune annotation à afficher.</td></tr>'
    count_text = " · ".join(
        f"{escape(status)} : {count}" for status, count in sorted(counts.items())
    ) or "Aucune annotation"
    annotation_label = "annotation" if total == 1 else "annotations"
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WordPdfSync — rapport de migration</title>
<style>
body {{ font-family: Segoe UI, sans-serif; margin: 2rem; color: #172033; background: #f5f7fb; }}
main {{ max-width: 1200px; margin: auto; background: white; padding: 2rem; border-radius: 12px; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 1.5rem; }}
th, td {{ border-bottom: 1px solid #dde3ee; padding: .7rem; text-align: left; vertical-align: top; }}
th {{ background: #e9eef7; }}
.status {{ border-radius: 999px; padding: .2rem .55rem; font-weight: 600; }}
.status-migrated {{ background: #d9f5e5; color: #136c39; }}
.status-needsreview, .status-orphaned {{ background: #fff0c7; color: #805d00; }}
.status-unsupported, .status-conflict {{ background: #ffe0e0; color: #9c2828; }}
</style>
</head>
<body><main>
<h1>WordPdfSync — rapport de migration</h1>
<p><strong>Statut :</strong> {escape(report.status)} · <strong>Durée :</strong> {report.duration_ms} ms</p>
<p><strong>{total}</strong> {annotation_label} · {count_text}</p>
<table><thead><tr><th>ID</th><th>Type</th><th>État</th><th>Score</th><th>Candidats</th><th>Explication</th></tr></thead>
<tbody>{body}</tbody></table>
</main></body></html>
"""


def write_html(destination: Path, report: MigrationReport) -> Path:
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render_html(report), encoding="utf-8")
    return destination
