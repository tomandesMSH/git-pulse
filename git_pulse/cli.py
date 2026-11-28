"""Command-line entry point: `git-pulse <repo>` or `python -m git_pulse <repo>`."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from rich.console import Console

from . import __version__
from .analysis import Options, analyze
from .cache import load_commits
from .identity import merge_identities
from .gitlog import Excluder, GitError, ensure_repo, read_head_files

DEFAULT_REPORT = "git-pulse-report.html"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="git-pulse",
        description="Git Repo Visualizer & Bus Factor Analyzer.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("repo", nargs="?", default=".", help="path to a local git repository")
    p.add_argument("--rev", default="HEAD", help="revision/branch to analyze")
    p.add_argument("-e", "--exclude", action="append", default=[], metavar="GLOB",
                   help="glob to ignore (repeatable or comma-separated), e.g. 'package-lock.json,*.min.js,vendor/'")
    p.add_argument("--html", nargs="?", const=DEFAULT_REPORT, default=DEFAULT_REPORT, metavar="PATH",
                   help="where to write the HTML report")
    p.add_argument("--no-html", action="store_true", help="skip the HTML report")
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


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    console = Console(stderr=args.json == "-")

    patterns = [pat for chunk in args.exclude for pat in chunk.split(",")]
    excluder = Excluder(patterns)

    t0 = time.perf_counter()
    try:
        root = ensure_repo(Path(args.repo).resolve())
        commits, cache_status = load_commits(root, args.rev, excluder, use_cache=not args.no_cache)
        head = {f for f in read_head_files(root, args.rev) if not excluder(f)}
    except GitError as exc:
        console.print(f"[bold red]error:[/] {exc}")
        return 2
    if not commits:
        console.print("[yellow]No non-merge commits found.[/]")
        return 1
    t_git = time.perf_counter() - t0
    merged = {} if args.no_merge_authors else merge_identities(commits)

    opts = Options(half_life_days=args.half_life, ownership_mode=args.ownership,
                   silo_threshold=args.silo_threshold, top_n=args.top)
    report = analyze(commits, head, opts)
    elapsed = time.perf_counter() - t0
    report["meta"] = {
        "repo": root.name, "path": str(root), "rev": args.rev, "exclude": excluder.patterns,
        "version": __version__, "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "elapsed_s": round(elapsed, 3), "git_s": round(t_git, 3), "cache": cache_status,
        "merged_authors": merged,
    }

    if not args.quiet:
        from .render_terminal import render
        render(report, root.name, console)

    if args.json:
        payload = json.dumps(report, indent=2, ensure_ascii=False)
        if args.json == "-":
            sys.stdout.write(payload + "\n")
        else:
            Path(args.json).write_text(payload, encoding="utf-8")
            console.print(f"[grey62]JSON written to[/] {Path(args.json).resolve()}")

    if not args.no_html:
        from .render_html import write_report
        out = write_report(report, Path(args.html))
        console.print(f"[bold green]HTML report:[/] {out.resolve()}")

    console.print(f"[grey50]Analyzed {len(commits):,} commits in {elapsed:.2f}s "
                  f"(history {t_git:.2f}s, cache: {cache_status}).[/]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
