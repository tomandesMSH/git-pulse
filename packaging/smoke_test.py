"""Smoke-test the built dist/git-pulse.exe against the fixture repo (used by CI).

  python packaging/smoke_test.py [path/to/git-pulse.exe]
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from fixture_repo import build  # noqa: E402


def main() -> int:
    exe = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "git-pulse.exe"
    if not exe.exists():
        raise SystemExit(f"not found: {exe}")
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        repo = build(tmp / "demo")
        version = subprocess.run([str(exe), "--version"], capture_output=True, text=True, check=True).stdout.strip()
        print("version:", version)
        subprocess.run([str(exe), str(repo), "-e", "package-lock.json", "--half-life", "1e9", "-q",
                        "--json", str(tmp / "r.json"), "--html", str(tmp / "r.html")], check=True, cwd=tmp)
        data = json.loads((tmp / "r.json").read_text(encoding="utf-8"))
        html = (tmp / "r.html").read_text(encoding="utf-8")
        checks = {
            "bus factor 2": data["bus_factor"]["value"] == 2,
            "155 lines at HEAD": data["overview"]["lines_tracked"] == 155,
            "4 knowledge silos": data["bus_factor"]["silo_count"] == 4,
            "Chart.js embedded": "Chart.js v4.4.4" in html,
            "no CDN in report": "cdn.jsdelivr.net" not in html and "cdn.tailwindcss.com" not in html,
        }
    for name, ok in checks.items():
        print(("PASS " if ok else "FAIL ") + name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
