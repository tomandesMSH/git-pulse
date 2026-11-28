"""Build all release artifacts into dist/. Used by build-exe.bat and by CI.

  python packaging/build.py              wheel + (on Windows) exe and zip
  python packaging/build.py --no-exe     wheel only

Outputs (version taken from git_pulse.__version__):
  dist/git_pulse-<v>-py3-none-any.whl
  dist/git-pulse.exe                      (Windows only)
  dist/git-pulse-<v>-windows-x64.zip      (Windows only: exe + LICENSE + README.txt)
  dist/SHA256SUMS.txt                     (checksums of the release assets)
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
sys.path.insert(0, str(ROOT))

from git_pulse import __version__ as VERSION  # noqa: E402


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_wheel() -> Path:
    print("==> wheel")
    subprocess.run([sys.executable, "-m", "pip", "wheel", str(ROOT), "--no-deps", "-q", "-w", str(DIST)],
                   check=True)
    return DIST / f"git_pulse-{VERSION}-py3-none-any.whl"


def build_exe() -> Path:
    print("==> exe (PyInstaller)")
    import PyInstaller.__main__  # imported lazily: only needed for the exe

    sep = ";" if sys.platform == "win32" else ":"
    pkg = ROOT / "git_pulse"
    PyInstaller.__main__.run([
        "--noconfirm", "--clean", "--onefile", "--console",
        "--name", "git-pulse",
        "--paths", str(ROOT),
        "--add-data", f"{pkg / 'templates'}{sep}git_pulse/templates",
        "--add-data", f"{pkg / 'static'}{sep}git_pulse/static",
        "--collect-submodules", "git_pulse",
        "--distpath", str(DIST), "--workpath", str(BUILD), "--specpath", str(BUILD),
        str(ROOT / "packaging" / "git_pulse_exe.py"),
    ])
    return DIST / "git-pulse.exe"


def build_zip(exe: Path) -> Path:
    print("==> zip")
    out = DIST / f"git-pulse-{VERSION}-windows-x64.zip"
    readme = (ROOT / "packaging" / "README.txt").read_text(encoding="utf-8").replace("{version}", VERSION)
    folder = f"git-pulse-{VERSION}"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(exe, f"{folder}/git-pulse.exe")
        z.writestr(f"{folder}/README.txt", readme.replace("\r\n", "\n").replace("\n", "\r\n"))
        z.write(ROOT / "LICENSE", f"{folder}/LICENSE")
        z.write(ROOT / "git_pulse" / "static" / "chart.js-LICENSE.md", f"{folder}/THIRD-PARTY-chart.js-LICENSE.md")
    with zipfile.ZipFile(out) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit(f"corrupt zip entry: {bad}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-exe", action="store_true", help="skip the PyInstaller exe and zip")
    args = ap.parse_args()

    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir()
    assets = [build_wheel()]
    if not args.no_exe:
        if sys.platform != "win32":
            print("(skipping exe: it can only be built on Windows)")
        else:
            assets.append(build_zip(build_exe()))

    sums = "".join(f"{sha256(a)}  {a.name}\n" for a in assets)
    (DIST / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    print(f"\ngit-pulse {VERSION} artifacts in {DIST}:")
    for a in assets:
        print(f"  {a.name:45s} {a.stat().st_size / 2**20:6.2f} MB")
    print("\n" + sums, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
