"""Rich-based terminal summary."""

from __future__ import annotations

from rich import box
from rich.columns import Columns
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

SPARK = " ▁▂▃▄▅▆▇█"


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def _num(n: float) -> str:
    return f"{n:,.0f}".replace(",", " ")


def _bus_style(bf: int) -> tuple[str, str]:
    if bf <= 1:
        return "bold white on red", "CRITICAL"
    if bf == 2:
        return "bold black on yellow", "HIGH RISK"
    if bf <= 4:
        return "bold black on dark_orange", "MODERATE"
    return "bold white on green4", "HEALTHY"


def _overview(r: dict) -> Panel:
    o = r["overview"]
    t = Table.grid(padding=(0, 2))
    t.add_column(style="grey62")
    t.add_column(style="bold")
    t.add_row("Commits (no merges)", _num(o["commits"]))
    t.add_row("Authors", f"{o['authors']}  [grey62]({o['active_authors']} active)[/]")
    t.add_row("History", f"{o['first_commit']} → {o['last_commit']}")
    years = o["age_days"] / 365.25
    t.add_row("Age", f"{_num(o['age_days'])} days" + (f"  [grey62]({years:.1f} y)[/]" if years >= 1 else ""))
    t.add_row("Churn", f"[green]+{_num(o['added'])}[/]  [red]-{_num(o['deleted'])}[/]")
    t.add_row("Files / lines at HEAD", f"{_num(o['files_tracked'])} / {_num(o['lines_tracked'])}")
    return Panel(t, title="[bold]Overview", border_style="cyan", box=box.ROUNDED)


def _bus(r: dict) -> Panel:
    b = r["bus_factor"]
    style, label = _bus_style(b["value"])
    lines = [
        Text.assemble(("  BUS FACTOR ", "bold"), (f" {b['value']} ", style), "  ", (label, style.split(" on ")[-1])),
        Text(""),
        Text(f"{', '.join(b['authors']) or 'none'}", style="bold"),
        Text(f"together own {_pct(b['covered_share'])} of the code (> {_pct(b['threshold'])})", style="grey62"),
        Text(""),
        Text.assemble(
            ("Knowledge silos: ", "grey62"),
            (f"{b['silo_count']} files", "bold yellow" if b["silo_count"] else "bold green"),
            (f"  ({_num(b['silo_lines'])} lines owned > {_pct(b['silo_threshold'])} by one author)", "grey62"),
        ),
    ]
    if b["value"] <= 2:
        lines += [Text(""), Text("⚠  Losing these people would leave most of the code without an owner.",
                                 style="bold red")]
    return Panel(Group(*lines), title="[bold]Bus Factor", border_style="red" if b["value"] <= 2 else "green",
                 box=box.ROUNDED)


def _authors(r: dict, limit: int = 10) -> Table:
    t = Table(title="Code ownership by author", box=box.SIMPLE_HEAVY, title_style="bold", expand=False)
    t.add_column("Author")
    t.add_column("Owned", justify="right")
    t.add_column("", min_width=20)
    t.add_column("Commits", justify="right")
    t.add_column("+/-", justify="right")
    t.add_column("Last commit")
    for a in r["authors"][:limit]:
        bar = "█" * max(0, round(a["ownership"] * 20))
        name = a["name"] if a["active"] else f"{a['name']} [grey50](inactive)[/]"
        t.add_row(name, _pct(a["ownership"]), f"[cyan]{bar}[/]", _num(a["commits"]),
                  f"[green]+{_num(a['added'])}[/] [red]-{_num(a['deleted'])}[/]", a["last_commit"])
    rest = len(r["authors"]) - limit
    if rest > 0:
        t.caption = f"… and {rest} more authors"
    return t


