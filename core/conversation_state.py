"""
core/conversation_state.py — Continuous Conversation State Machine for JARVIS Mark-LVIII
Contributed by Aman Kumar (@iamTechieAman).

Implements the formal conversational lifecycle:
    IDLE → WAKE_WORD_DETECTED → LISTENING → PROCESSING → SPEAKING → WAITING_FOR_FOLLOWUP → LISTENING

Features:
- Multi-turn continuous conversation without repeating wake-word ("Jarvis")
- Configurable follow-up timeout window (default 6.0 seconds)
- Automated transition back to IDLE upon conversational inactivity or explicit exit phrases
- Anti-overlap protection preventing simultaneous playback and listening collisions
- Full-duplex barge-in state transition (SPEAKING → LISTENING)
- Thread-safe state transitions and observable transition listeners
"""
from __future__ import annotations

import logging
import threading
import time
from enum import Enum
from typing import Callable, Dict, List, Optional, Set

logger = logging.getLogger("jarvis.conversation_state")


class ConversationState(str, Enum):
    IDLE                 = "IDLE"
    WAKE_WORD_DETECTED   = "WAKE_WORD_DETECTED"
    LISTENING            = "LISTENING"
    PROCESSING           = "PROCESSING"
    SPEAKING             = "SPEAKING"
    WAITING_FOR_FOLLOWUP = "WAITING_FOR_FOLLOWUP"


# Exit / goodbye phrases that voluntarily terminate continuous conversation
EXIT_CONVERSATION_PHRASES: Set[str] = {
    "that's all", "thats all", "that is all",
    "bye", "goodbye", "bye jarvis", "good night",
    "go to sleep", "sleep now", "stop listening",
    "bas itna hi", "khatam karo", "chup ho jao", "so jao",
    "thanks that's it", "thank you that is all", "alvida"
}


