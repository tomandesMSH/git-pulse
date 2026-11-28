"""Incremental history cache stored inside the repo's .git directory.

`git log --numstat` is dominated by git computing diffs (~2 s for ~6k commits).
The cache stores unfiltered parsed commits keyed by the tip SHA; on the next run
only `old_tip..new_tip` is diffed, so re-runs take a fraction of a second.
Excludes are applied after loading, so changing --exclude never invalidates it.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from .gitlog import Commit, Excluder, FileChange, _run_git, GitError, read_commits

CACHE_VERSION = 1
CACHE_NAME = "git-pulse-cache.json"


def _cache_path(repo: Path) -> Path:
    git_dir = Path(_run_git(repo, "rev-parse", "--absolute-git-dir").strip())
    return git_dir / CACHE_NAME


def _encode(c: Commit) -> list:
    return [c.sha, c.author, c.email, c.timestamp, c.tz_offset_minutes,
            [[ch.path, ch.added, ch.deleted, ch.old_path] for ch in c.changes]]


def _decode(row: list) -> Commit:
    sha, author, email, ts, tz, changes = row
    return Commit(sha, author, email, ts, tz, [FileChange(p, a, d, o) for p, a, d, o in changes])


def _is_ancestor(repo: Path, old: str, new: str) -> bool:
    try:
        _run_git(repo, "merge-base", "--is-ancestor", old, new)
        return True
    except GitError:
        return False


def apply_exclude(commits: list[Commit], exclude: Excluder) -> list[Commit]:
    if not exclude.patterns:
        return commits
    return [Commit(c.sha, c.author, c.email, c.timestamp, c.tz_offset_minutes,
                   [ch for ch in c.changes if not exclude(ch.path)]) for c in commits]


def load_commits(repo: Path, rev: str, exclude: Excluder, use_cache: bool = True) -> tuple[list[Commit], str]:
    """Return (commits oldest-first, cache status: 'off' | 'hit' | 'incremental' | 'miss')."""
    if not use_cache:
        return read_commits(repo, rev, exclude), "off"

    tip = _run_git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}").strip()
    path = _cache_path(repo)
    cached: list[Commit] | None = None
    cached_tip = None
    try:
        blob = json.loads(path.read_text(encoding="utf-8"))
        if blob.get("version") == CACHE_VERSION:
            cached_tip = blob["tip"]
            cached = [_decode(r) for r in blob["commits"]]
    except (OSError, ValueError, KeyError, TypeError):
        cached = None

    if cached is not None and cached_tip == tip:
        return apply_exclude(cached, exclude), "hit"

    if cached is not None and cached_tip and _is_ancestor(repo, cached_tip, tip):
        commits = cached + read_commits(repo, f"{cached_tip}..{tip}")
        status = "incremental"
    else:
        commits = read_commits(repo, tip)
        status = "miss"

    # write-then-rename so a concurrent reader never sees a half-written file
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps({"version": CACHE_VERSION, "tip": tip,
                                   "commits": [_encode(c) for c in commits]}, separators=(",", ":")),
                       encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)  # read-only repo or file locked: just skip caching
    return apply_exclude(commits, exclude), status
