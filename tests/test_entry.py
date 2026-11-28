import sys
import unittest
from unittest import mock

from git_pulse import entry


class EntryTests(unittest.TestCase):
    def test_not_onefile_when_running_from_source(self):
        self.assertFalse(entry._is_onefile())

    def test_arguments_always_go_to_cli(self):
        with mock.patch.object(sys, "argv", ["git-pulse.exe", "--version"]), \
             mock.patch.object(entry, "_started_by_double_click", return_value=True), \
             mock.patch("git_pulse.cli.main", return_value=7) as cli, \
             mock.patch.object(entry.subprocess, "Popen") as popen:
            self.assertEqual(entry.main(), 7)
        cli.assert_called_once()
        popen.assert_not_called()

    @unittest.skipUnless(sys.platform == "win32", "Windows-only behaviour")
    def test_double_click_relaunches_detached_launcher(self):
        with mock.patch.object(sys, "argv", ["git-pulse.exe"]), \
             mock.patch.object(entry, "_started_by_double_click", return_value=True), \
             mock.patch.object(entry.subprocess, "Popen") as popen:
            self.assertEqual(entry.main(), 0)
        args, kwargs = popen.call_args
        self.assertEqual(args[0][-1], "launcher")
        self.assertTrue(kwargs["creationflags"] & entry.subprocess.CREATE_NO_WINDOW)
        self.assertEqual(kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"], "1")

    @unittest.skipUnless(sys.platform == "win32", "Windows-only behaviour")
    def test_falls_back_to_in_process_launcher_if_relaunch_fails(self):
        with mock.patch.object(sys, "argv", ["git-pulse.exe"]), \
             mock.patch.object(entry, "_started_by_double_click", return_value=True), \
             mock.patch.object(entry.subprocess, "Popen", side_effect=OSError("denied")), \
             mock.patch("git_pulse.launcher.main", return_value=0) as launcher_main:
            self.assertEqual(entry.main(), 0)
        launcher_main.assert_called_once()


if __name__ == "__main__":
    unittest.main()
