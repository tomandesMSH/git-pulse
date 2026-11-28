"""Builds a deterministic multi-author git repo whose metrics are known by hand.

Run directly to create a demo repo:  python tests/fixture_repo.py <target_dir>

Timeline (author-local times):
  1. Alice  Mon 2024-01-01 10:00 +0100  add core.py (60 lines), utils.py (10)
  2. Bob    Sat 2024-01-06 23:30 +0100  add api.py (50), append 10 lines to utils.py
  3. Alice  Thu 2024-02-01 10:15 +0100  rewrite 10 lines of core.py (+10 -10)
  4. Carol  Sat 2024-02-03 02:00 -0500  add docs.md (20)            <- local Sat 02h, UTC 07h
  5. Carol  Sun 2024-02-04 12:00 +0000  add temp.txt (7)
  6. Carol  Mon 2024-02-05 12:00 +0000  delete temp.txt
  7. Bob    Fri 2024-03-01 14:00 +0000  rename api.py -> src/api.py (pure rename)
  8. Alice  Sat 2024-03-02 09:00 +0000  add logo.bin (binary), package-lock.json (1000)
  9. Carol  Tue 2024-03-05 16:00 +0000  [branch feature] add feature.txt (5)
 10. Dave   Wed 2024-03-06 11:00 +0000  merge --no-ff feature           <- ignored (merge)
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

AUTHORS = {
    "Alice": "alice@example.com",
    "Bob": "bob@example.com",
    "Carol": "carol@example.com",
    "Dave": "dave@example.com",
}


def _git(repo: Path, *args: str, author: str | None = None, date: str | None = None) -> None:
    env = dict(os.environ)
    if author:
        env.update(GIT_AUTHOR_NAME=author, GIT_AUTHOR_EMAIL=AUTHORS[author],
                   GIT_COMMITTER_NAME=author, GIT_COMMITTER_EMAIL=AUTHORS[author])
    if date:
        env.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
    subprocess.run(["git", "-C", str(repo), *args], check=True, env=env, capture_output=True)


def _write(repo: Path, rel: str, lines: list[str]) -> None:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(l + "\n" for l in lines), encoding="utf-8", newline="\n")


def _commit(repo: Path, author: str, date: str, msg: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg, author=author, date=date)


def build(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "config", "commit.gpgsign", "false")

    core = [f"core line {i}" for i in range(60)]
    _write(repo, "core.py", core)
    _write(repo, "utils.py", [f"util {i}" for i in range(10)])
    _commit(repo, "Alice", "2024-01-01T10:00:00+01:00", "init core")

    _write(repo, "api.py", [f"api {i}" for i in range(50)])
    _write(repo, "utils.py", [f"util {i}" for i in range(20)])
    _commit(repo, "Bob", "2024-01-06T23:30:00+01:00", "api + utils")

    core[:10] = [f"core v2 line {i}" for i in range(10)]
    _write(repo, "core.py", core)
    _commit(repo, "Alice", "2024-02-01T10:15:00+01:00", "refactor core")

    _write(repo, "docs.md", [f"doc {i}" for i in range(20)])
    _commit(repo, "Carol", "2024-02-03T02:00:00-05:00", "docs")

    _write(repo, "temp.txt", [f"tmp {i}" for i in range(7)])
    _commit(repo, "Carol", "2024-02-04T12:00:00+00:00", "temp")
    (repo / "temp.txt").unlink()
    _commit(repo, "Carol", "2024-02-05T12:00:00+00:00", "rm temp")

    (repo / "src").mkdir()
    _git(repo, "mv", "api.py", "src/api.py")
    _commit(repo, "Bob", "2024-03-01T14:00:00+00:00", "move api")

    (repo / "logo.bin").write_bytes(bytes(range(256)) * 4)
    _write(repo, "package-lock.json", [f'"dep{i}": "1.0.{i}",' for i in range(1000)])
    _commit(repo, "Alice", "2024-03-02T09:00:00+00:00", "assets + lock")

    _git(repo, "checkout", "-q", "-b", "feature")
    _write(repo, "feature.txt", [f"feat {i}" for i in range(5)])
    _commit(repo, "Carol", "2024-03-05T16:00:00+00:00", "feature")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "merge", "-q", "--no-ff", "-m", "Merge feature", "feature",
         author="Dave", date="2024-03-06T11:00:00+00:00")
    return repo


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "demo-repo")
    print(build(target).resolve())
