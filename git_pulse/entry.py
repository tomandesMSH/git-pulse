"""Entry point of the standalone git-pulse.exe (PyInstaller build).

* Double-clicked in Explorer (no arguments, nobody else on our console): start a
  console-less copy of ourselves in launcher mode and exit, so the console window
  closes right away (works with both conhost and Windows Terminal).
* Run from a terminal: behave exactly like the `git-pulse` CLI
  (`git-pulse.exe C:\\repo`, `git-pulse.exe serve`, `git-pulse.exe launcher`).

The exe is a console build on purpose, so terminal use prints normally. Every git
call uses CREATE_NO_WINDOW, so the console-less launcher never flashes windows.
"""

from __future__ import annotations

import os
import subprocess
import sys


def _is_onefile() -> bool:
    # onefile: a bootloader process extracts to a temp _MEIPASS dir and runs us as its child
    meipass = getattr(sys, "_MEIPASS", None)
    return bool(getattr(sys, "frozen", False) and meipass
                and os.path.normcase(os.path.dirname(sys.executable)) != os.path.normcase(meipass))


def _started_by_double_click() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        procs = (ctypes.c_uint * 8)()
        count = ctypes.windll.kernel32.GetConsoleProcessList(procs, 8)
    except (AttributeError, OSError):
        return False
    # Explorer creates a fresh console holding only us (plus the onefile bootloader).
    # Launched from a terminal, the shell is attached too.
    return 0 < count <= (2 if _is_onefile() else 1)


def main() -> int:
    if len(sys.argv) == 1 and _started_by_double_click():
        exe = sys.executable if getattr(sys, "frozen", False) else None
        cmd = [exe, "launcher"] if exe else [sys.executable, "-m", "git_pulse", "launcher"]
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        # Without this the new onefile instance would reuse our temp unpack dir,
        # which the bootloader deletes as soon as we exit (PyInstaller >= 6.9).
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        # The onefile bootloader runs us inside a job object that is killed when it exits;
        # break away so the launcher outlives this short-lived process.
        for extra in (subprocess.CREATE_BREAKAWAY_FROM_JOB, 0):
            try:
                subprocess.Popen(cmd, creationflags=flags | extra, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
                return 0
            except OSError:
                continue
        # could not detach: run the launcher in this process instead
        from .launcher import main as launcher_main
        return launcher_main()
    from .cli import main as cli_main
    return cli_main()


if __name__ == "__main__":
    sys.exit(main())
