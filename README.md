# git-pulse: Git Repo Visualizer & Bus Factor Analyzer

**English** · [Čeština](README.cs.md)

[![tests](https://github.com/tomandesMSH/git-pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/tomandesMSH/git-pulse/actions/workflows/ci.yml)
[![latest release](https://img.shields.io/github/v/release/tomandesMSH/git-pulse)](https://github.com/tomandesMSH/git-pulse/releases/latest)

`git-pulse` analyzes any local Git repository and shows **who really owns the code**, **where the technical-debt risk is** and **when the team works**. It prints a colored summary in the terminal and writes a self-contained interactive HTML report.

- **Fast:** one `git log --numstat` call via `subprocess`, no GitPython. Repeated runs use an incremental cache.
- **Minimal dependencies:** `rich` and `jinja2`.
- **Three ways to use it:** command line, a local web GUI, and a small desktop launcher.
- **Python 3.11+**, or a standalone Windows `.exe` that needs no Python.

## Getting started

### Fastest: the standalone `git-pulse.exe` (Windows)

`git-pulse.exe` is the whole tool in one file (about 15 MB). You don't need Python, only **Git** ([git-scm.com](https://git-scm.com/downloads)).

1. Open **[Releases](https://github.com/tomandesMSH/git-pulse/releases/latest)**, download `git-pulse-<version>-windows-x64.zip` and unzip it anywhere, for example to your desktop.
2. **Double-click `git-pulse.exe`** to open the launcher window (see option A below): pick a repository and the report opens in your browser.
3. From a terminal it works like a normal command:

```powershell
.\git-pulse.exe C:\path\to\repo          # terminal summary + git-pulse-report.html
.\git-pulse.exe serve C:\Users\me\repos  # web GUI over a folder of repositories
.\git-pulse.exe launcher                 # launcher window
.\git-pulse.exe --help
```

To run `git-pulse` from any terminal, put `git-pulse.exe` in a folder that is on your `PATH`.

Startup takes about a second, because the exe unpacks itself to a temporary folder on every start. The exe is not code-signed, so Windows SmartScreen may say *Windows protected your PC*. Click *More info* → *Run anyway*.

The release also contains a Python wheel: `pip install git_pulse-<version>-py3-none-any.whl` installs the `git-pulse` and `git-pulse-launcher` commands on any OS.

### From source

**1. Requirements.** [Python 3.11+](https://www.python.org/downloads/) (on Windows, tick **"Add python.exe to PATH"** in the installer) and [Git](https://git-scm.com/downloads). Check with:

```powershell
python --version     # must be 3.11 or newer
git --version
```

**2. Get the code.**

```powershell
git clone https://github.com/tomandesMSH/git-pulse.git
cd git-pulse
```

Or download the ZIP from GitHub (*Code* → *Download ZIP*) and unzip it.

**3. Run it.** Pick one of three ways. On Windows the `.bat` files set up a `.venv` with all dependencies on first run (about half a minute); later starts are instant.

#### A) Launcher window for a single repository (easiest)

1. Double-click **`git-pulse-launcher.bat`**.
2. The *git-pulse* window opens. Click **Browse…** and pick the repository folder you want to analyze, or paste its path into *Repository folder* and press **Enter**.
3. Wait a few seconds. The report opens in your browser.

The launcher remembers recent repositories: next time, just double-click one in the *Recent* list. Put files that shouldn't count into *Exclude* (for example `package-lock.json, *.min.js`). **Reports folder** opens the folder where reports are saved (`%LOCALAPPDATA%\git-pulse\reports`).

#### B) Web GUI with all your repositories

1. Double-click **`git-pulse-gui.bat`**.
2. A console window opens, and your browser shows every repository in the folder that contains the project (for example `Documents\repos`).
3. Click a repository to see its report. **← All repositories** takes you back.
4. When you're done, close the console window. That stops the server.

To scan a different folder, run it from a terminal with a path: `git-pulse-gui.bat D:\work`.

#### C) Terminal (any OS)

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e .     # Linux/macOS: .venv/bin/python

git-pulse /path/to/repo      # with the venv activated
git-pulse serve
git-pulse launcher
```

**4. Desktop shortcut (Windows).** Right-click `git-pulse-launcher.bat` → *Show more options* → *Send to* → *Desktop (create shortcut)*.

### Troubleshooting

| Problem | Fix |
|---|---|
| A `.bat` says *Python 3.11+ was not found on PATH* | Install Python with "Add python.exe to PATH", or add it via *Modify* in the installer. Then run the `.bat` again. |
| The launcher window doesn't open | Delete the project's `.venv` folder and run the `.bat` again. It rebuilds the environment from scratch. |
| *Not a git repository* | The chosen folder isn't a Git repository (it has no `.git`). Pick the project's root folder. |
| PowerShell refuses `Activate.ps1` | Use the full path `.\.venv\Scripts\git-pulse.exe`, or start it through a `.bat`. |
| Port 8765 is in use | Nothing to do: the server picks a free port and opens the right address. |
| The first analysis of a big repo takes a few seconds | That's expected: Git has to compute every diff. Later runs load from the cache in `.git/git-pulse-cache.json` and take a fraction of a second. |
| The report is too big to email | Generate it with `--cdn`: Chart.js is then loaded from the internet and the file is about 200 kB smaller. |

## Web GUI

```bash
git-pulse serve                          # scans the current folder and its parent
git-pulse serve ~/code ~/work --port 9000
```

Starts a local server on `http://127.0.0.1:8765` and opens your browser. The GUI has:

- a **list of repositories** found in the given folders (up to 2 levels deep, skipping `node_modules`, `vendor` and the like), sorted by latest activity, with search, commit counts and a `cached` badge,
- **open any path** typed in by hand,
- **analysis settings** (exclude, branch, half-life, ownership basis), remembered by the browser,
- the **report**, same as the HTML file, plus an "All repositories" bar and a "Re-analyze" button.

The server uses only the standard library (`http.server`), listens on `127.0.0.1` only and rejects requests with a foreign `Host` header, so other websites can't reach it even via DNS rebinding. If the port is taken, it picks a free one. Stop it with `Ctrl+C`.

## Command line

```bash
git-pulse ~/code/my-project
python -m git_pulse ~/code/my-project                        # same, without the entry point

git-pulse . -e package-lock.json -e "*.min.js,vendor/"       # ignore files (globs, repeatable or comma-separated)
git-pulse . --html out/report.html                           # custom report path (default: git-pulse-report.html)
git-pulse . --no-html --json -                               # raw metrics as JSON on stdout
git-pulse . --rev release/2.0 --top 25 --half-life 180
```

| Option | Default | Meaning |
|---|---|---|
| `repo` | `.` | path to the repository (a subfolder works too) |
| `--rev` | `HEAD` | branch or revision to analyze |
| `-e, --exclude GLOB` | | paths to ignore; matches the full path, the file name, or a directory (`vendor/`) |
| `--html [PATH]` / `--no-html` | `git-pulse-report.html` | HTML report |
| `--json PATH` | | export the metrics (`-` = stdout) |
| `--cdn` | | load Chart.js from a CDN instead of embedding it (smaller file, needs internet) |
| `--top N` | 15 | number of hotspots |
| `--half-life DAYS` | 365 | half-life of the recency weighting for ownership |
| `--ownership lines\|commits` | `lines` | ownership basis: weighted changed lines, or weighted commit count |
| `--silo-threshold` | 0.90 | one author's share above which a file counts as a knowledge silo |
| `--no-merge-authors` | | don't merge author aliases |
| `--no-cache` | | don't read or write `.git/git-pulse-cache.json` |
| `-q, --quiet` | | no terminal output |

Other subcommands: `git-pulse serve` (web GUI) and `git-pulse launcher` (desktop window).

## How the metrics work

**Data.** `git log <rev> --no-merges --reverse --numstat -M`, with `0x1E`/`0x1F` separators. Merge commits are skipped, binary files (`-  -` in numstat) are ignored, and renames (`a => b`, `src/{a => b}/x`) are followed, so a file's history survives a move. Authors respect `.mailmap`, and obvious aliases are merged as well: the same email, the same normalized name, or a name matching the login in a GitHub noreply email (`Taylor Otwell` = `taylorotwell`).

**Overview.** Commit count, authors (active = committed in the last 180 days of history), age, churn (lines added and deleted), files and lines at HEAD.

**File ownership.** For every file that exists at HEAD, each author gets a weight

```
weight = Σ  2^(-(t_latest_commit − t_commit) / half_life) × max(1, added + deleted)
```

and their ownership is their share of the total weight, so recent work counts more. A file's line count is the net `added − deleted` from history, so the working tree never has to be read. Deleting someone else's code also counts toward the deleter's ownership.

**Bus factor.** Each author "owns" `Σ file_lines × share_of_file`. The bus factor is the smallest number of authors (sorted by ownership) who together own **more than 50%** of the lines. Rating: 1 = critical, 2 = high risk, 3–4 = moderate, 5+ = healthy.

**Knowledge silos.** Files that one author owns **more than 90%** of, flagged when that owner is no longer active. An inactive owner is the highest risk.

**Hotspots.** `score = commits × ln(1 + churn)`, top 15 existing files.

**Activity.** A 7×24 matrix (Mon–Sun × 0–23 h) in the **author's local time** (from the time zone in each commit). The report shows the most productive hour, the busiest day, night code (22:00–05:59) and weekend code.

## Outputs

**Terminal** (`rich`): overview, a bus factor panel with a warning, an ownership table, top hotspots, knowledge silos, and a bar chart of activity per weekday with an hourly sparkline.

**HTML** (one file, dark UI, Chart.js and styles embedded, data as JSON):
- KPI cards and a semicircle bus factor gauge,
- an ownership doughnut and a commits-per-author bar chart (each author keeps one color across charts),
- an interactive 7×24 heatmap with tooltips and a per-author filter that recomputes the stats,
- commits per month,
- searchable, sortable tables of hotspots, knowledge silos (with an "owner inactive" filter) and authors.

The report is self-contained and works offline (about 500 kB). With `--cdn`, Chart.js is loaded from jsDelivr and the file is about 200 kB smaller.

## Performance

The first run takes about as long as `git log --numstat` itself. Git computing the diffs is the expensive part; parsing in Python takes tens of milliseconds. The result is cached in `.git/git-pulse-cache.json` (outside the working tree), and later runs only ask Git for new commits (`old_tip..new_tip`). If history is rewritten (rebase/reset), the cache rebuilds itself. Changing `--exclude` doesn't invalidate it, because filters are applied after loading.

Measured on a clone of `laravel/laravel` (5,591 non-merge commits, 15 years of history):

| | time |
|---|---|
| first run (git log ≈ 2.3 s) | ~2.9 s |
| repeated run (cache hit) | **~0.3 s** analysis, ~0.7 s including Python startup |

## Development

```bash
pip install -e ".[dev]"      # includes pytest
pytest -q
```

`tests/fixture_repo.py` builds a deterministic repository with 4 authors (time zones, weekend and night work, a rename, a binary file, a lockfile, a deleted file, a merge commit), and the tests check every metric against hand-computed values. You can build the demo repository yourself:

```bash
python tests/fixture_repo.py demo-repo
git-pulse demo-repo -e package-lock.json
```

CI runs the tests on Windows, Linux and macOS for every push and pull request.

### Building and releasing

`python packaging/build.py` (or double-click `build-exe.bat` on Windows) builds into `dist/`: the wheel, `git-pulse.exe`, `git-pulse-<version>-windows-x64.zip` and `SHA256SUMS.txt`. The exe can only be built on Windows.

To publish a release, bump the version in `pyproject.toml` and `git_pulse/__init__.py`, then push a matching tag:

```bash
git tag v0.2.0
git push origin v0.2.0
```

The release workflow runs the tests, builds everything on Windows and publishes a GitHub release with the zip, the wheel and checksums. It refuses to run if the tag doesn't match the package version.

## Project structure

```
git_pulse/
  gitlog.py          # subprocess + git log --numstat parser, Excluder
  cache.py           # incremental cache in .git/
  identity.py        # author alias merging
  analysis.py        # all metrics (pure functions)
  render_terminal.py # rich output
  render_html.py     # jinja2 → single-file HTML
  pipeline.py        # repo → report (shared by CLI and GUIs)
  server.py          # git-pulse serve (web GUI)
  launcher.py        # desktop launcher (Tkinter)
  entry.py           # git-pulse.exe entry (double-click = launcher, otherwise CLI)
  templates/         # report, GUI and error pages, plus _utilities.css
  static/            # embedded Chart.js (MIT)
  cli.py, __main__.py
tests/
packaging/build.py           # builds wheel, exe, zip and SHA256SUMS (locally and in CI)
packaging/git_pulse_exe.py   # PyInstaller entry script
build-exe.bat                # runs packaging/build.py in .venv
.github/workflows/           # CI tests and automatic release on tag push
```

## License

MIT, see [LICENSE](LICENSE). The HTML report embeds [Chart.js](https://www.chartjs.org/) (MIT, see `git_pulse/static/chart.js-LICENSE.md`).
