<div align="center">
  <img src="assets/icons/game-icon.png" width="88" alt="Mechanism Push Box game icon">
  <h1>Mechanism Push Box</h1>
  <p>Push crates onto pressure plates to open linked gates and find a route to the goals.</p>
  <p>
    <a href="#setup">Setup</a> ·
    <a href="#project-structure">Project structure</a> ·
    <a href="docs/DEVELOPMENT.md">Development guide</a> ·
    <a href="docs/PLAN.md">Project plan</a> ·
    <a href="README.md"><kbd>简体中文</kbd></a>
  </p>
</div>

## Project scope

Mechanism Push Box is a single-player, 2D puzzle game built with Python and Pygame. A team of three maintains the `game/` package.

1. **Crate and gate puzzles.** Play preset levels in Normal mode or in Challenge mode with time and move limits. Use crates to activate pressure plates and open linked gates.
2. **Undo and replay.** Pause, undo moves one at a time, or restart a level. The game saves successful runs locally. From the results screen, replay the moves kept in the current run from the initial board state.

See the [development guide](docs/DEVELOPMENT.md) for detailed rules.

## Setup

Use **Python 3.12.10** and **Pygame 2.6.1**. Run these commands in the project root with `python` pointing to your local Python 3.12.10 installation.

```powershell
python --version
python -m pip install -r requirements.txt
python main.py
```

## Project structure

```text
Mechanism-based push-box game/
├── main.py                 # Game entry point
├── game/                   # Game modules listed below
├── data/
│   ├── levels/             # Preset level JSON files
│   ├── preferences.json    # Local settings, created as needed
│   └── replays/            # Local replays, with Challenge clears in challenge/
├── assets/
│   ├── images/             # Menu and level backgrounds
│   ├── icons/              # Button icons and application icon
│   ├── fonts/              # Fonts and licenses for four interface languages
│   └── music/              # Music, sound effects, and asset credits
├── tests/                  # Tests for rules, levels, challenges, undo, and replays
├── docs/
│   ├── DEVELOPMENT.md      # Contributions, conventions, rules, and data formats
│   └── PLAN.md             # Priorities and development plan
├── requirements.txt        # Runtime dependencies
├── pyproject.toml          # Optional Ruff configuration
├── .editorconfig           # Encoding, indentation, and line endings
└── .gitignore              # Excludes caches, IDE files, and local player data
```

| Modules | Responsibilities |
| --- | --- |
| `app.py`, `input.py` | Game loop, event and keyboard handling, and screen transitions |
| `models.py`, `rules.py`, `levels.py` | Level and game state, map validation, movement, crate pushing, gate rules, and win conditions |
| `history.py`, `replay.py`, `challenge.py` | Undo and restart, saved clears and step-by-step playback, and Challenge limits |
| `home.py`, `settings_panel.py`, `level_select.py` | Main menu, settings, and level selection |
| `play_view.py`, `board_view.py` | Gameplay and replay boards, status display, pause menu, and results |
| `canvas.py`, `renderer.py`, `localization.py` | Drawing at the display resolution, fonts, error screens, and text in four languages |
| `settings.py`, `preferences.py`, `audio.py` | Shared constants and asset paths, local preferences, and audio playback |

## Priorities and plan

The [project plan](docs/PLAN.md) lists what has shipped and tracks upcoming work using Must, Should, Could, and Won’t.

## Collaboration

- Work on the existing main branch. Pull changes before starting, verify your work, and keep commits focused.
- The project creator maintains shared data structures, configuration, module interfaces, and dependency settings. Coordinate with the creator before changing them.
- Git ignores `.idea/`, local settings, and player replays. Record the source and license of new assets. See the [audio credits](assets/music/Explanation.md) for an example. The team decides the project’s release license.

## Dependencies and coding conventions

- **Runtime dependency.** Pygame is listed in [requirements.txt](requirements.txt). Update the file when adding a dependency or changing its version. Ruff is optional.
- **Comments.** Use ASCII triple double quotes (`"""`) for explanatory Python comments. See the [development guide](docs/DEVELOPMENT.md) for the full conventions and JSON formats.
