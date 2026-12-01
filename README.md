<div align="center">

# Guray Widgets

**Three small, quiet desktop widgets for Windows: AI limits, focus sessions and music.**

![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?logo=windows)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![UI](https://img.shields.io/badge/UI-PySide6-41CD52)

</div>

I built these for my own daily workflow and they share one look: dark rounded cards, crisp high-DPI vector rendering, a consistent blue accent, and console-free startup at logon. Each widget is independent: install one, two or all three.

| Widget | What it does | Preview |
|---|---|---|
| **[AI Limit Widget](ai-limit/)** | Claude and Codex session and weekly limits with reset countdowns. Old data is clearly marked stale, and a slow provider never blocks the other. Reads your existing CLI login locally. | <img src="ai-limit/docs/preview.png" width="260" alt="AI Limit Widget preview" /> |
| **[Focus Timer Widget](focus-timer/)** | Pomodoro-style focus sessions with configurable focus, short and long breaks, gentle chimes, and daily focus totals with history that survives restarts. | <img src="focus-timer/docs/preview.png" width="260" alt="Focus Timer Widget preview" /> |
| **[Mini Player Widget](mini-player/)** | YouTube Music controls on the desktop: artwork, seek, previous/next, shuffle and repeat. Optional companion mode pauses music during Focus Timer breaks. | <img src="mini-player/docs/preview.png" width="260" alt="Mini Player Widget preview" /> |

## Install

Windows 10/11 and Python 3.11+. Clone once, then install the widgets you want:

```powershell
git clone https://github.com/guraygur0/guray-widgets.git
cd guray-widgets
```

```powershell
powershell -ExecutionPolicy Bypass -File .\ai-limit\install.ps1
powershell -ExecutionPolicy Bypass -File .\focus-timer\install.ps1
powershell -ExecutionPolicy Bypass -File .\mini-player\install.ps1
```

Each installer installs its own requirements and registers its own logon task. Usage, settings, removal and tests are documented in each widget's README.

## Privacy

No analytics or telemetry. Credentials, personal runtime state and history stay in each widget's local `state/` folder and are never included in Git.

## History

The three widgets were first published as separate repositories (`ai-limit-widget`, `focus-timer-widget`, `mini-player-widget`) and were merged here with their full commit history.
