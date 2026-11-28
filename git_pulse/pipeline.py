"""Repo path in, report dict out. Shared by the CLI and the web UI."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__
from .analysis import Options, analyze
from .cache import load_commits
from .gitlog import Excluder, ensure_repo, read_head_files
from .identity import merge_identities


class EmptyHistory(Exception):
    pass


@dataclass
class RunConfig:
    repo: Path
    rev: str = "HEAD"
    exclude: list[str] = field(default_factory=list)  # globs; comma-separated chunks allowed
    options: Options = field(default_factory=Options)
    use_cache: bool = True
    merge_authors: bool = True


def run(cfg: RunConfig) -> dict:
    """Analyze a repo. Raises GitError (not a repo, bad rev) or EmptyHistory."""
    patterns = [p for chunk in cfg.exclude for p in chunk.split(",")]
    excluder = Excluder(patterns)

    t0 = time.perf_counter()
    root = ensure_repo(Path(cfg.repo).resolve())
    commits, cache_status = load_commits(root, cfg.rev, excluder, use_cache=cfg.use_cache)
    head = {f for f in read_head_files(root, cfg.rev) if not excluder(f)}
    if not commits:
        raise EmptyHistory(f"{root} has no non-merge commits")
    t_git = time.perf_counter() - t0
    merged = merge_identities(commits) if cfg.merge_authors else {}

    report = analyze(commits, head, cfg.options)
    report["meta"] = {
        "repo": root.name, "path": str(root), "rev": cfg.rev, "exclude": excluder.patterns,
        "version": __version__, "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "elapsed_s": round(time.perf_counter() - t0, 3), "git_s": round(t_git, 3),
        "cache": cache_status, "merged_authors": merged,
    }
    return report
