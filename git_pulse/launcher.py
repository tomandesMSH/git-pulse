"""Small desktop launcher (Tkinter, stdlib): pick a repo folder, get its report.

  python -m git_pulse.launcher        (pythonw for no console window)

* "Create report" analyzes the chosen repo, writes the HTML report to
  %LOCALAPPDATA%/git-pulse/reports/ (~/.cache/git-pulse/reports elsewhere)
  and opens it in the default browser.
* "Browse folder in web GUI" starts `git-pulse serve` for a folder of repos
  inside this process; closing the launcher stops it.
Recent repos and the exclude list are remembered between runs.
"""

from __future__ import annotations

import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, ttk

from . import __version__
from .gitlog import GitError
from .pipeline import EmptyHistory, RunConfig, run
from .render_html import write_report

DEFAULT_EXCLUDE = "package-lock.json, yarn.lock, pnpm-lock.yaml, composer.lock, *.min.js"
MAX_RECENT = 12


def data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") if sys.platform == "win32" else None
    return Path(base) / "git-pulse" if base else Path.home() / ".cache" / "git-pulse"


def _safe_name(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in name) or "repo"


def generate_report(repo: Path, exclude: str, out_dir: Path | None = None) -> tuple[Path, dict]:
    """Analyze `repo` and write its HTML report. Raises GitError / EmptyHistory."""
    report = run(RunConfig(repo=repo, exclude=[exclude] if exclude.strip() else []))
    out_dir = out_dir or data_dir() / "reports"
    out = write_report(report, out_dir / f"{_safe_name(report['meta']['repo'])}-report.html")
    return out, report


class Settings:
    def __init__(self, path: Path):
        self.path = path
        self.recent: list[str] = []
        self.exclude = DEFAULT_EXCLUDE
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.recent = [r for r in raw.get("recent", []) if isinstance(r, str)][:MAX_RECENT]
            self.exclude = raw.get("exclude", DEFAULT_EXCLUDE)
        except (OSError, ValueError, AttributeError):
            pass

    def remember(self, repo: str) -> None:
        self.recent = [repo] + [r for r in self.recent if os.path.normcase(r) != os.path.normcase(repo)]
        self.recent = self.recent[:MAX_RECENT]

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"recent": self.recent, "exclude": self.exclude}, indent=2),
                                 encoding="utf-8")
        except OSError:
            pass


