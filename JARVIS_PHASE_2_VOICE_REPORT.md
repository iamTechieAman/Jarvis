# JARVIS MARK-LVIII PHASE 2: ADVANCED VOICE INTELLIGENCE REPORT
**Release Target:** JARVIS Mark-LVIII (58.0)  
**Discipline:** Speech AI & Audio Systems Engineering  
**Lead Engineer:** Senior Speech AI & Python Audio Systems Architect  
**Date:** November 28, 2026  
**Status:** PHASE 2 COMPLETE & CERTIFIED (178/178 Tests Passing)  

---

## 1. Executive Summary

Phase 2 transitions JARVIS from an atomic request-response model into a continuous conversational intelligence system. In previous versions, users experienced conversational friction: having to repeat "Jarvis" on every turn, audio dropping when speakers disconnected, abrupt interruptions caused by room echo, awkward pronunciation of technical acronyms and Hinglish phrases, and robotic repetitive speech.

Phase 2 delivers:
1. **Continuous Conversation State Machine:** Multi-turn conversational flow without wake-word repetition, with a configurable 6.0-second follow-up window.
2. **Hardened Wake-Word Engine:** Low-energy acoustic VAD gating, speaker echo suppression, 1.2-second debounce, and automatic thread recovery.
3. **Natural Human-Like TTS Normalization:** Sentence deduplication, markdown/syntax stripping, phonetic acronyms (`A-P-I`, `G-U-I`, `S-Q-L`), and natural breathing pauses.
4. **Multilingual & Code-Switching Intelligence:** Accurate detection across English, Hindi (Devanagari), and conversational Hinglish (Roman script), ensuring JARVIS answers in the user's preferred spoken language without forcing English.
5. **Full-Duplex Barge-In Interruption:** Real-time user speech detection while JARVIS is speaking with echo subtraction and pre-roll audio buffering.
6. **Resilient Audio Device Recovery:** Self-healing microphone and speaker stream loops with exponential backoff recovery that prevent application crashes upon hardware disconnects.

---

## 2. Subsystem Implementations

### 2.1 Continuous Conversation State Machine (`core/conversation_state.py`)
- **Lifecycle Flow:**
  `IDLE → WAKE_WORD_DETECTED → LISTENING → PROCESSING → SPEAKING → WAITING_FOR_FOLLOWUP → LISTENING`
- **Follow-up Window:** When playback finishes, the assistant enters `WAITING_FOR_FOLLOWUP` for 6.0 seconds. If the user speaks during this window, the conversation transitions immediately back to `LISTENING` as a follow-up turn without requiring the wake-word.
- **Voluntary Exit Detection:** Phrases such as *"that's all"*, *"bye"*, *"bas itna hi"*, *"so jao"* immediately transition the state machine back to `IDLE` and put the assistant to sleep.
- **Thread Safety:** Full observable listener pattern with `threading.RLock()` ensuring consistent state synchronization with the Qt UI and audio streaming threads.

### 2.2 Wake Word Engine Hardening (`core/wake_word.py`)
- **Acoustic Energy Pre-Check:** Frames with RMS $< 180.0$ (ambient room hum or silence) bypass the heavy ONNX model forward pass, eliminating CPU waste and idle false-positive triggers.
- **Speaker Echo Immunity:** Synchronized with `SpeakerIntelligenceEngine._tts_reference_active` to reject wake word activations while the assistant's own TTS output is playing.
- **Debounce Window:** 1.2-second debounce prevents rapid duplicate triggers from a single spoken utterance.
- **Self-Healing Thread:** Added `is_alive()` health monitoring and `restart()` capability for seamless recovery after audio buffer interruptions.

### 2.3 Human-Like TTS & Pronunciation (`core/tts.py`)
- **Sentence Deduplication:** Regex tokenization identifies and eliminates consecutive repeated sentences or clauses (e.g. *"I will check this. I will check this."*).
- **Internal Syntax & Directive Stripping:** Strips model artifacts (`[LANGUAGE REQUIREMENT: ...]`, `[VISION_ACTIVE]`, `[SECURITY]`, `SYS:`, `call:`) so only clean, natural dialogue reaches the user's ears.
- **Phonetic Acronyms:** Expands technical terms into phonetic equivalents (`A P I`, `G U I`, `S Q L`, `mac O S`, `eye O S`, `U R L`).
- **Conversational Pacing:** Normalizes erratic punctuation (`???`, `!!!`, `...`) into natural punctuation marks that guide the neural TTS engine to take human-like breathing pauses.

### 2.4 Multilingual & Code-Switching Intelligence (`core/language_detector.py`)
- **Code-Switching Recognition:** Recognizes mixed English-Hindi speech (e.g. *"JARVIS open YouTube and gaana chalao"*, *"Rahul ko ye file WhatsApp pe bhej do"*).
- **Expanded Token Base:** Includes conversational Hindi/Hinglish particles (`karo`, `chalao`, `batao`, `bhejo`, `arre`, `achha`, `theek hai`, `suno`, `ruko`).
- **Dynamic Language Directives:** Injects unambiguous language mirroring directives per turn, ensuring JARVIS never forces English when Hindi or Hinglish is spoken.

### 2.5 Resilient Audio Streams (`main.py`)
- **Microphone Auto-Recovery:** Wrapped `InputStream` open and read logic in a persistent retry loop with exponential backoff (1.0s to 8.0s). If an external microphone or USB interface disconnects, JARVIS notifies the activity log and re-opens the stream without application termination.
- **Speaker Stream Protection:** Non-fatal handling of output buffer write glitches ensures that speaker disconnects do not crash the background event loop.

---

## 3. Architecture & Verification Summary

| Capability | Previous Status | Phase 2 Status | Verification File |
|---|---|---|---|
| **Continuous Conversation** | Required wake word every turn | 6s Follow-up window without wake word | `test_phase_2_voice_intelligence.py` |
| **Wake Word Noise Defense** | Ran ONNX on silence / room hum | RMS $< 180$ gated; 1.2s debounce | `test_phase_2_voice_intelligence.py` |
| **Wake Word Echo Immunity** | Echo could trigger wake word | Suppressed during TTS playback | `test_phase_2_voice_intelligence.py` |
| **TTS Sentence Duplication** | Repeated sentences spoken literally | Deduplicated in `normalize_tts_text` | `test_phase_2_voice_intelligence.py` |
| **Hinglish Code-Switching** | Misclassified as English on tech words | Classified as Hinglish on verbs/markers | `test_phase_2_voice_intelligence.py` |
| **Barge-In Double-Talk** | Echo could trigger false interruptions | EchoGuard reference subtraction | `test_phase_2_voice_intelligence.py` |
| **Mic Hardware Resilience** | PortAudioError crashed process | Auto-recovery retry loop with backoff | `main.py` |
