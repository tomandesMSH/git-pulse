"""Fast git history extraction via a single `git log --numstat` subprocess call.

No GitPython: one process, one pass over its stdout. Commits are delimited by
ASCII record separator (0x1E) and header fields by unit separator (0x1F), so
author names or subjects containing tabs/pipes can't break parsing.
"""

from __future__ import annotations

import fnmatch
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

RS = "\x1e"  # record separator: starts every commit header
US = "\x1f"  # unit separator: between header fields

# %aN/%aE honour .mailmap; %at = unix timestamp; %ai ends with the author's UTC offset
LOG_FORMAT = f"{RS}%H{US}%aN{US}%aE{US}%at{US}%ai"

# Windows: never open a console window for git (matters when running console-less)
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_BRACE_RENAME = re.compile(r"^(.*)\{(.*) => (.*)\}(.*)$")


class GitError(RuntimeError):
    pass


@dataclass(slots=True)
class FileChange:
    path: str
    added: int
    deleted: int
    old_path: str | None = None  # set when git detected a rename


@dataclass(slots=True)
class Commit:
    sha: str
    author: str
    email: str
    timestamp: int
    tz_offset_minutes: int
    changes: list[FileChange] = field(default_factory=list)


def _norm(path: str) -> str:
    return re.sub(r"/+", "/", path).strip("/")


def parse_numstat_path(raw: str) -> tuple[str | None, str]:
    """Split numstat path into (old_path, new_path).

    Handles the three forms git prints:
      'a/b.py'                     -> (None, 'a/b.py')
      'old.py => new.py'           -> ('old.py', 'new.py')
      'src/{core => lib}/x.py'     -> ('src/core/x.py', 'src/lib/x.py')
      'src/{ => sub}/x.py'         -> ('src/x.py', 'src/sub/x.py')
    """
    if " => " not in raw:
        return None, raw
    m = _BRACE_RENAME.match(raw)
    if m:
        pre, old, new, post = m.groups()
        return _norm(pre + old + post), _norm(pre + new + post)
    old, new = raw.split(" => ", 1)
    return _norm(old), _norm(new)


def _parse_tz(iso_date: str) -> int:
    """'2024-01-02 13:45:00 +0130' -> 90 (minutes east of UTC)."""
    tz = iso_date.rsplit(" ", 1)[-1]
    if len(tz) != 5 or tz[0] not in "+-":
        return 0
    minutes = int(tz[1:3]) * 60 + int(tz[3:5])
    return -minutes if tz[0] == "-" else minutes


class Excluder:
    """Glob-based path filter. A pattern matches the full path, the basename,
    or any directory prefix (so `vendor/` or `vendor` excludes the whole tree)."""

    def __init__(self, patterns: list[str] | None):
        self.patterns = [p.strip().rstrip("/") for p in (patterns or []) if p.strip()]
        self._cache: dict[str, bool] = {}

    def __call__(self, path: str) -> bool:
        if not self.patterns:
            return False
        hit = self._cache.get(path)
        if hit is None:
            hit = self._match(path)
            self._cache[path] = hit
        return hit

    def _match(self, path: str) -> bool:
        base = path.rsplit("/", 1)[-1]
        parts = path.split("/")
        prefixes = ["/".join(parts[: i + 1]) for i in range(len(parts) - 1)]
        for pat in self.patterns:
            if fnmatch.fnmatchcase(path, pat) or fnmatch.fnmatchcase(base, pat):
                return True
            if any(fnmatch.fnmatchcase(pre, pat) for pre in prefixes):
                return True
        return False


def _run_git(repo: Path, *args: str) -> str:
    cmd = ["git", "-C", str(repo), "-c", "core.quotepath=false", *args]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=False, stdin=subprocess.DEVNULL,
                              creationflags=NO_WINDOW)
    except FileNotFoundError as exc:  # git not installed
        raise GitError("git executable not found on PATH") from exc
    if proc.returncode != 0:
        msg = proc.stderr.decode("utf-8", "replace").strip()
        raise GitError(msg or f"git {' '.join(args)} failed")
    return proc.stdout.decode("utf-8", "replace")


def ensure_repo(repo: Path) -> Path:
    top = _run_git(repo, "rev-parse", "--show-toplevel").strip()
    return Path(top)


def read_commits(repo: Path, rev: str = "HEAD", exclude: Excluder | None = None) -> list[Commit]:
    """Return non-merge commits reachable from `rev`, oldest first.

    Binary files (numstat '-\t-') and excluded paths are dropped. Commits that end
    up with no remaining changes are still kept: they count toward activity.
    """
    exclude = exclude or Excluder(None)
    out = _run_git(
        repo, "log", rev, "--no-merges", "--reverse", "--numstat", "-M",
        "--no-color", f"--format={LOG_FORMAT}",
    )
    commits: list[Commit] = []
    for block in out.split(RS):
        if not block:
            continue
        header, _, body = block.partition("\n")
        fields = header.split(US)
        if len(fields) != 5:
            continue
        sha, name, email, ts, iso = fields
        commit = Commit(sha, name.strip() or email, email.lower(), int(ts), _parse_tz(iso))
        for line in body.splitlines():
            if not line:
                continue
            parts = line.split("\t", 2)
            if len(parts) != 3:
                continue
            a, d, raw_path = parts
            if a == "-" or d == "-":  # binary
                continue
            old, new = parse_numstat_path(raw_path)
            if exclude(new):
                continue
            commit.changes.append(FileChange(new, int(a), int(d), old))
        commits.append(commit)
    return commits


def read_head_files(repo: Path, rev: str = "HEAD") -> set[str]:
    out = _run_git(repo, "ls-tree", "-r", "--name-only", rev)
    return {line for line in out.splitlines() if line}
