import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    import tkinter as tk
except ImportError:  # Python built without Tk (some Linux distros)
    raise unittest.SkipTest("tkinter not available")

from git_pulse import launcher
from git_pulse.launcher import Launcher, Settings, generate_report

from fixture_repo import build


class LauncherLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name)
        cls.repo = build(cls.tmp / "alpha")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_generate_report_writes_html(self):
        out, report = generate_report(self.repo, "package-lock.json", self.tmp / "reports")
        self.assertEqual(out.name, "alpha-report.html")
        self.assertTrue(out.exists())
        self.assertEqual(report["overview"]["files_tracked"], 5)

    def test_settings_roundtrip_and_recent_order(self):
        s = Settings(self.tmp / "s.json")
        for p in ["C:/a", "C:/b", "C:/a"]:
            s.remember(p)
        s.exclude = "*.lock"
        s.save()
        s2 = Settings(self.tmp / "s.json")
        self.assertEqual(s2.recent, ["C:/a", "C:/b"])
        self.assertEqual(s2.exclude, "*.lock")

    def test_corrupt_settings_fall_back_to_defaults(self):
        p = self.tmp / "bad.json"
        p.write_text("{not json", encoding="utf-8")
        s = Settings(p)
        self.assertEqual(s.recent, [])
        self.assertEqual(s.exclude, launcher.DEFAULT_EXCLUDE)


@unittest.skipIf(os.environ.get("CI") and sys.platform != "win32",
                 "headless CI runners: Tk may abort the process instead of raising")
class LauncherUiTests(unittest.TestCase):
    """Drives the real Tk window (hidden) without clicking: sets fields, calls the
    button handlers and pumps the event loop until the background job finishes."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        try:
            self.root = launcher.create_root()
        except tk.TclError as exc:
            self.skipTest(f"no display: {exc}")
        self.root.withdraw()
        self.app = Launcher(self.root, Settings(self.tmp / "launcher.json"))

    def tearDown(self):
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        self._tmp.cleanup()

    def pump(self, timeout=30):
        end = time.time() + timeout
        while self.app.busy and time.time() < end:
            self.root.update()
            time.sleep(0.02)
        self.root.update()

    def test_create_report_success_opens_browser_and_remembers_repo(self):
        repo = build(self.tmp / "beta")
        self.app.repo_var.set(str(repo))
        self.app.exclude_var.set("package-lock.json")
        with mock.patch.object(launcher, "data_dir", return_value=self.tmp), \
             mock.patch.object(launcher.webbrowser, "open") as opened:
            self.app.create_report()
            self.pump()
        opened.assert_called_once()
        self.assertTrue(opened.call_args[0][0].startswith("file:"))
        self.assertIn("bus factor 2", self.app.status.get())
        self.assertEqual(self.app.recent_list.get(0), str(repo.resolve()))
        self.assertTrue((self.tmp / "reports" / "beta-report.html").exists())

    def test_create_report_on_non_repo_shows_error(self):
        (self.tmp / "plain").mkdir()
        self.app.repo_var.set(str(self.tmp / "plain"))
        with mock.patch.object(launcher.webbrowser, "open") as opened:
            self.app.create_report()
            self.pump()
        opened.assert_not_called()
        self.assertIn("Could not analyze", self.app.status.get())
        self.assertFalse(self.app.busy)

    def test_missing_folder_and_empty_input(self):
        self.app.repo_var.set("")
        self.app.create_report()
        self.assertIn("Choose a repository", self.app.status.get())
        self.app.repo_var.set(str(self.tmp / "does-not-exist"))
        self.app.create_report()
        self.assertIn("Folder not found", self.app.status.get())
        self.assertFalse(self.app.busy)


if __name__ == "__main__":
    unittest.main()
