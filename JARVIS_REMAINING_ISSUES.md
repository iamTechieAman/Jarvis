# JARVIS Mark-LVIII — Remaining Issues & Future Roadmap

**Branch:** `fix/mark-lviii-stability-ui-latency`  
**Status:** All core functional, security, latency, and media playback issues fully resolved.

---

## 1. Current State Overview

- **Security & Authorization:** Local Operator Mode is fully verified and stable. Permission checks fail closed; remote and unknown origins are strictly rejected; sensitive owner roots cannot be modified without full biometric Owner authentication.
- **Media Engine:** Movie streaming works out of the box via native macOS IINA (`iina-cli`) or MPV, backed by verified Archive.org streams and reverse-engineered live stream resolution with proper referrers.
- **Audio Pipeline:** PortAudio callback is lightweight (<0.4ms); queue depth is bounded (max 30 items) with drop-oldest logic to ensure real-time latency (<300ms).
- **Interface:** All 17 pages navigate cleanly; bottom input composer dynamically auto-expands (44px–160px); HUD animation pauses when hidden or minimized.
- **Tests:** 293 / 293 passing (100%).

---

## 2. Hardware-Specific Considerations & Operational Advice

1. **Native Camera & Microphone Permissions (macOS TCC):**
   - When running from Terminal or IDE on macOS Sequoia / Sonoma, macOS may prompt for Camera and Microphone access.
   - If the prompt is dismissed, grant permission manually in:
     `System Settings -> Privacy & Security -> Camera` and `Microphone`.
2. **Local AI Model (Ollama / Local LLM):**
   - For offline LLM inference via the Local AI overlay, ensure the Ollama daemon is running (`ollama serve`). If offline, JARVIS gracefully falls back to Gemini Cloud Live or reports truthful `OFFLINE` status.
3. **Android Gateway Companion App:**
   - The companion gateway correctly reports `DISCONNECTED` when no phone client is paired. Pairing requires the Android client APK running on the same local subnet or connected via ADB forward (`adb forward tcp:8765 tcp:8765`).

---

## 3. Recommended Future Enhancements

1. **Dynamic Subtitle Language Selection in Cinema Mode:**
   - Extend `core/movie_controller.py` with multi-language subtitle track selection via MPV IPC (`set_property sub-id ...`).
2. **Biometric Face Re-Enrollment Wizard:**
   - Integrate interactive webcam frame overlays in the Voice Lab / Identity page for guided face angle calibration.
3. **Hardware Acceleration Telemetry:**
   - Add Apple Silicon Metal / Neural Engine utilization metrics alongside existing CPU/RAM telemetry in the System Diagnostics page.