class Launcher:
    def __init__(self, root: tk.Tk, settings: Settings):
        self.root = root
        self.settings = settings
        self.results: queue.Queue = queue.Queue()
        self.servers: dict[str, tuple[object, str]] = {}
        self.busy = False

        root.title("git-pulse")
        root.minsize(560, 420)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        frm = ttk.Frame(root, padding=16)
        frm.grid(sticky="nsew")
        frm.columnconfigure(0, weight=1)
        frm.rowconfigure(4, weight=1)

        head = ttk.Frame(frm)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ttk.Label(head, text="git-pulse", font=("Segoe UI", 16, "bold")).pack(side="left")
        ttk.Label(head, text=f"v{__version__}", foreground="#777").pack(side="left", padx=8, pady=(6, 0))

        ttk.Label(frm, text="Repository folder").grid(row=1, column=0, columnspan=2, sticky="w")
        self.repo_var = tk.StringVar(value=settings.recent[0] if settings.recent else "")
        self.repo_entry = ttk.Entry(frm, textvariable=self.repo_var)
        self.repo_entry.grid(row=2, column=0, sticky="ew", pady=(2, 10))
        ttk.Button(frm, text="Browse…", command=self.pick_repo).grid(row=2, column=1, padx=(8, 0), pady=(2, 10))

        ttk.Label(frm, text="Recent (double-click to open)").grid(row=3, column=0, columnspan=2, sticky="w")
        lst_frame = ttk.Frame(frm)
        lst_frame.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=(2, 10))
        lst_frame.columnconfigure(0, weight=1)
        lst_frame.rowconfigure(0, weight=1)
        self.recent_list = tk.Listbox(lst_frame, height=6, activestyle="none", exportselection=False,
                                      font=("Consolas", 9))
        self.recent_list.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(lst_frame, orient="vertical", command=self.recent_list.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.recent_list.configure(yscrollcommand=sb.set)
        self.recent_list.bind("<<ListboxSelect>>", self._on_select)
        self.recent_list.bind("<Double-Button-1>", lambda e: self.create_report())
        self._fill_recent()

        ttk.Label(frm, text="Exclude (globs, comma-separated)").grid(row=5, column=0, columnspan=2, sticky="w")
        self.exclude_var = tk.StringVar(value=settings.exclude)
        ttk.Entry(frm, textvariable=self.exclude_var).grid(row=6, column=0, columnspan=2, sticky="ew", pady=(2, 12))

        btns = ttk.Frame(frm)
        btns.grid(row=7, column=0, columnspan=2, sticky="ew")
        self.create_btn = ttk.Button(btns, text="Create report", command=self.create_report)
        self.create_btn.pack(side="left")
        ttk.Button(btns, text="Browse folder in web GUI…", command=self.open_web_gui).pack(side="left", padx=8)
        ttk.Button(btns, text="Reports folder", command=self.open_reports_dir).pack(side="right")

        self.progress = ttk.Progressbar(frm, mode="indeterminate")
        self.status = tk.StringVar(value="Pick a repository and press Create report (or Enter).")
        ttk.Label(frm, textvariable=self.status, foreground="#555", wraplength=520, justify="left").grid(
            row=9, column=0, columnspan=2, sticky="w", pady=(10, 0))

        root.bind("<Return>", lambda e: self.create_report())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.repo_entry.focus_set()
        root.after(100, self._poll)

    # ---- actions ------------------------------------------------------------------
    def _fill_recent(self) -> None:
        self.recent_list.delete(0, "end")
        for r in self.settings.recent:
            self.recent_list.insert("end", r)

    def _on_select(self, _event=None) -> None:
        sel = self.recent_list.curselection()
        if sel:
            self.repo_var.set(self.recent_list.get(sel[0]))

    def _initial_dir(self) -> str:
        cur = self.repo_var.get().strip()
        if cur and Path(cur).exists():
            return str(Path(cur).parent)
        guess = Path.home() / "Documents" / "repos"
        return str(guess if guess.is_dir() else Path.home())

    def pick_repo(self) -> None:
        d = filedialog.askdirectory(parent=self.root, title="Choose a git repository", initialdir=self._initial_dir())
        if d:
            self.repo_var.set(str(Path(d)))
            self.create_report()

    def create_report(self) -> None:
        if self.busy:
            return
        repo = self.repo_var.get().strip().strip('"')
        if not repo:
            self.status.set("Choose a repository folder first.")
            return
        if not Path(repo).is_dir():
            self.status.set(f"Folder not found: {repo}")
            return
        exclude = self.exclude_var.get()
        self.busy = True
        self.create_btn.state(["disabled"])
        self.progress.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.progress.start(12)
        self.status.set(f"Analyzing {Path(repo).name}… (first run of a big repo takes a few seconds)")

        def work():
            t0 = time.perf_counter()
            try:
                out, report = generate_report(Path(repo), exclude)
                self.results.put(("ok", repo, out, report, time.perf_counter() - t0))
            except (GitError, EmptyHistory) as exc:
                self.results.put(("error", repo, str(exc)))
            except Exception as exc:  # surface anything unexpected instead of hanging the UI
                self.results.put(("error", repo, f"{type(exc).__name__}: {exc}"))

        threading.Thread(target=work, daemon=True).start()

    def _poll(self) -> None:
        try:
            while True:
                self._finish(self.results.get_nowait())
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _finish(self, result: tuple) -> None:
        self.busy = False
        self.create_btn.state(["!disabled"])
        self.progress.stop()
        self.progress.grid_remove()
        if result[0] == "error":
            _, repo, msg = result
            self.status.set(f"Could not analyze {repo}:\n{msg}")
            return
        _, repo, out, report, secs = result
        self.settings.remember(report["meta"]["path"])
        self.settings.exclude = self.exclude_var.get()
        self.settings.save()
        self._fill_recent()
        bf = report["bus_factor"]["value"]
        self.status.set(f"{report['meta']['repo']}: {report['overview']['commits']:,} commits, bus factor {bf}, "
                        f"done in {secs:.1f}s. Report opened in your browser.")
        webbrowser.open(out.resolve().as_uri())

    def open_web_gui(self) -> None:
        cur = self.repo_var.get().strip()
        initial = str(Path(cur).parent) if cur and Path(cur).exists() else self._initial_dir()
        d = filedialog.askdirectory(parent=self.root, title="Folder that contains your repositories",
                                    initialdir=initial)
        if not d:
            return
        from .server import make_server
        key = os.path.normcase(str(Path(d).resolve()))
        if key not in self.servers:
            srv = make_server([Path(d)], port=8765, quiet=True)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.servers[key] = (srv, f"http://127.0.0.1:{srv.server_address[1]}/")
        url = self.servers[key][1]
        self.status.set(f"Web GUI for {d} running at {url} (stops when you close this window).")
        webbrowser.open(url)

    def open_reports_dir(self) -> None:
        d = data_dir() / "reports"
        d.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(d)  # noqa: S606 (opens Explorer)
        else:
            webbrowser.open(d.as_uri())

    def close(self) -> None:
        self.settings.exclude = self.exclude_var.get()
        self.settings.save()
        for srv, _ in self.servers.values():
            srv.shutdown()
            srv.server_close()
        self.root.destroy()


def create_root(attempts: int = 4) -> tk.Tk:
    """tk.Tk() with a few retries. On Windows, Tcl's startup occasionally fails to read
    its own init scripts ("Can't find a usable init.tcl", "couldn't read file
    auto.tcl") and succeeds on the next try. Seen intermittently on Python 3.13."""
    for attempt in range(1, attempts + 1):
        try:
            return tk.Tk()
        except tk.TclError:
            if attempt == attempts:
                raise
            time.sleep(0.2 * attempt)
    raise AssertionError("unreachable")


def main() -> int:
    if sys.platform == "win32":  # crisp text on high-DPI screens
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = create_root()
    try:
        ttk.Style(root).theme_use("vista" if sys.platform == "win32" else "clam")
    except tk.TclError:
        pass
    Launcher(root, Settings(data_dir() / "launcher.json"))
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
