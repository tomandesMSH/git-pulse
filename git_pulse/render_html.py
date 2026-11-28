"""Single-file HTML report (Tailwind CDN + Chart.js CDN, data embedded as JSON)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

MAX_SILO_ROWS = 2000  # keep huge repos' reports snappy


@lru_cache(maxsize=1)
def env() -> Environment:
    # FileSystemLoader next to this module works both installed and inside the PyInstaller exe
    templates = Path(__file__).resolve().parent / "templates"
    return Environment(loader=FileSystemLoader(templates), autoescape=select_autoescape(["html", "j2"]))


def render_report(report: dict, served: bool = False) -> str:
    """`served=True` adds the web UI's navigation bar (link back to the repo list)."""
    data = dict(report)
    data["silos"] = report["silos"][:MAX_SILO_ROWS]
    data["silos_truncated"] = len(report["silos"]) > MAX_SILO_ROWS
    return env().get_template("report.html.j2").render(
        data=data, meta=report["meta"], o=report["overview"], served=served)


def write_report(report: dict, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_report(report), encoding="utf-8")
    return out
