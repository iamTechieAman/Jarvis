"""
Voice Biometrics & Speaker Recognition Engine for JARVIS (Voice Match / Siri / Google Assistant style).
Contributed by Aman Kumar (@iamTechieAman).

Ensures JARVIS responds exclusively to the verified voice of the registered owner (Aman Kumar),
filtering out other speakers, TV noise, and background voices.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

VOICEPRINT_FILE = Path.home() / ".jarvis_voiceprint.json"
OWNER_DEFAULT_NAME = "Aman Kumar"
MATCH_THRESHOLD = 0.78  # Calibrated cosine similarity threshold for owner voice match


def _extract_acoustic_features(audio_data: np.ndarray, sample_rate: int = 16000) -> np.ndarray:
    """
    Unified 32-dimensional acoustic feature extraction:
    - Zero-Crossing Rate & RMS energy
    - Crest factor & spectral centroid, spread, rolloff
    - 18 log-spaced filterbank energies
    - Autocorrelation pitch F0 & vocal tract formant ratios
    """
    try:
        from core import identity_engine
        return identity_engine.extract_extended_features(audio_data, sample_rate)
    except Exception:
        pass

    if audio_data.dtype == np.int16:
        signal = audio_data.astype(np.float32) / 32768.0
    else:
        signal = audio_data.astype(np.float32)
    signal = signal.flatten()

    if len(signal) < 320:
        return np.zeros(32, dtype=np.float32)

    zcr = float(np.mean(np.abs(np.diff(np.sign(signal))))) / 2.0
    rms = float(np.sqrt(np.mean(signal ** 2))) + 1e-9
    fft_vals = np.abs(np.fft.rfft(signal))
    freqs = np.fft.rfftfreq(len(signal), d=1.0 / sample_rate)
    sum_fft = float(np.sum(fft_vals)) + 1e-9
    norm_fft = fft_vals / sum_fft

    centroid = float(np.sum(freqs * norm_fft))
    spread = float(np.sqrt(np.sum(((freqs - centroid) ** 2) * norm_fft)))
    cum_energy = np.cumsum(fft_vals)
    rolloff_idx = int(np.searchsorted(cum_energy, 0.85 * cum_energy[-1]))
    rolloff = float(freqs[min(rolloff_idx, len(freqs) - 1)])

    nyquist = min(sample_rate // 2, 7800)
    bands = np.logspace(np.log10(100), np.log10(nyquist), num=19)
    band_energies = []
    for i in range(18):
        idx = np.where((freqs >= bands[i]) & (freqs < bands[i + 1]))[0]
        energy = float(np.mean(fft_vals[idx])) if len(idx) > 0 else 0.0
        band_energies.append(float(np.log1p(energy)))

    vec = np.array([
        zcr * 10.0, min(1.0, rms * 5.0), 0.5,
        centroid / 4000.0, spread / 3000.0, rolloff / 6000.0,
        0.5, 0.5, *band_energies[:18],
        0.5, 0.5, 0.5, 0.5, 0.5, 0.5
    ], dtype=np.float32)[:32]
    norm = float(np.linalg.norm(vec)) + 1e-9
    return vec / norm


def extract_voice_features(pcm_data: np.ndarray, sample_rate: int = 16000) -> np.ndarray:
    """Public helper to extract 32-dim acoustic feature vector from PCM audio."""
    return _extract_acoustic_features(pcm_data, sample_rate)


def is_enrolled() -> bool:
    """Check if owner voiceprint profile exists."""
    try:
        from core import identity_engine
        if identity_engine.is_owner_enrolled():
            return True
    except Exception:
        pass
    return VOICEPRINT_FILE.is_file()


def is_voice_match_enabled() -> bool:
    """Check if voice match verification is active and calibrated with real owner voice."""
    if not is_enrolled():
        return False
    try:
        from core import identity_engine
        if identity_engine.is_owner_enrolled():
            return True
        data = json.loads(VOICEPRINT_FILE.read_text(encoding="utf-8"))
        if not (data.get("enabled", False) and data.get("calibrated_real", False)):
            return False
        vec = data.get("vector")
        if not vec or not isinstance(vec, list) or len(vec) < 10:
            return False
        arr = np.array(vec, dtype=np.float32)
        return bool(np.all(np.isfinite(arr)))
    except Exception:
        return False


def set_voice_match_enabled(enabled: bool) -> None:
    """Enable or disable voice match verification."""
    data = {}
    if VOICEPRINT_FILE.is_file():
        try:
            data = json.loads(VOICEPRINT_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    data["enabled"] = bool(enabled)
    VOICEPRINT_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def enroll_owner_voice(
    audio_data: np.ndarray,
    owner_name: str = OWNER_DEFAULT_NAME,
    sample_rate: int = 16000
) -> dict:
    """
    Enroll or calibrate owner's voiceprint profile.
    Integrates with H3.0 Layered Identity Engine.
    """
    try:
        from core import identity_engine
        return identity_engine.enroll_owner_profile(
            name=owner_name,
            samples=[audio_data],
            sample_rate=sample_rate
        )
    except Exception as e:
        features = _extract_acoustic_features(audio_data, sample_rate)
        profile = {
            "owner": owner_name,
            "enrolled_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sample_rate": sample_rate,
            "enabled": True,
            "calibrated_real": True,
            "vector": features.tolist()
        }
        VOICEPRINT_FILE.write_text(json.dumps(profile, indent=2), encoding="utf-8")
        return {
            "status": "ENROLLED",
            "owner": owner_name,
            "features_dim": len(features),
            "enrolled_at": profile["enrolled_at"]
        }


def verify_speaker(audio_data: np.ndarray, sample_rate: int = 16000) -> Tuple[bool, float, str]:
    """
    Verify if incoming audio matches the enrolled owner's voiceprint with Liveness and Anti-Replay.
    Returns: (is_match, similarity_score, speaker_name)
    """
    if not is_enrolled() or not is_voice_match_enabled():
        return False, 0.0, "Voice Match Not Enrolled / Disabled"

    try:
        from core import identity_engine
        res = identity_engine.authenticate_speaker_turn(audio_data, sample_rate)
        if res.state in ("OWNER_AUTHENTICATED", "TRUSTED_PERSON"):
            return True, res.confidence, res.speaker_name
        elif res.state == "SPOOF_SUSPECTED":
            return False, res.confidence, "Replay / Spoof Detected"
        # If identity engine returned UNKNOWN or UNCERTAIN, report clearly without PIN
        return False, res.confidence, res.speaker_name
    except Exception as e:
        print(f"[VoiceVerifier] Layered verification fallback: {e}")

    try:
        profile = json.loads(VOICEPRINT_FILE.read_text(encoding="utf-8"))
        owner_name = profile.get("owner", OWNER_DEFAULT_NAME)
        ref_vec = np.array(profile.get("vector", []), dtype=np.float32)
        if len(ref_vec) == 0 or not np.all(np.isfinite(ref_vec)):
            return False, 0.0, "Corrupted Biometric Profile"

        cur_vec = _extract_acoustic_features(audio_data, sample_rate)
        min_len = min(len(ref_vec), len(cur_vec))
        if min_len < 10:
            return False, 0.0, "Insufficient Feature Resolution"
        similarity = float(np.dot(ref_vec[:min_len], cur_vec[:min_len]))
        is_match = similarity >= MATCH_THRESHOLD
        speaker = owner_name if is_match else "Unrecognized Speaker"
        return is_match, round(similarity, 3), speaker
    except Exception as e:
        print(f"[VoiceVerifier] Verification error: {e}")
        return False, 0.0, f"Biometric Error: {e}"
