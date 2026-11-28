"""Metric computation over parsed commits. Pure functions, no I/O."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .gitlog import Commit

DAY = 86_400
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
NIGHT_HOURS = frozenset([22, 23, 0, 1, 2, 3, 4, 5])  # 22:00-05:59 author-local


@dataclass
class Options:
    half_life_days: float = 365.0       # recency decay for ownership weights
    ownership_mode: str = "lines"       # "lines" | "commits"
    silo_threshold: float = 0.90        # top-owner share that marks a knowledge silo
    bus_threshold: float = 0.50         # share of code that k authors must exceed
    top_n: int = 15
    inactive_days: int = 180            # author silent this long before last commit = inactive


@dataclass(slots=True)
class _AuthorOnFile:
    weight: float = 0.0
    commits: int = 0
    churn: int = 0


@dataclass(slots=True)
class _FileState:
    commits: int = 0
    added: int = 0
    deleted: int = 0
    last_ts: int = 0
    authors: dict[str, _AuthorOnFile] = field(default_factory=lambda: defaultdict(_AuthorOnFile))

    @property
    def lines(self) -> int:
        return max(0, self.added - self.deleted)

    def absorb(self, other: "_FileState") -> None:
        """Merge history of a renamed file into its new path."""
        self.commits += other.commits
        self.added += other.added
        self.deleted += other.deleted
        self.last_ts = max(self.last_ts, other.last_ts)
        for name, a in other.authors.items():
            mine = self.authors[name]
            mine.weight += a.weight
            mine.commits += a.commits
            mine.churn += a.churn


def local_time(c: Commit) -> datetime:
    return datetime.fromtimestamp(c.timestamp, timezone(timedelta(minutes=c.tz_offset_minutes)))


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def _fill_months(months: Counter[str]) -> list[tuple[str, int]]:
    """Continuous YYYY-MM series from first to last month, zero-filled."""
    if not months:
        return []
    keys = sorted(months)
    y, m = map(int, keys[0].split("-"))
    end = keys[-1]
    out = []
    while True:
        k = f"{y:04d}-{m:02d}"
        out.append((k, months.get(k, 0)))
        if k >= end:
            return out
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def analyze(commits: list[Commit], head_files: set[str], opts: Options | None = None) -> dict:
    opts = opts or Options()
    if not commits:
        raise ValueError("no commits to analyze")

    ref_ts = max(c.timestamp for c in commits)
    half_life = max(opts.half_life_days, 1e-9) * DAY

    files: dict[str, _FileState] = defaultdict(_FileState)
    authors: dict[str, dict] = {}
    heat = [[0] * 24 for _ in range(7)]
    heat_by_author: dict[str, list[list[int]]] = defaultdict(lambda: [[0] * 24 for _ in range(7)])
    months: Counter[str] = Counter()
    total_added = total_deleted = 0

    for c in commits:
        a = authors.setdefault(c.author, {
            "name": c.author, "email": c.email, "commits": 0, "added": 0, "deleted": 0,
            "first_ts": c.timestamp, "last_ts": c.timestamp, "night": 0, "weekend": 0,
        })
        a["commits"] += 1
        a["last_ts"] = max(a["last_ts"], c.timestamp)
        a["first_ts"] = min(a["first_ts"], c.timestamp)

        lt = local_time(c)
        wd, hr = lt.weekday(), lt.hour
        heat[wd][hr] += 1
        heat_by_author[c.author][wd][hr] += 1
        months[lt.strftime("%Y-%m")] += 1
        if hr in NIGHT_HOURS:
            a["night"] += 1
        if wd >= 5:
            a["weekend"] += 1

        w = 0.5 ** ((ref_ts - c.timestamp) / half_life)
        for ch in c.changes:
            if ch.old_path and ch.old_path != ch.path and ch.old_path in files:
                moved = files.pop(ch.old_path)
                if ch.path in files:
                    files[ch.path].absorb(moved)
                else:
                    files[ch.path] = moved
            f = files[ch.path]
            churn = ch.added + ch.deleted
            f.commits += 1
            f.added += ch.added
            f.deleted += ch.deleted
            f.last_ts = max(f.last_ts, c.timestamp)
            af = f.authors[c.author]
            af.commits += 1
            af.churn += churn
            af.weight += w * (max(1, churn) if opts.ownership_mode == "lines" else 1)
            a["added"] += ch.added
            a["deleted"] += ch.deleted
            total_added += ch.added
            total_deleted += ch.deleted

    # ---- ownership of files that exist at HEAD -------------------------------
    owned_lines: Counter[str] = Counter()
    file_rows: list[dict] = []
    for path, f in files.items():
        if path not in head_files:
            continue
        total_w = sum(x.weight for x in f.authors.values())
        if total_w <= 0:
            continue
        shares = sorted(((n, x.weight / total_w) for n, x in f.authors.items()), key=lambda t: -t[1])
        for name, share in shares:
            owned_lines[name] += f.lines * share
        churn = f.added + f.deleted
        file_rows.append({
            "path": path,
            "lines": f.lines,
            "commits": f.commits,
            "churn": churn,
            "authors": len(f.authors),
            "owner": shares[0][0],
            "owner_share": shares[0][1],
            "shares": [{"name": n, "share": s} for n, s in shares[:5]],
            "last_change": _iso(f.last_ts),
            "score": f.commits * math.log1p(churn),
        })

    total_lines = sum(r["lines"] for r in file_rows)

    # ---- bus factor ----------------------------------------------------------
    ranking = sorted(owned_lines.items(), key=lambda t: -t[1])
    bus_factor, cum, bus_authors = 0, 0.0, []
    if total_lines > 0:
        for name, lines in ranking:
            bus_factor += 1
            cum += lines
            bus_authors.append(name)
            if cum / total_lines > opts.bus_threshold:
                break

    # ---- authors table ---------------------------------------------------------
    inactive_before = ref_ts - opts.inactive_days * DAY
    author_rows = []
    for name, a in authors.items():
        owned = owned_lines.get(name, 0.0)
        author_rows.append({
            "name": name,
            "email": a["email"],
            "commits": a["commits"],
            "added": a["added"],
            "deleted": a["deleted"],
            "owned_lines": round(owned, 1),
            "ownership": owned / total_lines if total_lines else 0.0,
            "first_commit": _iso(a["first_ts"]),
            "last_commit": _iso(a["last_ts"]),
            "active": a["last_ts"] >= inactive_before,
            "night_commits": a["night"],
            "weekend_commits": a["weekend"],
        })
    author_rows.sort(key=lambda r: (-r["ownership"], -r["commits"]))
    active_by_name = {r["name"]: r["active"] for r in author_rows}

    # ---- silos & hotspots ------------------------------------------------------
    silos = [
        {**r, "owner_active": active_by_name.get(r["owner"], False)}
        for r in file_rows
        if r["lines"] > 0 and r["owner_share"] > opts.silo_threshold
    ]
    silos.sort(key=lambda r: (-r["lines"], r["path"]))

    hotspots = sorted(file_rows, key=lambda r: (-r["score"], r["path"]))[: opts.top_n]
    for i, h in enumerate(hotspots, 1):
        h["rank"] = i

    # ---- time insights -----------------------------------------------------------
    n = len(commits)
    hour_totals = [sum(heat[d][h] for d in range(7)) for h in range(24)]
    day_totals = [sum(row) for row in heat]
    night = sum(hour_totals[h] for h in NIGHT_HOURS)
    weekend = day_totals[5] + day_totals[6]
    peak_hour = max(range(24), key=lambda h: (hour_totals[h], -h))
    peak_day = max(range(7), key=lambda d: (day_totals[d], -d))
    peak_cell = max(((d, h) for d in range(7) for h in range(24)), key=lambda t: heat[t[0]][t[1]])

    first_ts = min(c.timestamp for c in commits)
    age_days = (ref_ts - first_ts) / DAY

    return {
        "overview": {
            "commits": n,
            "authors": len(authors),
            "active_authors": sum(1 for r in author_rows if r["active"]),
            "first_commit": _iso(first_ts),
            "last_commit": _iso(ref_ts),
            "age_days": round(age_days, 1),
            "added": total_added,
            "deleted": total_deleted,
            "churn": total_added + total_deleted,
            "files_tracked": len(file_rows),
            "lines_tracked": total_lines,
        },
        "bus_factor": {
            "value": bus_factor,
            "threshold": opts.bus_threshold,
            "authors": bus_authors,
            "covered_share": cum / total_lines if total_lines else 0.0,
            "silo_threshold": opts.silo_threshold,
            "silo_count": len(silos),
            "silo_lines": sum(s["lines"] for s in silos),
        },
        "authors": author_rows,
        "hotspots": hotspots,
        "silos": silos,
        "activity": {
            "weekdays": WEEKDAYS,
            "heatmap": heat,
            # per-author grids for the HTML filter; capped to keep the report small
            "heatmap_by_author": {
                name: heat_by_author[name]
                for name, _ in sorted(((r["name"], r["commits"]) for r in author_rows), key=lambda t: -t[1])[:25]
            },
            "hour_totals": hour_totals,
            "day_totals": day_totals,
            "peak_hour": peak_hour,
            "peak_day": WEEKDAYS[peak_day],
            "peak_slot": {"day": WEEKDAYS[peak_cell[0]], "hour": peak_cell[1],
                          "commits": heat[peak_cell[0]][peak_cell[1]]},
            "night_commits": night,
            "night_share": night / n,
            "weekend_commits": weekend,
            "weekend_share": weekend / n,
            "months": _fill_months(months),
        },
        "options": {
            "half_life_days": opts.half_life_days,
            "ownership_mode": opts.ownership_mode,
        },
    }
