# JARVIS MARK-LVIII (v58.0) CHANGELOG
**Release:** Mark-LVIII Enterprise Edition  
**Base Version:** Mark-LVII (v57.5)  
**Date:** November 28, 2026  
**Status:** STABLE PRODUCTION CANDIDATE  

---

## [58.0.0] - 2026-11-28

### 🛡️ Security & Access Control (Phase 1 Hardening)
- **Fail-Closed Permission Enforcement:**
  - Migrated caller identity storage in `core/permissions.py` from mutable global variables to `contextvars.ContextVar("current_speaker", default=UserRole.UNKNOWN)` and introduced `speaker_scope()` for scoped turn execution.
  - Hardened `core/action_loader.py` `ActionRegistry.execute_action()`: all exceptions in permission evaluation now fail closed and deny execution immediately.
  - Added spoof-resistant gate in `core/permissions.py`: explicit `"OWNER_AUTHENTICATED"` caller states are validated against active owner session state before authorization is granted.
- **Biometric Voice Verification Zero-Trust:**
  - Hardened `core/voice_verifier.py`: eliminated automatic owner elevation fallback on missing enrolled profiles, disabled status, or corrupted/NaN vector arrays. Now strictly returns `(False, 0.0, "Corrupted Biometric Profile")`.
  - In `main.py`, ensured voice turns that fail voice match when enabled are strictly classified as `UserRole.TEMPORARY_GUEST`.
- **HMAC-SHA256 Session Signature Verification & PIN Security:**
  - Added machine-level cryptographically random secret key generation (`memory/.session_secret`, permissions `0600`).
  - Added HMAC-SHA256 signature field to `owner_session.json` to prevent local tampering and unauthorized elevation.
  - Replaced hardcoded default PIN `"4921"` with cryptographically secure, randomized 6-digit PIN generation with 5-attempt rate-limiting lockout.
  - Integrated text-based PIN unlock in `main.py` (`unlock <PIN>`) with PBKDF2 constant-time verification.
  - Added `.session_secret` to `.gitignore`.
- **Action Guard Reinforcements:**
  - In `actions/privacy_lock.py` and `actions/anti_theft.py`, verified that disarming and release require both owner speaker role and active session verification.

### 🎙️ Audio, AEC, Voice Intelligence & Anti-Feedback
- **Anti-Self-Talk Feedback Elimination:**
  - In `actions/reminder.py`, wrapped `_precision_alert()` with `SpeakerIntelligenceEngine.set_tts_playback_active(True/False)` and a 7.0-second mic suppression window to prevent the assistant from hearing its own spoken alerts.
  - Registered exact reminder system phrases in `core.echo.record_assistant_utterance()`.
- **Acoustic Echo Cancellation (AEC) Refinement:**
  - In `core/echo.py`, enhanced system phrases with timer and reminder alerts.
  - Updated transcript overlap denominator from `max(len, len)` to `min(len(t_words), len(u_words))` with a 0.65 threshold to catch partial acoustic reflections.
- **Long-Mute Speech Preservation:**
  - In `main.py`, preserved session refresh after $\ge 20$ seconds of mic muting while adding a 5.0-second asynchronous session wait loop in `_send_realtime()`. Spoken commands immediately after unmuting are no longer dropped.
- **Dynamic Speaker Demographics:**
  - In `core/speaker_intelligence.py`, removed hardcoded `"MALE"` gender demographic override for owners. The system now passes dynamic pitch estimation and configured forms of address directly to `ContextResolver`.
- **Phonetic TTS Normalization:**
  - Implemented `normalize_tts_text()` in `core/tts.py` to strip markdown symbols (`#`, `**`, `*`, `_`), extract text from markdown links, remove code blocks, and phonetically hyphenate technical acronyms (`A-P-I`, `G-U-I`, `S-Q-L`, `U-R-L`).

### 📂 File Tracking & Storage Intelligence
- **Deep System Search via Native Spotlight:**
  - In `core/file_tracker.py`, integrated native macOS `mdfind -name <query>` for sub-second recursive file discovery across user directories.
  - Implemented a 2-level directory traversal fallback for non-macOS systems.
- **Document & File Launching:**
  - In `actions/open_app.py`, added direct document and media file launching via native system openers (`open` on macOS, `os.startfile` on Windows, `xdg-open` on Linux), with automated file tracking fallback.

### 💬 Messaging & Desktop Automation
- **Implicit Attachment Resolution in WhatsApp:**
  - In `actions/whatsapp_automation.py`, added natural language intent detection for implicit file transfers ("file bhej do", "send this document"). When detected, the action automatically binds the latest tracked file and routes to `send_file`.
- **AppleScript String Sanitization:**
  - In `core/whatsapp_desktop_controller.py`, sanitized multiline captions by replacing linebreaks with spaces and escaping backslashes and double quotes, preventing AppleScript execution crashes.

### 🖥️ UI / UX & Branding
- **Mark-LVIII Versioning Alignment:**
  - Updated `APP_VERSION = "MARK LVIII"` in `gui/theme.py`.
  - Updated `mark_version = "Mark-LVIII v58.0"` in `core/creator_profile.py`.
  - Updated UI HUD header to `JARVIS MARK-LVIII // ENTERPRISE` in `gui/overlays.py`.
  - Updated startup banner in `run.sh` to `JARVIS Mark-LVIII`.
  - Updated macOS DMG packager in `scripts/build_dmg.sh` to bundle version `58.0` and output `~/Desktop/Jarvis-Mark-LVIII.dmg`.

---

## Upgrade Verification Summary
- **Tests Executed:** 167
- **Pass Rate:** 100% (167 Passed, 0 Failed, 0 Errors)
- **Execution Time:** 54.53s
