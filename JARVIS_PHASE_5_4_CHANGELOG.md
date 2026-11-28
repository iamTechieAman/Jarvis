# JARVIS MARK LVIII — PHASE 5.4 CHANGELOG
**Timestamp:** 2026-11-28 22:50:00 IST  
**Release Tag:** `recovery-point-phase-5-4-complete`

---

## Added
* `core/system_status.py`: Canonical subsystem status management tracking all 30 JARVIS subsystems with strict state enums (`READY`, `DEGRADED`, `PARTIALLY_WORKING`, `NOT_CONFIGURED`, `UNAVAILABLE`, `BROKEN`, `BLOCKED_BY_PERMISSION`).
* `tests/test_phase_5_4_system_audit.py`: 10 comprehensive unit and integration tests covering imports, overlays, quarantines, truthful telemetry, and multi-speaker guest sandbox isolation.
* `PrivacyCenterOverlay` in `gui/overlays.py`: Full interactive UI featuring Local/Cloud processing mode, emergency Air-Gap kill switch, disk storage locations, PBKDF2 vault indicators, retention controls, and ephemeral cache purge.
* Module-level convenience functions and aliases in `core/library_manager.py`, `core/companion_gateway.py`, and `gui/overlays.py`.

## Changed
* `gui/overlays.py`:
  - Added backward-compatible aliases: `RemoteOverlay = RemoteKeyOverlay`, `DiagnosticsOverlay = DiagnosticOverlay`, and `CustomiseOverlay = CustomizeOverlay`.
  - Added default arguments `url: str = "", key: str = ""` to `RemoteKeyOverlay.__init__`. Renders truthful `● NOT CONFIGURED` when dashboard is offline.
  - Updated `PluginManagerOverlay` to invoke `discover_plugins().list_for_ui()`, successfully loading all 6 plugins and rendering clear empty state instructions and cloud fallback badges.
  - Updated `LocalAIModelOverlay` to probe local Ollama daemon on port 11434 with a 0.8s timeout, reporting `⚪ LOCAL AI DAEMON OFFLINE` when not running.
  - Updated `CompanionOverlay` to check `is_device_connected()`, rendering `⚪ DISCONNECTED` when no heartbeat is received within 60 seconds.
  - Updated `MultiSpeakerOverlay` to display `⚪ UNIDENTIFIED / GUEST` with `0% Confidence` and `Preferred Address: None` when speaker is unknown.
  - Updated `VoiceLabOverlay` to report authoritative `32-Dim Unified Acoustic Feature Vector` and handle system default TTS.
  - Updated `IdentityAuthOverlay` to disambiguate background session validity from current turn speaker.
* `gui/perplexity_workspace.py`:
  - Sanitized Document Library view by removing hardcoded sensitive filenames and replacing them with standard documentation.
  - Masked absolute filesystem paths in the Memory view (`~/Workspace/Jarvis [PATH_MASKED]`).
  - Updated Tasks & Routines view to reflect truthful routine states (`STANDBY` when disabled).
* `core/library_manager.py`:
  - Added `_is_sensitive_file` regex quarantine filtering to `list_files()`, `search_library()`, and `import_document()`, strictly excluding biometric, attack log, key, and token files.
* `core/plugin_loader.py`:
  - Added default arguments `plugins_dir: Path | None = None` and `core_tool_names: set[str] | None = None` to `discover_plugins()`.

## Fixed
* Fixed fatal `cannot import name 'RemoteOverlay' from 'gui.overlays'` exception.
* Fixed empty plugin list bug where `discover_plugins()` raised an unhandled `TypeError` caught into an empty list.
* Fixed blank content area on Privacy Center page.
* Removed mock "Xiaomi 14 100% battery" state left behind by test fixtures in `memory/paired_devices.json`.
* Fixed contradictory Local AI state where model was declared ready despite daemon offline and RAM headroom constraints.
* Fixed pitch-based "Sir" address hallucination for unknown guests.
* Fixed Voice Lab 20-dim vs 32-dim schema discrepancy.
* Fixed ambiguous green `OWNER VERIFIED` badge display during unknown speaker turns.
* Fixed test pollution in `test_h3_1_suite.py` by adding automated backup and restore of `memory/paired_devices.json`.
