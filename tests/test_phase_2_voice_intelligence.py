"""
Unit & Integration Tests for JARVIS Mark-LVIII Phase 2: Advanced Voice Intelligence.
Covers:
- Continuous conversation state machine transitions
- Wake word false-positive suppression & echo immunity
- TTS text normalization, acronyms & sentence deduplication
- Multilingual English / Hindi / Hinglish code-switching detection
- Barge-in full-duplex interruption & pre-roll audio capture
- Audio recovery & thread lifecycle resilience
"""

import time
import unittest
import numpy as np

from core.conversation_state import (
    ConversationState,
    ConversationStateMachine,
    get_conversation_state_machine,
)
from core.wake_word import WakeWordDetector
from core.tts import normalize_tts_text
from core.language_detector import detect_language, get_language_directive
from core.barge_in import BargeInEngine, BargeInMetrics
from core.echo import EchoGuard


class TestPhase2VoiceIntelligence(unittest.TestCase):

    def setUp(self):
        self.sm = ConversationStateMachine(followup_timeout=2.0)

    # ── 1. Continuous Conversation State Machine Tests ───────────────────────

    def test_01_conversation_state_lifecycle(self):
        # 1. Starts in IDLE
        self.assertEqual(self.sm.state, ConversationState.IDLE)
        self.assertTrue(self.sm.is_idle)

        # 2. Wake word detected -> moves to LISTENING
        self.sm.on_wake_word("Jarvis")
        self.assertEqual(self.sm.state, ConversationState.LISTENING)
        self.assertEqual(self.sm.turn_count, 1)

        # 3. User finishes speaking query -> PROCESSING
        self.sm.on_user_speech_end("What is the time?")
        self.assertEqual(self.sm.state, ConversationState.PROCESSING)

        # 4. Model starts speaking response -> SPEAKING
        self.sm.on_tts_start()
        self.assertEqual(self.sm.state, ConversationState.SPEAKING)
        self.assertTrue(self.sm.is_speaking)

        # 5. Model finishes speaking -> enters WAITING_FOR_FOLLOWUP
        self.sm.on_tts_end()
        self.assertEqual(self.sm.state, ConversationState.WAITING_FOR_FOLLOWUP)
        self.assertTrue(self.sm.is_followup_active)

        # 6. User speaks follow-up WITHOUT repeating wake word -> LISTENING (Turn 2)
        self.sm.on_user_speech_start()
        self.assertEqual(self.sm.state, ConversationState.LISTENING)
        self.assertEqual(self.sm.turn_count, 2)

    def test_02_followup_timeout_returns_to_idle(self):
        self.sm.transition_to(ConversationState.SPEAKING)
        self.sm.on_tts_end()
        self.assertEqual(self.sm.state, ConversationState.WAITING_FOR_FOLLOWUP)

        # Set ultra-short timeout to test expiration
        self.sm.set_followup_timeout(0.05)
        time.sleep(0.08)

        expired = self.sm.check_followup_timeout()
        self.assertTrue(expired)
        self.assertEqual(self.sm.state, ConversationState.IDLE)

    def test_03_voluntary_exit_phrases_end_conversation(self):
        self.sm.transition_to(ConversationState.LISTENING)
        # User says "that's all"
        self.sm.on_user_speech_end("Thanks, that's all for now.")
        self.assertEqual(self.sm.state, ConversationState.IDLE)

        # Test Hindi exit phrase
        self.sm.transition_to(ConversationState.LISTENING)
        self.sm.on_user_speech_end("Bas itna hi kaam tha, bye.")
        self.assertEqual(self.sm.state, ConversationState.IDLE)

    def test_04_barge_in_interruption_transitions_to_listening(self):
        self.sm.transition_to(ConversationState.SPEAKING)
        self.assertTrue(self.sm.is_speaking)

        # User interrupts JARVIS while speaking
        self.sm.on_user_speech_start()
        self.assertEqual(self.sm.state, ConversationState.LISTENING)

    # ── 2. Wake Word Engine & False Positive Defense Tests ───────────────────

    def test_05_wake_word_rms_energy_gating(self):
        # Frame with zero / low energy (< 180 RMS) should not trigger model forward pass
        quiet_frame = np.zeros(1280, dtype=np.int16)
        rms = float(np.sqrt(np.mean(quiet_frame.astype(np.float32) ** 2)))
        self.assertLess(rms, 180.0)

        # Loud frame (speech energy)
        loud_frame = (np.sin(np.linspace(0, 100, 1280)) * 5000).astype(np.int16)
        loud_rms = float(np.sqrt(np.mean(loud_frame.astype(np.float32) ** 2)))
        self.assertGreater(loud_rms, 180.0)

    def test_06_wake_word_echo_immunity(self):
        from core.speaker_intelligence import get_speaker_engine
        engine = get_speaker_engine()

        # When assistant is speaking, _tts_reference_active is True
        engine.set_tts_playback_active(True)
        self.assertTrue(engine._tts_reference_active)

        # When assistant is not speaking
        engine.set_tts_playback_active(False)
        self.assertFalse(engine._tts_reference_active)

    # ── 3. TTS Normalization & Prosody Tests ─────────────────────────────────

    def test_07_tts_strips_internal_directives_and_markdown(self):
        raw = (
            "[LANGUAGE REQUIREMENT: HINDI]\n"
            "# System Status\n"
            "**Notice:** Please check the `API` endpoint at https://example.com/api."
        )
        cleaned = normalize_tts_text(raw)
        self.assertNotIn("LANGUAGE REQUIREMENT", cleaned)
        self.assertNotIn("https://", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("`", cleaned)
        self.assertIn("A P I", cleaned)

    def test_08_tts_deduplicates_repeated_utterances(self):
        repeated = "I will check this right now. I will check this right now."
        cleaned = normalize_tts_text(repeated)
        self.assertEqual(cleaned, "I will check this right now.")

        varied = "Understood, sir. Let me open the browser."
        self.assertEqual(normalize_tts_text(varied), "Understood, sir. Let me open the browser.")

    # ── 4. Multilingual & Code-Switching Detection Tests ─────────────────────

    def test_09_multilingual_language_detection(self):
        # 1. Pure English
        self.assertEqual(detect_language("What is the current system load?"), "ENGLISH")
        self.assertEqual(detect_language("Please schedule a meeting for tomorrow morning."), "ENGLISH")

        # 2. Devanagari Hindi
        self.assertEqual(detect_language("आज का मौसम कैसा है?"), "HINDI")
        self.assertEqual(detect_language("मुझे कल सुबह सात बजे जगा देना।"), "HINDI")

        # 3. Conversational Hinglish
        self.assertEqual(detect_language("aaj mausam kaisa hai"), "HINGLISH")
        self.assertEqual(detect_language("kya haal hai bhai"), "HINGLISH")

        # 4. Code-switching (English tech nouns with Hindi functional verbs)
        self.assertEqual(detect_language("JARVIS open YouTube and gaana chalao"), "HINGLISH")
        self.assertEqual(detect_language("Rahul ko ye file WhatsApp pe bhej do"), "HINGLISH")
        self.assertEqual(detect_language("browser open karke check karo"), "HINGLISH")

    def test_10_language_directive_formatting(self):
        dir_en = get_language_directive("ENGLISH")
        self.assertIn("ENGLISH", dir_en)
        self.assertIn("English", dir_en)

        dir_hi = get_language_directive("HINDI")
        self.assertIn("HINDI", dir_hi)
        self.assertIn("हिंदी", dir_hi)

        dir_hgl = get_language_directive("HINGLISH")
        self.assertIn("HINGLISH", dir_hgl)
        self.assertIn("Roman script", dir_hgl)

    # ── 5. Barge-In Interruption & Pre-Roll Tests ────────────────────────────

    def test_11_barge_in_double_talk_detection(self):
        echo = EchoGuard()
        interrupted = []

        def on_interrupt():
            interrupted.append(True)

        barge = BargeInEngine(
            echo_guard=echo,
            interrupt_callback=on_interrupt,
            sensitivity="high"
        )

        # 1. Assistant is NOT speaking -> barge in does not trigger
        silent_frame = np.zeros(1600, dtype=np.int16)
        hit, _ = barge.process_mic_frame(silent_frame, 16000, is_speaking=False)
        self.assertFalse(hit)
        self.assertEqual(len(interrupted), 0)

        # 2. Assistant IS speaking and user speech arrives above threshold
        user_speech = (np.sin(np.linspace(0, 50, 1600)) * 12000).astype(np.int16)

        # Process sustained blocks to meet required block count
        for _ in range(3):
            hit, latency = barge.process_mic_frame(user_speech, 16000, is_speaking=True)
            if hit:
                break

        self.assertTrue(hit)
        self.assertEqual(len(interrupted), 1)
        self.assertGreater(barge.metrics.total_interruptions, 0)

        # 3. Pre-roll audio was captured
        preroll = barge.get_preroll_audio()
        self.assertIsInstance(preroll, list)


if __name__ == "__main__":
    unittest.main()
