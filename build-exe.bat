@echo off
rem Builds dist\git-pulse.exe: one standalone file, no Python needed to run it
rem (Git must still be installed on the target machine).
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where python >nul 2>&1 || (echo Python 3.11+ was not found on PATH. & pause & exit /b 1)
    python -m venv .venv || (pause & exit /b 1)
)
echo Installing build dependencies ...
".venv\Scripts\python.exe" -m pip install -q -e ".[build]" || (pause & exit /b 1)
echo Building dist\git-pulse.exe ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --console ^
    --name git-pulse ^
    --paths "%~dp0." ^
    --add-data "%~dp0git_pulse\templates;git_pulse\templates" ^
    --collect-submodules git_pulse ^
    --distpath "%~dp0dist" --workpath "%~dp0build" --specpath "%~dp0build" ^
    "%~dp0packaging\git_pulse_exe.py" || (pause & exit /b 1)
echo.
echo Done: %~dp0dist\git-pulse.exe
