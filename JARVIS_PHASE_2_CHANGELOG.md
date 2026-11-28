# JARVIS MARK-LVIII PHASE 2: ADVANCED VOICE INTELLIGENCE CHANGELOG
**Release Target:** JARVIS Mark-LVIII (58.0)  
**Date:** November 28, 2026  
**Status:** COMPLETE (178/178 Tests Passing)  

---

## [58.0.0-phase2] - 2026-11-28

### 🗣️ Continuous Conversation State Machine
- **New Module:** Created [core/conversation_state.py](file:///Users/amankumar/Downloads/Jarvise/core/conversation_state.py).
  - Implements formal conversational flow: `IDLE → WAKE_WORD_DETECTED → LISTENING → PROCESSING → SPEAKING → WAITING_FOR_FOLLOWUP → LISTENING`.
  - Supports configurable 6.0-second follow-up window allowing continuous multi-turn conversations without wake-word repetition.
  - Automatic conversational exit on voluntary goodbye/dismissal phrases (*"that's all"*, *"bye"*, *"bas itna hi"*, *"so jao"*).
  - Thread-safe transition locking (`threading.RLock`) with observable transition listener callbacks.
- **Integration in [main.py](file:///Users/amankumar/Downloads/Jarvise/main.py):**
  - Wired `ConversationStateMachine` to `wake()`, `sleep()`, `interrupt()`, `set_speaking()`, and `_run_sleep_watch()`.
  - Continuous conversation keeps mic open during follow-up window without requiring "Jarvis".

### 🎙️ Wake-Word Engine Hardening
- **Enhanced [core/wake_word.py](file:///Users/amankumar/Downloads/Jarvise/core/wake_word.py):**
  - **Acoustic Energy Pre-Check:** Frames below 180 RMS (silence / room hum) bypass the heavy ONNX forward pass, saving CPU and eliminating idle false activations.
  - **Speaker Echo Immunity:** Synchronized with `SpeakerIntelligenceEngine._tts_reference_active` to ignore wake phrases during active assistant TTS playback.
  - **Debounce Window:** 1.2-second debounce prevents rapid duplicate triggers from a single spoken phrase.
  - **Thread Self-Healing:** Added `is_alive()` health monitoring and `restart()` method for automated thread recovery after audio buffer interruptions.

### 🔊 Human-Like TTS & Prosody Normalization
- **Enhanced [core/tts.py](file:///Users/amankumar/Downloads/Jarvise/core/tts.py):**
  - **Sentence Deduplication:** Eliminates consecutive identical sentences or clauses (e.g. *"I will check this. I will check this."*).
  - **Syntax & Directive Stripping:** Strips model artifacts (`[LANGUAGE REQUIREMENT: ...]`, `[VISION_ACTIVE]`, `[SECURITY]`, `SYS:`, `call:`) so internal prompts are never spoken aloud.
  - **Phonetic Acronyms:** Expands technical acronyms into spelled-out equivalents (`A P I`, `G U I`, `S Q L`, `JSON` -> `jay-son`, `P D F`, `mac O S`, `eye O S`).
  - **Conversational Breathing Pauses:** Cleans erratic punctuation (`???`, `!!!`, `...`) into standard punctuation to ensure natural prosody and breathing pauses.

### 🌐 Multilingual & Code-Switching Intelligence
- **Enhanced [core/language_detector.py](file:///Users/amankumar/Downloads/Jarvise/core/language_detector.py):**
  - **Code-Switching Support:** Accurately classifies mixed English-Hindi sentences (e.g. *"JARVIS open YouTube and gaana chalao"*, *"Rahul ko ye file WhatsApp pe bhej do"*).
  - **Expanded Hinglish Lexicon:** Added conversational particles (`arre`, `achha`, `theek hai`, `suno`, `ruko`, `kripya`, `shukriya`, `dhanyawad`, `namaste`).
  - **Dynamic Language Directives:** Generates turn-by-turn directives for English, Hindi, and Hinglish so JARVIS never forces English when Hindi/Hinglish is spoken.

### 🛡️ Audio Stream Recovery & Hardware Resilience
- **Enhanced [main.py](file:///Users/amankumar/Downloads/Jarvise/main.py):**
  - **Microphone Auto-Recovery:** Wrapped `_listen_audio` stream initialization in an auto-recovery retry loop with exponential backoff (1.0s to 8.0s), allowing hot-plugging of USB microphones without application restart.
  - **Speaker Stream Protection:** Handled output audio buffer write errors gracefully without killing the audio playback task.

---

## Verification & Test Metrics
- **New Phase 2 Test Suite:** [tests/test_phase_2_voice_intelligence.py](file:///Users/amankumar/Downloads/Jarvise/tests/test_phase_2_voice_intelligence.py) (11/11 tests passing).
- **Total Test Suites:** 23
- **Total Unit Tests Executed:** 178
- **Pass Rate:** 100% (178 Passed, 0 Failed, 0 Errors)
- **Execution Time:** 47.091s
