@echo off
rem Opens the git-pulse desktop launcher (pick any repo folder -> report in browser).
setlocal
cd /d "%~dp0"
call :ensure_venv || exit /b 1
start "" "%~dp0.venv\Scripts\pythonw.exe" -m git_pulse.launcher
exit /b 0

:ensure_venv
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    "%~dp0.venv\Scripts\python.exe" -c "import git_pulse, rich, jinja2" >nul 2>&1 && exit /b 0
)
echo First run: setting up git-pulse in "%~dp0.venv" ...
where python >nul 2>&1 || (echo Python 3.11+ was not found on PATH. Install it from python.org and try again. & pause & exit /b 1)
if not exist "%~dp0.venv\Scripts\python.exe" python -m venv "%~dp0.venv" || (pause & exit /b 1)
"%~dp0.venv\Scripts\python.exe" -m pip install -q -e "%~dp0." || (pause & exit /b 1)
exit /b 0
