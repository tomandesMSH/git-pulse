"""Single-file HTML report (Tailwind CDN + Chart.js CDN, data embedded as JSON)."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

MAX_SILO_ROWS = 2000  # keep huge repos' reports snappy


def write_report(report: dict, out: Path) -> Path:
    env = Environment(loader=PackageLoader("git_pulse", "templates"), autoescape=select_autoescape(["html", "j2"]))
    data = dict(report)
    data["silos"] = report["silos"][:MAX_SILO_ROWS]
    data["silos_truncated"] = len(report["silos"]) > MAX_SILO_ROWS
    html = env.get_template("report.html.j2").render(data=data, meta=report["meta"], o=report["overview"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
