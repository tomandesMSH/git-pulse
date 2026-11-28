"""Single-file HTML report. Self-contained by default: the stylesheet and Chart.js
are embedded, so the report works offline. `cdn=True` loads Chart.js from jsDelivr
instead, making the file ~200 kB smaller."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

MAX_SILO_ROWS = 2000  # keep huge repos' reports snappy
PKG_DIR = Path(__file__).resolve().parent  # works installed and inside the PyInstaller exe


@lru_cache(maxsize=1)
def env() -> Environment:
    return Environment(loader=FileSystemLoader(PKG_DIR / "templates"),
                       autoescape=select_autoescape(["html", "j2"]))


@lru_cache(maxsize=1)
def chart_js() -> Markup:
    """Vendored Chart.js (MIT, see static/chart.js-LICENSE.md), safe to inline in <script>."""
    src = (PKG_DIR / "static" / "chart.umd.min.js").read_text(encoding="utf-8")
    return Markup(src.replace("</script", "<\\/script"))


def render_report(report: dict, served: bool = False, cdn: bool = False) -> str:
    """`served=True` adds the web UI's navigation bar (link back to the repo list)."""
    data = dict(report)
    data["silos"] = report["silos"][:MAX_SILO_ROWS]
    data["silos_truncated"] = len(report["silos"]) > MAX_SILO_ROWS
    return env().get_template("report.html.j2").render(
        data=data, meta=report["meta"], o=report["overview"], served=served,
        cdn=cdn, chart_js=None if cdn else chart_js())


def write_report(report: dict, out: Path, cdn: bool = False) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_report(report, cdn=cdn), encoding="utf-8")
    return out
