# JARVIS MARK-LVIII HARDWARE INTEGRATION & TEST PLAN
**Target Release:** JARVIS Mark-LVIII (58.0)  
**Engineering Discipline:** Voice Processing, Audio DSP & Hardware QA  
**Date:** November 28, 2026  

---

## 1. Target Hardware Specifications

### 1.1 Tier-1 Reference Platforms
- **Platform A (macOS Apple Silicon):**
  - Architecture: ARM64 (Apple Silicon M1, M2, M3, M4 series)
  - Minimum Memory: 16 GB Unified RAM
  - Audio Devices: Built-in Studio Array / USB Interface (BlackHole / Soundflower virtual devices supported)
  - Acceleration: Apple Neural Engine (ANE) + Metal via MLX / PyTorch
- **Platform B (Windows 11 x64):**
  - Architecture: x86_64 Intel Core i7 12th+ Gen / AMD Ryzen 7 5000+ Series
  - Minimum Memory: 16 GB DDR4/DDR5
  - Acceleration: NVIDIA CUDA (RTX 3060+ with 8GB VRAM)
  - Audio Driver: Windows Audio Session API (WASAPI) Exclusive Mode
- **Platform C (Linux Ubuntu 22.04 LTS x64):**
  - Architecture: x86_64 Linux Kernel 6.5+
  - Audio Driver: PulseAudio 15+ / PipeWire 0.3+
  - Acceleration: NVIDIA CUDA 12.x / ROCm

---

## 2. Audio Subsystem Test Protocol

| Test ID | Subsystem | Test Objective | Pass Criteria |
|---|---|---|---|
| **AUD-01** | Microphone Ingestion | Verify 16 kHz 16-bit mono PCM capture | Chunk delivery every 20ms without buffer underruns |
| **AUD-02** | Acoustic Echo Cancellation | Verify suppression of assistant voice output | User utterance recognized during assistant speech; no self-echo |
| **AUD-03** | Precision Timer Alert | Verify alert audio does not trigger loop | Spoken alert does not re-trigger voice command |
| **AUD-04** | Idle Mute Reconnection | Verify microphone unmute after 45s idle | Speech buffered and recognized within 1.5s; no connection drop |
| **AUD-05** | TTS Phonetic Quality | Verify markdown and acronym normalization | URLs stripped; acronyms spoken clearly ("A-P-I") |

---

## 3. Vision & Multimodal Hardware Protocol

| Test ID | Subsystem | Test Objective | Pass Criteria |
|---|---|---|---|
| **VIS-01** | Screen Capture | Verify full display framebuffer capture | Capture completed within < 120ms; clean PNG stream |
| **VIS-02** | Camera Perception | Verify OpenCV video stream capture | 1080p stream at 30 FPS without frame tearing |
| **VIS-03** | Face & Gaze Tracking | Verify user presence detection | Face bounding box detected within 250ms of camera start |

---

## 4. Hardware Resource & Thermal Thresholds

| Operation State | Max CPU Usage | Max RAM Usage | GPU VRAM Target | Thermal Budget |
|---|---|---|---|---|
| **Background Idle (Listening)** | < 3% | < 450 MB | < 250 MB | Room Ambient |
| **Active Speech Processing** | < 12% | < 750 MB | < 600 MB | Normal fan curve |
| **Local LLM Inference (GGUF 7B)** | < 45% (or GPU) | < 5.8 GB | < 4.5 GB | Sustained load |
| **Continuous Browser Navigation** | < 20% | < 1.2 GB | < 500 MB | Moderate |

---

## 5. End-to-End Execution Procedure for QA Testers

1. **Clean Installation:**
   - Execute `./run.sh --diagnostics` to ensure all system dependencies, audio backends, and Python virtual environment libraries are resolved.
2. **Audio Calibration:**
   - Say: *"JARVIS, set a timer for 5 seconds for boiling eggs."*
   - Verify: When the timer expires, JARVIS speaks the alert.
   - Verify: JARVIS does NOT interpret its own alert as an instruction. No recurring timer should appear.
3. **Mute Tolerance Verification:**
   - Click the Mute button in the HUD.
   - Wait 45 seconds.
   - Click Unmute and immediately say: *"JARVIS, what is the current time?"*
   - Verify: JARVIS answers immediately without dropping the first word.
4. **File Resolution Verification:**
   - Say: *"Rahul ko latest downloaded file bhej do."*
   - Verify: JARVIS locates the file via Spotlight and prompts or prepares WhatsApp file dispatch without falling back to a text message.
5. **Security Isolation Verification:**
   - Attempt an owner command using an un-enrolled voice or guest session.
   - Verify: Action is denied with *"Owner authorization required."*
