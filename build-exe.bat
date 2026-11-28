@echo off
rem Builds the release artifacts into dist\ (see packaging\build.py):
rem   git-pulse.exe, git-pulse-<version>-windows-x64.zip, the wheel and SHA256SUMS.txt.
rem The exe needs no Python to run (Git must still be installed on the target machine).
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where python >nul 2>&1 || (echo Python 3.11+ was not found on PATH. & pause & exit /b 1)
    python -m venv .venv || (pause & exit /b 1)
)
echo Installing build dependencies ...
".venv\Scripts\python.exe" -m pip install -q -e ".[build]" || (pause & exit /b 1)
".venv\Scripts\python.exe" packaging\build.py || (pause & exit /b 1)
