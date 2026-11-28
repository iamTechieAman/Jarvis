# JARVIS Mark-LVIII — Phase 5.1 Comprehensive Changelog

**Release:** JARVIS Mark-LVIII (Phase 5.1 Stabilization & Functionality Audit)  
**Date:** 2026-11-28  
**Branch:** `mark-lviii-upgrade`  
**Author:** Aman Kumar <iamTechieAman@users.noreply.github.com>  

---

## 1. Summary of Changes

Phase 5.1 delivers complete system stabilization, elimination of cross-thread GUI exceptions, synchronized microphone state controls across all panels, calibration of owner session TTL to 900 seconds, responsive layout fixes for citation cards, and generation of 8 high-resolution application screenshots.

---

## 2. Detailed Modifications by File

### `core/owner_session.py`
- Changed `DEFAULT_SESSION_TTL_SECONDS = 900` (calibrated 15-minute sliding window, eliminating previous 1800s discrepancy).
- Verified HMAC-SHA256 session token generation and sliding window expiration checks.

### `gui/window.py`
- Added thread-safe Qt signal `MainWindow._mute_sig = pyqtSignal(bool)` connected to `self._set_muted`.
- Implemented synchronized state propagation in `_apply_state(state)`:
  - When state is `"MUTED"`: updates `self._muted = True`, `self.hud.muted = True`, `self._style_mute_btn()`, `self._composer.set_muted(True)`, and footer status strip to `MIC · MUTED`.
  - When state is unmuted (`"LISTENING"`, `"SPEAKING"`): synchronizes `self.hud.muted = False`, composer to `🎙 Mic Active`, and footer status to `MIC · LIVE`.
- Implemented `MainWindow.closeEvent(event)`:
  - Stops `self._clock_tmr` (1000ms), `self._metric_tmr` (2000ms), and `self.hud._tmr` (16ms 60 FPS animation timer).
  - Stops `self._video_player` if active.
  - Emits `self._cam_stream_sig.emit(False)` to cleanly close video capture hardware without memory leaks or zombie background processes.

### `ui.py`
- Upgraded `JarvisUI.muted` setter to use thread-safe `self.set_muted(v)`, which emits `self._win._mute_sig.emit(bool(muted))` across threads.
- Added public helper `set_muted(muted: bool)` to the thread-safe API surface.

### `gui/hud.py`
- Added `self.mic_clicked.emit()` on `mousePressEvent` when clicking the HUD canvas.
- Updated state captions in both 3D Arc Reactor and classic avatar modes to explicitly recognize `self.muted or self.state == "MUTED"`, displaying `"Microphone Muted"` in muted red (`MUTED_C`).
- Enhanced initialization display with `"Initialising System..."` when in `"INITIALISING"` state.

### `gui/perplexity_context_panel.py`
- Upgraded `PerplexityContextPanel` from fixed width ($270$px) to responsive constraints: `setMinimumWidth(270)`, `setMaximumWidth(380)`, and `QSizePolicy.Policy.Preferred`.
- Refactored `SourceCard` layout:
  - Set size policy to `(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)`.
  - Enabled word wrapping on article titles (`px_font(12, QFont.Weight.DemiBold)`) and snippets (`px_font(11)`).
  - Added text elision and safe boundary truncation for publishers (`[:35]`) and domain tags (`[:22] + "..."`).

### `gui/overlays.py`
- Updated `VoiceLabOverlay`:
  - Dynamically queries `memory.config_manager.get_voice()`, displaying active neural speech output (`Charon (Neural)`).
  - Added dedicated status line for acoustic biometric identity verification: `Voice Identity Verification: ✅ Enrolled (20-Dim Acoustic Vector · Anti-Replay Active)`.

### `gui/theme.py`
- Updated string formatting in `apply_ui_accent` from `#{:02x}` to uppercase `#{:02X}`, ensuring all dynamic palette tokens match standardized uppercase hex attributes (`#22D3EE`).

### `tests/test_phase_5_1_stabilization.py`
- Created dedicated test suite with 5 automated verification tests:
  1. `test_01_owner_session_ttl_is_900_seconds`: Validates 900s TTL and sliding window bounds.
  2. `test_02_source_card_word_wrap_and_sizing`: Validates responsive citation card layout and wrapping.
  3. `test_03_perplexity_context_panel_responsive_width`: Validates minimum and maximum width constraints.
  4. `test_04_window_mute_synchronization_and_thread_safe_signal`: Validates synchronization across HUD, Composer, and Status Strip.
  5. `test_05_window_close_event_stops_timers`: Validates clean teardown of timers on window close.

### `tools/capture_phase_5_1_screenshots.py`
- Automated script to launch `MainWindow`, transition through all 8 requested states, capture Retina HiDPI screenshots, and persist them in both `screenshots/` and artifact directories.

---

## 3. Verified Screenshot Artifacts

1. `screenshots/phase_5_1_startup.png` (2680×1680)
2. `screenshots/phase_5_1_assistant.png` (2680×1680)
3. `screenshots/phase_5_1_voice_hud.png` (2680×1680)
4. `screenshots/phase_5_1_voice_lab.png` (2680×1680)
5. `screenshots/phase_5_1_identity_auth.png` (2680×1680)
6. `screenshots/phase_5_1_tasks_routines.png` (2680×1680)
7. `screenshots/phase_5_1_settings.png` (2680×1680)
8. `screenshots/phase_5_1_error_recovery.png` (2680×1680)
