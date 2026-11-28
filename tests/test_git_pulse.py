import json
import math
import tempfile
import unittest
from pathlib import Path

from git_pulse.analysis import Options, analyze
from git_pulse.cli import main
from git_pulse.gitlog import Excluder, parse_numstat_path, read_commits, read_head_files

from fixture_repo import build

EXCL = ["package-lock.json"]
NO_DECAY = Options(half_life_days=1e9)  # weights ~= 1, so shares equal raw line ratios


class ParsingTests(unittest.TestCase):
    def test_rename_paths(self):
        self.assertEqual(parse_numstat_path("a/b.py"), (None, "a/b.py"))
        self.assertEqual(parse_numstat_path("old.py => new.py"), ("old.py", "new.py"))
        self.assertEqual(parse_numstat_path("src/{core => lib}/x.py"), ("src/core/x.py", "src/lib/x.py"))
        self.assertEqual(parse_numstat_path("src/{ => sub}/x.py"), ("src/x.py", "src/sub/x.py"))
        self.assertEqual(parse_numstat_path("{a => }/x.py"), ("a/x.py", "x.py"))

    def test_excluder(self):
        ex = Excluder(["package-lock.json", "*.min.js", "vendor/"])
        self.assertTrue(ex("package-lock.json"))
        self.assertTrue(ex("web/package-lock.json"))
        self.assertTrue(ex("static/app.min.js"))
        self.assertTrue(ex("vendor/lib/a.py"))
        self.assertFalse(ex("src/vendor.py"))
        self.assertFalse(ex("app.js"))


class IdentityTests(unittest.TestCase):
    def test_merges_aliases_but_not_generic_locals(self):
        from git_pulse.gitlog import Commit
        from git_pulse.identity import merge_identities

        raw = [
            ("Taylor Otwell", "taylorotwell@gmail.com"), ("Taylor Otwell", "taylor@laravel.com"),
            ("taylorotwell", "463230+taylorotwell@users.noreply.github.com"),
            ("Dries Vints", "dries@vints.io"), ("driesvints", "driesvints@users.noreply.github.com"),
            ("Ann", "info@a.com"), ("Bob", "info@b.com"),            # same local part, different people
            ("bot", "ci@x.com"), ("bot", "ci@x.com"),
        ]
        commits = [Commit(str(i), n, e, 0, 0) for i, (n, e) in enumerate(raw)]
        merge_identities(commits)
        names = [c.author for c in commits]
        self.assertEqual(names[:3], ["Taylor Otwell"] * 3)
        self.assertEqual(names[3:5], ["Dries Vints"] * 2)
        self.assertEqual(names[5:7], ["Ann", "Bob"])


class RepoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.repo = build(Path(cls._tmp.name) / "repo")
        ex = Excluder(EXCL)
        cls.commits = read_commits(cls.repo, exclude=ex)
        cls.head = {f for f in read_head_files(cls.repo) if not ex(f)}
        cls.r = analyze(cls.commits, cls.head, NO_DECAY)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def files(self):
        return {f["path"]: f for f in self.r["hotspots"]}  # top 15 > all 5 files here

    def test_overview(self):
        o = self.r["overview"]
        self.assertEqual(o["commits"], 9)                    # merge commit excluded
        self.assertEqual(o["authors"], 3)                    # Dave only merged -> not an author
        self.assertEqual(o["first_commit"], "2024-01-01")
        self.assertEqual(o["last_commit"], "2024-03-05")
        # core 60+10, utils 10+10, api 50, docs 20, temp 7, feature 5   (lock excluded, bin skipped)
        self.assertEqual(o["added"], 60 + 10 + 10 + 10 + 50 + 20 + 7 + 5)
        self.assertEqual(o["deleted"], 10 + 7)
        self.assertEqual(o["files_tracked"], 5)
        self.assertEqual(o["lines_tracked"], 60 + 20 + 50 + 20 + 5)

    def test_binary_and_exclude_and_deleted(self):
        paths = set(self.files())
        self.assertNotIn("logo.bin", paths)
        self.assertNotIn("package-lock.json", paths)
        self.assertNotIn("temp.txt", paths)
        self.assertIn("src/api.py", paths)                   # rename followed
        self.assertNotIn("api.py", paths)

    def test_rename_keeps_history(self):
        api = self.files()["src/api.py"]
        self.assertEqual(api["commits"], 2)
        self.assertEqual(api["lines"], 50)
        self.assertEqual(api["owner"], "Bob")

    def test_ownership_and_bus_factor(self):
        a = {x["name"]: x for x in self.r["authors"]}
        total = 155
        self.assertAlmostEqual(a["Alice"]["ownership"], 70 / total, places=6)   # core 60 + half utils 10
        self.assertAlmostEqual(a["Bob"]["ownership"], 60 / total, places=6)     # api 50 + half utils 10
        self.assertAlmostEqual(a["Carol"]["ownership"], 25 / total, places=6)   # docs 20 + feature 5
        bf = self.r["bus_factor"]
        self.assertEqual(bf["value"], 2)
        self.assertEqual(bf["authors"], ["Alice", "Bob"])
        self.assertAlmostEqual(bf["covered_share"], 130 / total, places=6)

    def test_knowledge_silos(self):
        silos = {s["path"]: s["owner"] for s in self.r["silos"]}
        self.assertEqual(silos, {"core.py": "Alice", "src/api.py": "Bob", "docs.md": "Carol", "feature.txt": "Carol"})
        self.assertEqual(self.r["bus_factor"]["silo_lines"], 60 + 50 + 20 + 5)
        self.assertNotIn("utils.py", silos)
        self.assertAlmostEqual(self.files()["utils.py"]["owner_share"], 0.5)

    def test_hotspot_scores(self):
        hs = self.r["hotspots"]
        self.assertEqual(hs[0]["path"], "core.py")
        self.assertAlmostEqual(hs[0]["score"], 2 * math.log1p(80))
        self.assertEqual([h["rank"] for h in hs], list(range(1, len(hs) + 1)))
        self.assertEqual([h["path"] for h in hs[:3]], ["core.py", "src/api.py", "utils.py"])

    def test_heatmap_uses_author_local_time(self):
        act = self.r["activity"]
        heat = act["heatmap"]
        self.assertEqual(sum(map(sum, heat)), 9)
        self.assertEqual(heat[5][2], 1)     # Carol Sat 02:00 -0500 (would be 07:00 in UTC)
        self.assertEqual(heat[5][23], 1)    # Bob Sat 23:30 +0100
        self.assertEqual(heat[0][10], 1)    # Alice Mon 10:00
        # night (22-06): Bob 23:30, Carol 02:00 ; weekend: Sat 23:30, Sat 02:00, Sun 12:00, Sat 09:00
        self.assertEqual(act["night_commits"], 2)
        self.assertEqual(act["weekend_commits"], 4)
        self.assertEqual(act["peak_hour"], 10)     # 10h and 12h both have 2 commits; ties go to the earlier hour
        self.assertEqual(act["peak_day"], "Sat")   # 3 Saturday commits
        self.assertEqual(act["months"], [("2024-01", 2), ("2024-02", 4), ("2024-03", 3)])

    def test_recency_weighting(self):
        # Alice and Bob each changed 10 lines of utils.py; Bob 5d 13.5h later
        # (09:00Z on Jan 1 vs 22:30Z on Jan 6). With a 1-day half-life his commit
        # weighs 2**5.5625 ~= 47x more.
        r = analyze(self.commits, self.head, Options(half_life_days=1))
        utils = next(h for h in r["hotspots"] if h["path"] == "utils.py")
        ratio = 2 ** 5.5625
        self.assertEqual(utils["owner"], "Bob")
        self.assertAlmostEqual(utils["owner_share"], ratio / (ratio + 1), places=6)

    def test_without_exclude_lockfile_dominates(self):
        r = analyze(read_commits(self.repo), set(read_head_files(self.repo)), NO_DECAY)
        self.assertIn("package-lock.json", {s["path"] for s in r["silos"]})
        self.assertEqual(r["bus_factor"]["value"], 1)     # Alice now owns 1070/1155 lines

    def test_cli_end_to_end(self):
        out = Path(self._tmp.name)
        html, js = out / "report.html", out / "report.json"
        code = main([str(self.repo), "--exclude", "package-lock.json", "--html", str(html),
                     "--json", str(js), "--half-life", "1e9", "--quiet"])
        self.assertEqual(code, 0)
        data = json.loads(js.read_text(encoding="utf-8"))
        self.assertEqual(data["bus_factor"]["value"], 2)
        page = html.read_text(encoding="utf-8")
        self.assertIn("src/api.py", page)
        # self-contained by default: Chart.js and CSS embedded, nothing fetched from the network
        self.assertIn("Chart.js v4.4.4", page)
        self.assertNotRegex(page, r'<(script|link)[^>]+(src|href)="https?:')

        cdn_html = out / "report-cdn.html"
        self.assertEqual(main([str(self.repo), "--html", str(cdn_html), "--cdn", "--quiet"]), 0)
        cdn_page = cdn_html.read_text(encoding="utf-8")
        self.assertIn('src="https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js"', cdn_page)
        self.assertNotIn("Chart.js v4.4.4", cdn_page)
        self.assertLess(len(cdn_page), len(page) - 150_000)

    def test_cache_matches_fresh_and_updates_incrementally(self):
        import subprocess
        from git_pulse.cache import load_commits
        from fixture_repo import _commit, _write

        with tempfile.TemporaryDirectory() as d:
            repo = build(Path(d) / "r")
            ex = Excluder(EXCL)
            fresh, s0 = load_commits(repo, "HEAD", ex, use_cache=False)
            first, s1 = load_commits(repo, "HEAD", ex)
            again, s2 = load_commits(repo, "HEAD", ex)
            self.assertEqual((s0, s1, s2), ("off", "miss", "hit"))
            self.assertEqual(first, fresh)
            self.assertEqual(again, fresh)

            _write(repo, "new.py", ["x"] * 3)
            _commit(repo, "Bob", "2024-04-01T10:00:00+00:00", "new")
            inc, s3 = load_commits(repo, "HEAD", ex)
            self.assertEqual(s3, "incremental")
            self.assertEqual(inc, read_commits(repo, exclude=ex))

            # history rewritten (tip no longer descends from the cached one) -> full rebuild
            subprocess.run(["git", "-C", str(repo), "reset", "-q", "--hard", "HEAD~2"], check=True)
            _, s4 = load_commits(repo, "HEAD", ex)
            self.assertEqual(s4, "miss")

    def test_cli_errors_on_non_repo(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(main([d, "--no-html", "--quiet"]), 2)


if __name__ == "__main__":
    unittest.main()
