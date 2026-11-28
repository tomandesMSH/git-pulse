@echo off
rem Starts the git-pulse web GUI for every repo in the folder next to this project
rem (e.g. Documents\repos). Pass other folders as arguments to scan those instead.
rem Keep this window open while you use the GUI; close it (or Ctrl+C) to stop.
setlocal
cd /d "%~dp0"
call :ensure_venv || exit /b 1
title git-pulse web GUI
if "%~1"=="" (
    "%~dp0.venv\Scripts\python.exe" -m git_pulse serve "%~dp0.."
) else (
    "%~dp0.venv\Scripts\python.exe" -m git_pulse serve %*
)
exit /b %errorlevel%

:ensure_venv
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -c "import git_pulse, rich, jinja2" >nul 2>&1 && exit /b 0
)
echo First run: setting up git-pulse in "%~dp0.venv" ...
where python >nul 2>&1 || (echo Python 3.11+ was not found on PATH. Install it from python.org and try again. & pause & exit /b 1)
if not exist "%~dp0.venv\Scripts\python.exe" python -m venv "%~dp0.venv" || (pause & exit /b 1)
"%~dp0.venv\Scripts\python.exe" -m pip install -q -e "%~dp0." || (pause & exit /b 1)
exit /b 0
