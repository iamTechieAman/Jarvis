# JARVIS MARK-LVIII PHASE 2: HARDWARE INTEGRATION & TEST PLAN
**Release Target:** JARVIS Mark-LVIII (58.0)  
**Discipline:** Acoustic DSP, Physical Voice Processing & Hardware QA  
**Date:** November 28, 2026  

---

## 1. Physical Hardware Test Matrix

| Test ID | Subsystem | Physical Test Protocol | Expected Real-World Behavior |
|---|---|---|---|
| **HW-V01** | Wake Word Noise Immunity | Play television news or podcast at 65 dB SPL 2 meters from MacBook microphone for 10 minutes while JARVIS is sleeping. | 0 false wake-word activations. Wake-word engine remains in IDLE/SLEEPING. |
| **HW-V02** | Continuous Follow-Up | Say: *"Hey Jarvis, what is the weather in Bangalore?"* Wait for JARVIS to answer. Immediately say: *"And what about Delhi?"* without saying Jarvis. | JARVIS listens immediately in follow-up window and answers the Delhi inquiry without requiring the wake word. |
| **HW-V03** | Continuous Exit | In follow-up state, say: *"Thanks, that's all."* | JARVIS speaks acknowledgment and returns to SLEEPING state. |
| **HW-V04** | Speaker Echo Immunity | Increase laptop speaker volume to 80%. Ask JARVIS to explain quantum computing (lengthy answer). Observe microphone stream. | JARVIS does not interrupt itself or trigger self-talk loops from its own loud speaker output. |
| **HW-V05** | Physical Barge-In Interruption | While JARVIS is reciting a paragraph, speak at conversational volume: *"Wait, stop."* | JARVIS audio cuts off within < 300ms, and JARVIS enters LISTENING state. |
| **HW-V06** | Multilingual Code-Switching | Say: *"JARVIS, Rahul ko ye file WhatsApp pe bhej do."* Then say: *"Mausam kaisa hai aaj?"* | JARVIS detects Hinglish and responds in natural conversational Hinglish/Hindi rather than forcing English. |
| **HW-V07** | Microphone Hot-Unplug Recovery | While JARVIS is listening, unplug USB headset/microphone. | Application does NOT crash. Activity log reports *"Audio input interrupted — recovering..."*, falls back to system default built-in mic, and resumes listening. |
| **HW-V08** | Speaker Hot-Unplug Recovery | While JARVIS is speaking, unplug external 3.5mm/USB speaker. | Output stream handles write failure gracefully, re-routes to built-in speaker without crashing event loop. |

---

## 2. Simulated vs. Physical Test Verification Disclosure

- **Automated/Simulated Coverage (Verified in Test Suite):**
  - State machine transitions (`core/conversation_state.py`)
  - Double-talk mathematical thresholding (`core/barge_in.py`)
  - VAD energy threshold gating ($< 180$ RMS)
  - String & regex TTS text normalization
  - Language detection heuristics & directive injection
  - In-memory pre-roll queue buffering
- **Requires Physical Hardware & Human Testing:**
  - Real room acoustics and multi-path reverberation.
  - Non-linear loudspeaker distortion at high volume.
  - Physical microphone polar pattern response.
  - Real human pitch variations and background chatter.