class ConversationStateMachine:
    """
    Manages the live conversational flow and continuous follow-up window.
    Thread-safe and observable via listener callbacks.
    """

    def __init__(
        self,
        followup_timeout: float = 6.0,
        on_state_change: Optional[Callable[[ConversationState, ConversationState, str], None]] = None,
        logger_func: Optional[Callable[[str], None]] = None
    ):
        self._state = ConversationState.IDLE
        self._followup_timeout = followup_timeout
        self._lock = threading.RLock()
        self._listeners: List[Callable[[ConversationState, ConversationState, str], None]] = []
        if on_state_change:
            self._listeners.append(on_state_change)
        self._logger = logger_func or (lambda m: logger.info(f"[ConvState] {m}"))

        self._last_state_change_time = time.monotonic()
        self._followup_deadline: Optional[float] = None
        self._turn_count: int = 0
        self._session_start_time: float = time.monotonic()

    @property
    def state(self) -> ConversationState:
        with self._lock:
            return self._state

    @property
    def is_idle(self) -> bool:
        with self._lock:
            return self._state == ConversationState.IDLE

    @property
    def is_listening(self) -> bool:
        with self._lock:
            return self._state in (ConversationState.LISTENING, ConversationState.WAITING_FOR_FOLLOWUP)

    @property
    def is_speaking(self) -> bool:
        with self._lock:
            return self._state == ConversationState.SPEAKING

    @property
    def is_followup_active(self) -> bool:
        with self._lock:
            if self._state == ConversationState.WAITING_FOR_FOLLOWUP:
                if self._followup_deadline and time.monotonic() <= self._followup_deadline:
                    return True
            return False

    @property
    def turn_count(self) -> int:
        with self._lock:
            return self._turn_count

    @property
    def followup_timeout(self) -> float:
        return self._followup_timeout

    def set_followup_timeout(self, seconds: float) -> None:
        with self._lock:
            self._followup_timeout = max(0.01, float(seconds))
            if self._state == ConversationState.WAITING_FOR_FOLLOWUP and self._followup_deadline:
                self._followup_deadline = time.monotonic() + self._followup_timeout

    def add_listener(self, callback: Callable[[ConversationState, ConversationState, str], None]) -> None:
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[ConversationState, ConversationState, str], None]) -> None:
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def transition_to(self, new_state: ConversationState, reason: str = "") -> bool:
        """
        Executes a validated state transition and notifies all registered listeners.
        """
        with self._lock:
            old_state = self._state
            if old_state == new_state:
                return True

            self._state = new_state
            now = time.monotonic()
            self._last_state_change_time = now

            if new_state == ConversationState.WAITING_FOR_FOLLOWUP:
                self._followup_deadline = now + self._followup_timeout
            elif new_state != ConversationState.WAITING_FOR_FOLLOWUP:
                self._followup_deadline = None

            if new_state == ConversationState.LISTENING and old_state in (
                ConversationState.IDLE, ConversationState.WAKE_WORD_DETECTED
            ):
                self._turn_count = 1
                self._session_start_time = now
            elif new_state == ConversationState.LISTENING and old_state == ConversationState.WAITING_FOR_FOLLOWUP:
                self._turn_count += 1

            self._logger(f"Transition: {old_state.value} → {new_state.value} ({reason}) [Turn {self._turn_count}]")

            # Notify listeners outside the state mutation
            listeners = list(self._listeners)

        for listener in listeners:
            try:
                listener(old_state, new_state, reason)
            except Exception as e:
                logger.error(f"[ConvState] Listener error: {e}")

        return True

    # ── High-Level Lifecycle Events ──────────────────────────────────────────

    def on_wake_word(self, wake_phrase: str = "Jarvis") -> bool:
        """Wake word heard: transition to WAKE_WORD_DETECTED then LISTENING."""
        with self._lock:
            self.transition_to(ConversationState.WAKE_WORD_DETECTED, reason=f"wake_word '{wake_phrase}'")
            return self.transition_to(ConversationState.LISTENING, reason="mic open for speech")

    def on_user_speech_start(self) -> bool:
        """User started speaking."""
        with self._lock:
            if self._state == ConversationState.SPEAKING:
                # Barge-in: user interrupted JARVIS
                return self.transition_to(ConversationState.LISTENING, reason="user barge-in interruption")
            elif self._state in (ConversationState.WAITING_FOR_FOLLOWUP, ConversationState.WAKE_WORD_DETECTED):
                return self.transition_to(ConversationState.LISTENING, reason="user speech resumed")
            elif self._state == ConversationState.IDLE:
                # Speech detected without wake word
                return False
            return True

    def on_user_speech_end(self, user_transcript: str = "") -> bool:
        """User finished speaking their turn."""
        with self._lock:
            clean_text = user_transcript.lower().strip()
            # Check for voluntary conversational exit phrases
            if any(phrase in clean_text for phrase in EXIT_CONVERSATION_PHRASES):
                self._logger(f"Exit phrase detected in: '{user_transcript}' — ending conversation.")
                return self.transition_to(ConversationState.IDLE, reason="user ended conversation")

            return self.transition_to(ConversationState.PROCESSING, reason="processing query")

    def on_response_ready(self) -> bool:
        """Model response generated; preparing playback."""
        with self._lock:
            return self.transition_to(ConversationState.PROCESSING, reason="response ready")

    def on_tts_start(self) -> bool:
        """Audio playback started."""
        with self._lock:
            return self.transition_to(ConversationState.SPEAKING, reason="tts playback started")

    def on_tts_end(self) -> bool:
        """Audio playback completed: enter WAITING_FOR_FOLLOWUP."""
        with self._lock:
            if self._state == ConversationState.SPEAKING:
                return self.transition_to(
                    ConversationState.WAITING_FOR_FOLLOWUP,
                    reason=f"waiting for follow-up ({self._followup_timeout}s window)"
                )
            return True

    def check_followup_timeout(self) -> bool:
        """
        Polled periodically. If follow-up window expired without speech,
        return to IDLE cleanly.
        """
        with self._lock:
            if self._state == ConversationState.WAITING_FOR_FOLLOWUP and self._followup_deadline:
                if time.monotonic() > self._followup_deadline:
                    self._logger("Follow-up timeout expired — returning to IDLE.")
                    return self.transition_to(ConversationState.IDLE, reason="follow-up timeout")
            return False

    def on_interrupt(self) -> bool:
        """Explicit interruption event."""
        with self._lock:
            return self.transition_to(ConversationState.LISTENING, reason="interrupted")

    def on_sleep(self, reason: str = "manual") -> bool:
        """Explicit sleep command."""
        with self._lock:
            return self.transition_to(ConversationState.IDLE, reason=reason)

    def get_telemetry(self) -> Dict[str, any]:
        with self._lock:
            rem_followup = 0.0
            if self._state == ConversationState.WAITING_FOR_FOLLOWUP and self._followup_deadline:
                rem_followup = max(0.0, self._followup_deadline - time.monotonic())

            return {
                "state": self._state.value,
                "turn_count": self._turn_count,
                "followup_timeout_seconds": self._followup_timeout,
                "remaining_followup_seconds": round(rem_followup, 2),
                "is_continuous_active": self.is_listening,
                "session_uptime_seconds": round(time.monotonic() - self._session_start_time, 1)
            }


# Global Singleton for JARVIS
_conversation_state_machine: Optional[ConversationStateMachine] = None


def get_conversation_state_machine() -> ConversationStateMachine:
    global _conversation_state_machine
    if _conversation_state_machine is None:
        _conversation_state_machine = ConversationStateMachine()
    return _conversation_state_machine
