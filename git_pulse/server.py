"""`git-pulse serve`: a small local web UI on top of the same pipeline.

Stdlib only (http.server). Binds to 127.0.0.1 and rejects requests whose Host
header isn't localhost, so other websites can't reach it via DNS rebinding.

Routes:
  GET /                 repo picker (templates/app.html.j2)
  GET /api/repos        JSON list of git repos found under the scan roots
  GET /report?repo=...  analyze the repo and return the HTML report
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .analysis import Options
from .cache import CACHE_NAME
from .gitlog import NO_WINDOW, GitError
from .pipeline import EmptyHistory, RunConfig, run
from .render_html import env, render_report

SCAN_DEPTH = 2
SKIP_DIRS = {"node_modules", "vendor", "venv", ".venv", "__pycache__", "dist", "build", "target"}
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}


# ---- repo discovery ----------------------------------------------------------------

def discover_repos(roots: list[Path], depth: int = SCAN_DEPTH) -> list[Path]:
    """Folders under `roots` (up to `depth` levels) that contain a .git entry.
    Doesn't descend into a repo once found."""
    found: dict[str, Path] = {}

    def visit(d: Path, level: int) -> None:
        if (d / ".git").exists():
            found.setdefault(os.path.normcase(str(d)), d)
            return
        if level >= depth:
            return
        try:
            entries = list(os.scandir(d))
        except OSError:
            return
        for e in entries:
            if e.name.startswith(".") or e.name in SKIP_DIRS:
                continue
            try:
                if e.is_dir(follow_symlinks=False):
                    visit(Path(e.path), level + 1)
            except OSError:
                continue

    for r in roots:
        r = r.resolve()
        if r.is_dir():
            visit(r, 0)
    return sorted(found.values(), key=lambda p: p.name.lower())


def _git_out(repo: Path, *args: str) -> str | None:
    try:
        p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, timeout=10,
                           stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.decode("utf-8", "replace").strip() if p.returncode == 0 else None


def repo_info(repo: Path) -> dict:
    last = _git_out(repo, "log", "-1", "--format=%cs")
    count = _git_out(repo, "rev-list", "--count", "--no-merges", "HEAD")
    git_dir = repo / ".git"
    return {
        "name": repo.name,
        "path": str(repo),
        "last_commit": last or None,
        "commits": int(count) if count and count.isdigit() else 0,
        "cached": git_dir.is_dir() and (git_dir / CACHE_NAME).exists(),
    }


def list_repos(roots: list[Path]) -> list[dict]:
    repos = discover_repos(roots)
    with ThreadPoolExecutor(max_workers=8) as pool:
        infos = list(pool.map(repo_info, repos))
    # empty repos (no commits) can't be analyzed; most recently active first
    infos = [i for i in infos if i["commits"] > 0]
    infos.sort(key=lambda i: (i["last_commit"] or "", i["name"].lower()), reverse=True)
    return infos


# ---- HTTP ------------------------------------------------------------------------------

class PulseServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, addr, roots: list[Path], quiet: bool = False):
        super().__init__(addr, Handler)
        self.roots = [r.resolve() for r in roots]
        self.quiet = quiet


class BadRequest(ValueError):
    pass


def _param(q: dict, name: str, default: str = "") -> str:
    return (q.get(name) or [default])[0].strip()


def config_from_query(q: dict) -> RunConfig:
    repo = _param(q, "repo")
    if not repo:
        raise BadRequest("Missing ?repo= parameter.")
    try:
        half_life = float(_param(q, "half_life", "365"))
        top = int(_param(q, "top", "15"))
        silo = float(_param(q, "silo", "0.9"))
    except ValueError as exc:
        raise BadRequest(f"Invalid number: {exc}") from None
    ownership = _param(q, "ownership", "lines")
    if ownership not in ("lines", "commits"):
        raise BadRequest("ownership must be 'lines' or 'commits'.")
    if half_life <= 0 or not 1 <= top <= 500 or not 0 < silo < 1:
        raise BadRequest("half_life must be > 0, top 1-500, silo between 0 and 1.")
    return RunConfig(
        repo=Path(repo),
        rev=_param(q, "rev", "HEAD") or "HEAD",
        exclude=[_param(q, "exclude")] if _param(q, "exclude") else [],
        options=Options(half_life_days=half_life, ownership_mode=ownership, top_n=top, silo_threshold=silo),
        merge_authors=_param(q, "merge_authors", "1") != "0",
    )


class Handler(BaseHTTPRequestHandler):
    server: PulseServer
    server_version = f"git-pulse/{__version__}"

    def log_message(self, fmt, *args):  # quiet default access log
        pass

    def _host_ok(self) -> bool:
        host = self.headers.get("Host", "")
        name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
        return name in LOCAL_HOSTS

    def _send(self, status: int, body: str | bytes, ctype: str = "text/html; charset=utf-8") -> None:
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _error_page(self, status: int, title: str, detail: str) -> None:
        body = env().get_template("error.html.j2").render(title=title, detail=detail)
        self._send(status, body)

    def do_GET(self) -> None:  # noqa: N802 (stdlib naming)
        if not self._host_ok():
            self._send(HTTPStatus.FORBIDDEN, "Forbidden host", "text/plain; charset=utf-8")
            return
        url = urlsplit(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == "/":
                page = env().get_template("app.html.j2").render(
                    roots=[str(r) for r in self.server.roots], version=__version__)
                self._send(HTTPStatus.OK, page)
            elif url.path == "/api/repos":
                payload = {"roots": [str(r) for r in self.server.roots], "repos": list_repos(self.server.roots)}
                self._send(HTTPStatus.OK, json.dumps(payload), "application/json; charset=utf-8")
            elif url.path == "/report":
                self._report(q)
            elif url.path == "/favicon.ico":
                self._send(HTTPStatus.NO_CONTENT, b"", "image/x-icon")
            else:
                self._error_page(HTTPStatus.NOT_FOUND, "Not found", url.path)
        except BrokenPipeError:
            pass

    def _report(self, q: dict) -> None:
        t0 = time.perf_counter()
        try:
            cfg = config_from_query(q)
            report = run(cfg)
        except BadRequest as exc:
            self._error_page(HTTPStatus.BAD_REQUEST, "Bad request", str(exc))
            return
        except GitError as exc:
            self._error_page(HTTPStatus.BAD_REQUEST, "Not a git repository?", str(exc))
            return
        except EmptyHistory as exc:
            self._error_page(HTTPStatus.BAD_REQUEST, "Nothing to analyze", str(exc))
            return
        self._send(HTTPStatus.OK, render_report(report, served=True))
        if not self.server.quiet:
            m = report["meta"]
            print(f"  analyzed {m['repo']}: {report['overview']['commits']:,} commits "
                  f"in {time.perf_counter() - t0:.2f}s (cache: {m['cache']})", file=sys.stderr)


def make_server(roots: list[Path], port: int = 8765, quiet: bool = False) -> PulseServer:
    try:
        return PulseServer(("127.0.0.1", port), roots, quiet)
    except OSError:
        return PulseServer(("127.0.0.1", 0), roots, quiet)  # port busy: let the OS pick


def serve(roots: list[Path], port: int = 8765, open_browser: bool = True) -> int:
    srv = make_server(roots, port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"git-pulse UI running at {url}", file=sys.stderr)
    print("  scanning: " + ", ".join(str(r) for r in srv.roots), file=sys.stderr)
    print("  press Ctrl+C to stop", file=sys.stderr)
    if open_browser:
        threading.Timer(0.3, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped", file=sys.stderr)
    finally:
        srv.server_close()
    return 0
