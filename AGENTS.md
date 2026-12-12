# AGENTS.md

## Project overview

This repository contains a local voice assistant for Windows.

The application uses Python and PySide6 for its desktop interface. It integrates local speech recognition, an Ollama-backed language model, text-to-speech, persistent chat history, global keyboard shortcuts, and optional diagnostic logging.

The project is developed on Windows. Some functionality relies on Windows APIs and should not be assumed to work unchanged on Linux or macOS.

## Current structure

- `app.py` — application entry point and main window. It creates and connects the UI, engines, history store, worker thread, and hotkeys.
- `core/history.py` — JSON-backed chat history storage.
- `core/llm.py` — language-model interaction.
- `core/speech.py` — microphone recording, speech recognition, and voice activity/interruption handling.
- `core/tts.py` — speech synthesis and audio playback.
- `core/settings.py` — application settings storage.
- `core/worker.py` — background worker thread used for model loading and assistant requests.
- `core/hotkeys.py` — Windows global hotkey registration and native event filtering.
- `core/logging_config.py` — optional diagnostic logging configuration.
- `ui/settings_dialog.py` — settings dialog and hotkey input widget.

Treat this as the currently observed structure, not a restriction against future refactoring. Update this document when responsibilities or paths change.

## Development principles

1. Make small, focused changes. Avoid broad refactoring when a narrow fix is sufficient.
2. Before editing, inspect the current implementation and its callers. Do not rely on an old conversation snippet if the repository has changed.
3. Preserve existing behavior unless the task explicitly asks to change it.
4. Keep UI code in the UI layer and reusable application logic in the appropriate `core/` module. Avoid moving code merely to reduce the line count.
5. Keep slow operations, model inference, recording, and synthesis out of the Qt UI thread. Use the existing worker/threading design where appropriate.
6. Use the existing logging approach for diagnostics. Do not add noisy logging for routine operations.
7. Do not add dependencies, configuration formats, or architectural layers without a clear need.
8. Do not silently swallow exceptions. Handle expected failures clearly and log unexpected failures with useful context.
9. Be careful with resource cleanup: audio streams, worker threads, hotkey registrations, and logging handlers must be stopped or released appropriately.
10. Keep user-facing text in Russian unless the existing interface or task calls for another language.

## Data and compatibility

- Chat history is stored as JSON through `HistoryStore`.
- Application settings are stored as JSON through `SettingsStore`.
- Preserve existing data formats when possible. If a format change is necessary, provide a safe migration or backward-compatible handling.
- Global hotkeys currently use the Windows API through `ctypes`; do not replace this with a cross-platform assumption without an explicit requirement.
- Model and audio behavior depends on the user's local environment. Do not assume a model is installed or that a particular device is available.

## Change workflow

1. Identify the relevant files and read the complete methods or modules involved.
2. Explain the intended change briefly before a multi-file or potentially risky edit.
3. Make the smallest coherent change.
4. Review imports, call sites, signal connections, and error paths affected by the change.
5. Run relevant automated tests if they exist. For UI, audio, hotkey, or model behavior, state clearly when a manual check is still required.
6. Do not claim that code was tested unless the test was actually run and its result is known.
7. Summarize changed files and provide exact commands or steps for the user to verify the result.

## Git workflow

- Keep changes focused and use descriptive commit messages.
- Before risky work, make sure the working tree is in a known state and important work is committed.
- After a feature works and has been verified, remind the maintainer to review, commit, and push the changes.
- Do not overwrite or discard local changes.
- Do not force-push or rewrite published history unless explicitly requested.
- When working through GitHub, remember that the remote repository does not show uncommitted changes in the maintainer's local working copy.

## Testing

No complete automated test suite has been confirmed in the repository at the time this file was written.

When adding tests, prefer tests for isolated logic first (for example, history creation, selection, deletion, renaming, and persistence). Keep tests independent of real microphones, speakers, GPU availability, and installed model weights wherever practical.

For changes involving Windows hotkeys, Qt UI, audio devices, or local models, include a manual verification checklist when automated coverage is not practical.
