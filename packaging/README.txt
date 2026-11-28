git-pulse {version} (Windows x64)
Git Repo Visualizer & Bus Factor Analyzer

You only need Git (https://git-scm.com/downloads). No Python required.

GETTING STARTED
  Double-click git-pulse.exe to open the launcher window:
    1. Click "Browse..." and pick a Git repository folder
       (or paste its path into the field and press Enter).
    2. After a few seconds the report opens in your browser.
  The launcher remembers recent repositories. "Browse folder in web GUI..."
  opens the web interface for a whole folder of repositories.

FROM A TERMINAL
  git-pulse.exe C:\path\to\repo          terminal summary + git-pulse-report.html
  git-pulse.exe serve C:\folder\of\repos  web GUI
  git-pulse.exe launcher                  launcher window
  git-pulse.exe --help                    all options

NOTES
  * Startup takes about a second (the exe unpacks itself to a temp folder).
  * The exe is not code-signed. If Windows shows "Windows protected your PC",
    click "More info", then "Run anyway".
  * Reports are self-contained and work offline.
  * Reports created from the launcher are saved in %LOCALAPPDATA%\git-pulse\reports.

Source code and documentation: https://github.com/tomandesMSH/git-pulse
License: MIT (see LICENSE). Bundles Chart.js, MIT (see THIRD-PARTY-chart.js-LICENSE.md).
