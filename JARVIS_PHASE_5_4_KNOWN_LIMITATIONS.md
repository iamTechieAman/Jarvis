# JARVIS MARK LVIII — PHASE 5.4 KNOWN LIMITATIONS & PREREQUISITES
**Timestamp:** 2026-11-28 22:50:00 IST  
**Status:** FULL AUDIT COMPLETE · KNOWN EXTERNAL DEPENDENCIES DOCUMENTED

---

## 1. Documented External Service & Hardware Prerequisites

### 1.1 Local Ollama Daemon (Port 11434)
* **Status:** Offline in current environment.
* **Impact:** On-device local LLM inference via Ollama (`qwen2.5:7b` / `llama3.2`) requires the user to start the local daemon (`ollama serve`) and pull the target model (`ollama pull qwen2.5:7b`).
* **Active Mitigation:** Automatic Cloud Fallback is fully operational. All natural language processing requests seamlessly route to the Google Gemini API (`gemini-2.5-flash`) via `core.gemini`. The UI truthfully reports `⚪ LOCAL AI DAEMON OFFLINE` with `Cloud Fallback Active`.

### 1.2 Android Companion Device Pairing
* **Status:** Standby (No device paired).
* **Impact:** Hardware companion control (flashlight toggle, Android volume, battery monitoring, SMS/call relay) requires pairing an Android phone running the JARVIS companion app via the QR code or WebSocket gateway on port 8000.
* **Active Mitigation:** The UI truthfully reports `⚪ DISCONNECTED` or `⚪ UNPAIRED / STANDBY`. No mock metrics are displayed.

### 1.3 Remote Control Web Dashboard
* **Status:** Standby / Unbound.
* **Impact:** Controlling JARVIS from an external phone web browser requires starting the FastAPI remote gateway server.
* **Active Mitigation:** When offline, the overlay truthfully displays `● NOT CONFIGURED` with QR pairing instructions. Zero crashes or unbound socket leaks occur.

### 1.4 Camera & Microphone Hardware Permissions
* **Status:** Enforced by macOS TCC.
* **Impact:** Actual biometric enrollment and live matching require camera and microphone permissions granted in macOS System Settings -> Privacy & Security.
* **Active Mitigation:** In headless or automated test environments, tests execute via mock frame buffers and offscreen Qt renderers (`QT_QPA_PLATFORM=offscreen`). In live execution, fail-closed security ensures Owner Mode remains securely locked if hardware sensors are inaccessible.
