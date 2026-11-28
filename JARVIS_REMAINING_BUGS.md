# JARVIS MARK LVIII — REMAINING BUGS & PHYSICAL HARDWARE LEDGER

**Date**: November 28, 2026  
**Auditor**: Principal System & Security Verification Engineer  

---

## 1. Automated Test Passes vs. Physical Verification Reality

While all **272 automated unit and integration tests** pass with 100% success across the entire codebase, software mocks cannot substitute for real-world physical verification. Below is an engineering ledger of physical dependencies and runtime prerequisites.

---

## 2. Hardware & Environment Dependency Ledger

### 1. Physical Webcam & Face Recognition
- **Automated Test Status**: PASS (Uses synthetic NumPy frames, simulated eye blinks, and mock DCT feature vectors).
- **Physical Reality**:
  - Live face verification requires a physical camera (macOS FaceTime HD or external USB webcam).
  - macOS security requires granting Camera permission to the terminal/IDE running Python.
  - Verification accuracy is sensitive to ambient lighting, backlighting, and physical distance from the lens.
  - Liveness detection requires natural micro-movements or blinks; static lighting or dark rooms may trigger liveness rejection.

### 2. Physical Microphone & Voice Verification
- **Automated Test Status**: PASS (Uses synthetic PCM audio buffers and mock MFCC/spectral embeddings).
- **Physical Reality**:
  - Requires physical audio input device enumerated by PyAudio / CoreAudio.
  - macOS security requires granting Microphone permission to Python.
  - Ambient acoustic noise, fan noise, or room reverb can alter MFCC vectors. Optimal verification requires speaking within 1 meter of the microphone with normal conversational cadence.

### 3. Physical Android Companion via ADB
- **Automated Test Status**: PASS (State machine verifies connection lifecycle, disconnection states, and pairing validation).
- **Physical Reality**:
  - Requires physical Android phone with "USB Debugging" enabled in Developer Options.
  - Requires physical USB cable connection or wireless ADB pairing over the same local Wi-Fi subnet.
  - Requires accepting the RSA fingerprint prompt on the phone screen.

### 4. Local AI (Ollama Daemon)
- **Automated Test Status**: PASS (Model routing ladder cleanly catches connection errors and falls back to Gemini Cloud or local rule engine).
- **Physical Reality**:
  - True offline neural inference requires the `ollama` daemon running locally (`ollama serve`).
  - Requires downloaded models (e.g., `ollama pull llama3.2` or `mistral`).
  - Without Ollama running, JARVIS automatically uses Gemini API (when connected to Internet) or offline rule-based fallback.

### 5. WhatsApp Automation
- **Automated Test Status**: PASS (Permission boundaries, phone number validation, and confirmation requirements verified).
- **Physical Reality**:
  - Actual message transmission via browser automation requires an active, scanned WhatsApp Web session.
  - Under Local Operator mode, sending messages is blocked unless explicitly confirmed by the operator.

### 6. Apple Silicon GPU Metrics vs. NVML Warning
- **Observed Log Warning**: `The pynvml package is deprecated. Please install nvidia-ml-py instead.`
- **Physical Reality**:
  - On macOS running on Apple Silicon (M-series chips), NVIDIA NVML is not applicable.
  - The metrics collector in `gui/metrics.py` catches the `ImportError`/exception and falls back to macOS system metrics (`psutil`, IOKit). The warning is purely informational and does not affect telemetry.

---

## 3. Recommended Next Steps for Physical Hardware Testing
When the user is ready to test on physical hardware:
1. Run `./scripts/run_jarvis.sh` or `.venv/bin/python main.py` in an interactive terminal.
2. Grant macOS Camera and Microphone permissions when prompted by macOS.
3. Test everyday commands in **Local Operator Mode** (e.g. typing or speaking: *"What is the weather in Bangalore?"*, *"Search for latest quantum computing news"*).
4. Verify that dangerous commands (e.g., deleting files, modifying PINs) prompt for operator confirmation.
5. In a future dedicated biometric calibration session, enroll face and voice profiles with good lighting and quiet acoustics before re-enabling enforced biometric owner authentication.
