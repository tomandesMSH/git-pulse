"""Command-line entry point.

  git-pulse <repo> [options]     analyze one repo (terminal + HTML report)
  git-pulse serve [options]      local web UI: pick a repo, see its report
  git-pulse launcher             small desktop window: pick a repo folder, get its report
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console

from . import __version__
from .analysis import Options
from .gitlog import GitError
from .pipeline import EmptyHistory, RunConfig, run

DEFAULT_REPORT = "git-pulse-report.html"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="git-pulse",
        description="Git Repo Visualizer & Bus Factor Analyzer. "
                    "Run `git-pulse serve` for the web UI or `git-pulse launcher` for the desktop window.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("repo", nargs="?", default=".", help="path to a local git repository")
    p.add_argument("--rev", default="HEAD", help="revision/branch to analyze")
    p.add_argument("-e", "--exclude", action="append", default=[], metavar="GLOB",
                   help="glob to ignore (repeatable or comma-separated), e.g. 'package-lock.json,*.min.js,vendor/'")
    p.add_argument("--html", nargs="?", const=DEFAULT_REPORT, default=DEFAULT_REPORT, metavar="PATH",
                   help="where to write the HTML report")
    p.add_argument("--no-html", action="store_true", help="skip the HTML report")
    p.add_argument("--cdn", action="store_true",
                   help="load Chart.js from a CDN instead of embedding it (report ~200 kB smaller, needs internet)")
    p.add_argument("--json", metavar="PATH", help="also dump raw metrics as JSON ('-' for stdout)")
    p.add_argument("--top", type=int, default=15, help="number of hotspots")
    p.add_argument("--half-life", type=float, default=365.0, metavar="DAYS",
                   help="recency half-life for ownership weights (a commit this old counts half)")
    p.add_argument("--ownership", choices=["lines", "commits"], default="lines",
                   help="ownership basis: weighted changed lines or weighted commit count")
    p.add_argument("--silo-threshold", type=float, default=0.90, help="owner share that marks a knowledge silo")
    p.add_argument("--no-merge-authors", action="store_true",
                   help="don't merge author aliases (same email / name matching a login); .mailmap still applies")
    p.add_argument("--no-cache", action="store_true",
                   help="don't read/write the incremental history cache in .git/git-pulse-cache.json")
    p.add_argument("--quiet", "-q", action="store_true", help="no terminal summary")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def build_serve_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="git-pulse serve",
        description="Local web UI: lists git repos under the given folders and shows their reports.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("roots", nargs="*", metavar="FOLDER",
                   help="folders to scan for repos (default: current folder and its parent)")
    p.add_argument("--port", type=int, default=8765, help="port on 127.0.0.1 (falls back to a free one if busy)")
    p.add_argument("--no-browser", action="store_true", help="don't open the browser automatically")
    return p


def serve_main(argv: list[str]) -> int:
    args = build_serve_parser().parse_args(argv)
    from .server import serve
    roots = [Path(r) for r in args.roots] or [Path.cwd(), Path.cwd().parent]
    return serve(roots, port=args.port, open_browser=not args.no_browser)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "serve" and not Path("serve").is_dir():
        return serve_main(argv[1:])
    if argv and argv[0] == "launcher" and not Path("launcher").is_dir():
        from .launcher import main as launcher_main
        return launcher_main()

    args = build_parser().parse_args(argv)
    console = Console(stderr=args.json == "-")

    opts = Options(half_life_days=args.half_life, ownership_mode=args.ownership,
                   silo_threshold=args.silo_threshold, top_n=args.top)
    cfg = RunConfig(Path(args.repo), args.rev, args.exclude, opts,
                    use_cache=not args.no_cache, merge_authors=not args.no_merge_authors)
    try:
        report = run(cfg)
    except GitError as exc:
        console.print(f"[bold red]error:[/] {exc}")
        return 2
    except EmptyHistory:
        console.print("[yellow]No non-merge commits found.[/]")
        return 1
    meta = report["meta"]

    if not args.quiet:
        from .render_terminal import render
        render(report, meta["repo"], console)

    if args.json:
        payload = json.dumps(report, indent=2, ensure_ascii=False)
        if args.json == "-":
            sys.stdout.write(payload + "\n")
        else:
            Path(args.json).write_text(payload, encoding="utf-8")
            console.print(f"[grey62]JSON written to[/] {Path(args.json).resolve()}")

    if not args.no_html:
        from .render_html import write_report
        out = write_report(report, Path(args.html), cdn=args.cdn)
        console.print(f"[bold green]HTML report:[/] {out.resolve()}")

    console.print(f"[grey50]Analyzed {report['overview']['commits']:,} commits in {meta['elapsed_s']:.2f}s "
                  f"(history {meta['git_s']:.2f}s, cache: {meta['cache']}).[/]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
