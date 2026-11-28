"""Heuristic author de-duplication (applied after .mailmap, which git already honours).

Two (name, email) identities are merged when they share
  * the same email, or
  * the same normalized name ("Dries Vints" == "driesvints"), or
  * a normalized name equal to the other's email local part / GitHub noreply login
    ("Taylor Otwell" <-> taylorotwell@gmail.com <-> 123+taylorotwell@users.noreply.github.com).
Email local parts alone never merge two people (too many "info@", "dev@" ...).
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from .gitlog import Commit

MIN_TOKEN = 4  # shorter tokens ("dev", "me") are too ambiguous to merge on


def _tok(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _email_tok(email: str) -> str:
    local = email.split("@", 1)[0]
    if email.endswith("@users.noreply.github.com"):
        local = local.split("+", 1)[-1]
    return _tok(local)


def merge_identities(commits: list[Commit]) -> dict[str, str]:
    """Rewrite commit.author in place to a canonical name. Returns {old name: canonical}."""
    ids = Counter((c.author, c.email) for c in commits)
    keys = list(ids)
    parent = list(range(len(keys)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    by_email: dict[str, int] = {}
    by_name: dict[str, int] = {}
    by_etok: dict[str, list[int]] = defaultdict(list)
    for i, (name, email) in enumerate(keys):
        if email:
            if email in by_email:
                union(by_email[email], i)
            else:
                by_email[email] = i
        nt = _tok(name)
        if len(nt) >= MIN_TOKEN:
            if nt in by_name:
                union(by_name[nt], i)
            else:
                by_name[nt] = i
        et = _email_tok(email)
        if len(et) >= MIN_TOKEN:
            by_etok[et].append(i)
    for tok, members in by_etok.items():
        if tok in by_name:
            for i in members:
                union(by_name[tok], i)

    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(len(keys)):
        groups[find(i)].append(i)

    canonical: dict[tuple[str, str], str] = {}
    renames: dict[str, str] = {}
    for members in groups.values():
        name_counts: Counter[str] = Counter()
        for i in members:
            name_counts[keys[i][0]] += ids[keys[i]]
        # prefer a real "First Last" name over a login, then the most used one
        best = max(name_counts, key=lambda n: (" " in n.strip(), name_counts[n], n))
        for i in members:
            canonical[keys[i]] = best
            if keys[i][0] != best:
                renames[keys[i][0]] = best

    for c in commits:
        c.author = canonical[(c.author, c.email)]
    return renames
