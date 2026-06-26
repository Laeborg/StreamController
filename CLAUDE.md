# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

StreamController is a GTK4/Libadwaita desktop app (Python 3) for controlling Elgato Stream Decks on Linux. Plugin-based architecture with a built-in store, DBus API, and Flatpak packaging.

## Running the App

```bash
python3 main.py                  # normal run
python3 main.py --devel          # developer mode (disables auto-update)
python3 main.py --list-devices   # list connected Stream Decks
```

Flatpak build:
```bash
flatpak-builder --repo=repo --force-clean --install --user build-dir com.core447.StreamController.yml
```

## No Test Suite

No pytest or test infrastructure exists. Verify changes by running the app directly.

## Architecture

**Entry point**: `main.py` -> `globals.py` (global state/arg parsing) -> `src/app.py` (GTK Application)

**Three-layer structure**:
- `src/windows/` -- GTK4/Libadwaita UI (mainWindow, Store, Settings, PluginManager, etc.)
- `src/backend/` -- Business logic, hardware comms, plugin loading
- `GtkHelper/` -- Reusable custom GTK4 widgets

**Key backend components**:
- `src/backend/DeckManagement/DeckController.py` -- Core hardware logic for button/dial/touchscreen. Central and large (~113KB).
- `src/backend/PluginManager/PluginManager.py` + `PluginBase.py` + `ActionCore.py` -- Plugin loading and action execution
- `src/backend/PageManagement/` -- Page persistence
- `src/backend/WindowGrabber/` -- Active window detection for auto page switching
- `src/backend/Migration/` -- Data migration between app versions
- `src/Signals/` -- Internal event bus (SignalManager)
- `src/api.py` -- DBus interface (`com.core447.StreamController`) for external control

**Global singletons**: `globals.py` holds references to major manager objects (gl.app, gl.deck_manager, gl.plugin_manager, etc.) accessed throughout the codebase.

**Localization**: CSV-based via `locales/` and `LocaleManager`. Not gettext.

## Key Patterns

- Logging via `loguru` with `@log.catch` decorator on methods
- Async operations common in backend (asyncio + threading mix)
- Plugin actions subclass `ActionBase` from `streamcontroller-plugin-tools`
- DBus via `dasbus`
- Pydantic used for validation in some modules