def _hotspots(r: dict) -> Table:
    t = Table(title=f"Top {len(r['hotspots'])} code hotspots  [grey62](score = commits × ln(1 + churn))[/]",
              box=box.SIMPLE_HEAVY, title_style="bold", expand=True)
    t.add_column("#", justify="right", style="grey62")
    t.add_column("File", overflow="fold", ratio=3)
    t.add_column("Score", justify="right", style="bold magenta")
    t.add_column("Commits", justify="right")
    t.add_column("Churn", justify="right")
    t.add_column("Lines", justify="right")
    t.add_column("Authors", justify="right")
    t.add_column("Top owner", ratio=1, min_width=16, no_wrap=True, overflow="ellipsis")
    t.add_column("Own", justify="right")
    for h in r["hotspots"]:
        own_style = "red" if h["owner_share"] > 0.9 else ""
        t.add_row(str(h["rank"]), h["path"], f"{h['score']:.1f}", _num(h["commits"]), _num(h["churn"]),
                  _num(h["lines"]), str(h["authors"]),
                  h["owner"], Text(_pct(h["owner_share"]), style=own_style))
    return t


def _silos(r: dict, limit: int = 10) -> Table | Text:
    silos = r["silos"]
    if not silos:
        return Text("No knowledge silos found.", style="green")
    t = Table(title=f"Knowledge silos  [grey62](top {min(limit, len(silos))} of {len(silos)} by size)[/]",
              box=box.SIMPLE_HEAVY, title_style="bold yellow", expand=True)
    t.add_column("File", overflow="fold", ratio=3)
    t.add_column("Lines", justify="right")
    t.add_column("Owner", ratio=1, no_wrap=True, overflow="ellipsis")
    t.add_column("Share", justify="right")
    t.add_column("Status")
    for s in silos[:limit]:
        status = "[green]active[/]" if s["owner_active"] else "[bold red]owner inactive[/]"
        t.add_row(s["path"], _num(s["lines"]), s["owner"], _pct(s["owner_share"]), status)
    return t


def _activity(r: dict) -> Panel:
    act = r["activity"]
    days, totals = act["weekdays"], act["day_totals"]
    peak = max(totals) or 1
    width = 36
    rows = []
    for i, (d, n) in enumerate(zip(days, totals)):
        bar = "█" * round(n / peak * width)
        color = "magenta" if i >= 5 else "cyan"
        rows.append(Text.assemble((f"{d} ", "bold"), (bar.ljust(width), color), f" {_num(n)}"))

    hours = act["hour_totals"]
    hpeak = max(hours) or 1
    spark = "".join(SPARK[round(v / hpeak * (len(SPARK) - 1))] for v in hours)
    rows += [
        Text(""),
        Text.assemble(("Hours ", "bold"), (spark, "cyan")),
        Text("      0     6     12    18   23", style="grey50"),
        Text(""),
        Text.assemble(("Most productive hour: ", "grey62"), (f"{act['peak_hour']:02d}:00–{act['peak_hour']:02d}:59", "bold"),
                      ("   busiest day: ", "grey62"), (act["peak_day"], "bold")),
        Text.assemble(("Night code (22–06): ", "grey62"), (f"{_pct(act['night_share'])}", "bold"),
                      (f" ({_num(act['night_commits'])} commits)", "grey62")),
        Text.assemble(("Weekend code:       ", "grey62"), (f"{_pct(act['weekend_share'])}", "bold"),
                      (f" ({_num(act['weekend_commits'])} commits)", "grey62")),
    ]
    return Panel(Group(*rows), title="[bold]Activity by weekday (author local time)", border_style="cyan",
                 box=box.ROUNDED)


def render(report: dict, repo_name: str, console: Console | None = None, silo_limit: int = 10) -> None:
    console = console or Console()
    console.print()
    console.rule(f"[bold cyan]git-pulse[/] · {repo_name}")
    console.print(Columns([_overview(report), _bus(report)], equal=False, expand=False))
    console.print(_authors(report))
    console.print(_hotspots(report))
    console.print(_silos(report, silo_limit))
    console.print(_activity(report))
