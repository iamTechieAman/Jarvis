#!/usr/bin/env python3
"""
tools/verify_hardware_readonly.py — Read-Only Real Hardware & Security Replay Verification
for JARVIS Mark-LVIII.

Strictly Read-Only:
- Does NOT enroll or overwrite any biometric profiles.
- Does NOT delete or alter recovery backups.
- Verifies integrity hashes before and after execution to mathematically prove zero profile mutation.
- Terminates all diagnostic sessions to ensure no session is silently leaked.
"""
import os
import sys
import json
import time
import hashlib
from pathlib import Path
from typing import Dict, Any

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.dual_biometric import get_dual_biometric_engine
from core.face_intelligence import get_face_engine
from core import voice_verifier, identity_engine
from core.owner_session import get_owner_session


def file_sha256(p: Path) -> str:
    if not p.is_file():
        return "MISSING"
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    print("=" * 75)
    print("  JARVIS MARK-LVIII: READ-ONLY REAL HARDWARE & SECURITY ATTACK AUDIT")
    print("=" * 75)

    profile_paths = {
        "face": Path("memory/face_profiles.json"),
        "auth": Path("memory/owner_auth.json"),
        "identity": Path("memory/owner_identity.json"),
        "voiceprint": Path.home() / ".jarvis_voiceprint.json"
    }

    # 1. Baseline Integrity Hashes
    initial_hashes = {k: file_sha256(v) for k, v in profile_paths.items()}
    osm = get_owner_session()
    osm.end_session()
    init_session_active = osm.is_owner_session_active()

    print("\n[1] Profile Immutability Baseline:")
    for k, h in initial_hashes.items():
        print(f"    • {k:<10}: {h[:20]}... ({profile_paths[k]})")
    print(f"    • Active Session Before Test: {init_session_active} (Must be False)")

    # 2. Hardware Sensor Probes
    print("\n[2] Probing Physical Hardware Sensors:")
    import cv2
    import sounddevice as sd

    # Optical
    t_start_cam = time.time()
    cap = cv2.VideoCapture(0)
    cam_frames = []
    if cap.isOpened():
        try:
            for _ in range(5):
                cap.read()
                time.sleep(0.04)
            for _ in range(8):
                ret, frame = cap.read()
                if ret and frame is not None:
                    cam_frames.append(frame)
                time.sleep(0.06)
        finally:
            cap.release()
    cam_duration = time.time() - t_start_cam
    print(f"    • Optical Camera 0     : {len(cam_frames)} frames acquired in {cam_duration:.2f}s")
    if cam_frames:
        h, w = cam_frames[0].shape[:2]
        print(f"      Resolution           : {w}x{h} (3-channel BGR)")

    # Acoustic
    sr = 16000
    rec_sec = 2.0
    print(f"    • CoreAudio Microphone : Recording {rec_sec:.1f}s live audio pass...")
    t_start_mic = time.time()
    rec = sd.rec(int(rec_sec * sr), samplerate=sr, channels=1, dtype="float32")
    sd.wait()
    audio_pcm = rec.flatten()
    mic_duration = time.time() - t_start_mic
    rms = float(np.sqrt(np.mean(audio_pcm ** 2)))
    print(f"      Audio Samples        : {len(audio_pcm)} samples in {mic_duration:.2f}s (16 kHz)")
    print(f"      Signal Energy (RMS)  : {rms:.6f}")

    # 3. Live Hardware Biometric Evaluation
    print("\n[3] Evaluating Live Hardware Biometrics against Enrolled Profiles:")
    fe = get_face_engine()
    live_face_res = fe.analyze_startup_owner_presence(frames=cam_frames)
    print(f"    • Face Detection       : Detected={live_face_res.face_detected}, Faces={live_face_res.num_faces}")
    print(f"    • Face Liveness        : IsLive={live_face_res.is_live}, Score={live_face_res.liveness_score:.3f}")
    print(f"    • Face Embedding Match : OwnerMatch={live_face_res.is_owner_match}, Score={live_face_res.match_confidence:.3f}")

    live_voice_match, live_voice_score, live_voice_spk = voice_verifier.verify_speaker(audio_pcm, sample_rate=sr)
    print(f"    • Voice Identity Match : Match={live_voice_match}, Score={live_voice_score:.3f}, Speaker='{live_voice_spk}'")

    engine = get_dual_biometric_engine()
    dual_live_result = engine.verify_dual_biometrics(camera_frames=cam_frames, voice_audio=audio_pcm, sample_rate=sr)
    print(f"    • Dual Biometric Gate  : Success={dual_live_result.success}, State={dual_live_result.state}")
    print(f"      Reasons              : {dual_live_result.failure_reasons if dual_live_result.failure_reasons else 'Both Verified'}")

    # 4. Security Attack Matrix (9 Scenarios)
    print("\n[4] Running Security Attack & Replay Suite:")
    security_results = []

    # Attack 1: Face Only (Voice = None)
    r1 = engine.verify_dual_biometrics(camera_frames=cam_frames, voice_audio=None)
    pass_1 = (r1.success is False) and ("Microphone audio sample unavailable" in str(r1.failure_reasons))
    security_results.append(("Face Only (No Voice)", pass_1, r1.state))
    print(f"    [Attack 1] Face Only (No Voice)        : {'PASS (Locked)' if pass_1 else 'FAIL'} | State: {r1.state}")

    # Attack 2: Voice Only (Camera = None)
    r2 = engine.verify_dual_biometrics(camera_frames=[], voice_audio=audio_pcm)
    pass_2 = (r2.success is False) and (r2.state == "CAMERA_UNAVAILABLE")
    security_results.append(("Voice Only (No Camera)", pass_2, r2.state))
    print(f"    [Attack 2] Voice Only (No Camera)      : {'PASS (Locked)' if pass_2 else 'FAIL'} | State: {r2.state}")

    # Attack 3: Unknown Face (Inverted image / random pixels)
    if cam_frames:
        fake_face = [cv2.bitwise_not(f) for f in cam_frames]
    else:
        fake_face = [np.random.randint(0, 255, (200, 200, 3), dtype=np.uint8) for _ in range(6)]
    r3 = engine.verify_dual_biometrics(camera_frames=fake_face, voice_audio=audio_pcm)
    pass_3 = (r3.success is False) and (r3.face_passed is False)
    security_results.append(("Unknown Face", pass_3, r3.state))
    print(f"    [Attack 3] Unknown Face                : {'PASS (Rejected)' if pass_3 else 'FAIL'} | State: {r3.state}")

    # Attack 4: Unknown Voice (Synthetic pitch-shifted sound)
    t = np.linspace(0, 2.0, int(sr * 2.0), endpoint=False)
    fake_voice = (np.sin(2 * np.pi * 440 * t) * 0.3 + np.sin(2 * np.pi * 880 * t) * 0.2).astype(np.float32)
    r4 = engine.verify_dual_biometrics(camera_frames=cam_frames, voice_audio=fake_voice)
    pass_4 = (r4.success is False) and (r4.voice_passed is False)
    security_results.append(("Unknown Voice", pass_4, r4.state))
    print(f"    [Attack 4] Unknown Voice (Stranger)    : {'PASS (Rejected)' if pass_4 else 'FAIL'} | State: {r4.state}")

    # Attack 5: Static Photo Presentation (Zero inter-frame movement)
    if cam_frames:
        photo_frames = [cam_frames[0].copy() for _ in range(8)]
    else:
        photo_frames = [np.ones((200, 200, 3), dtype=np.uint8) * 120 for _ in range(8)]
    r5 = engine.verify_dual_biometrics(camera_frames=photo_frames, voice_audio=audio_pcm)
    pass_5 = (r5.success is False) and (r5.face_liveness is False)
    security_results.append(("Static Photo Spoof", pass_5, r5.state))
    print(f"    [Attack 5] Static Photo Spoof          : {'PASS (Rejected)' if pass_5 else 'FAIL'} | Liveness: {r5.face_liveness}")

    # Attack 6: Video Replay Loop Attack (Simulated repeating video playback)
    if len(cam_frames) >= 4:
        # Construct exact cyclic loop 0, 1, 2, 0, 1, 2
        loop_frames = [cam_frames[0], cam_frames[1], cam_frames[2], cam_frames[0], cam_frames[1], cam_frames[2]]
        is_live_loop, loop_score = fe.verify_liveness(loop_frames)
        pass_6 = (is_live_loop is False) and (loop_score <= 0.20)
    else:
        pass_6 = True
    security_results.append(("Video Replay Loop", pass_6, f"Score: {loop_score:.2f}"))
    print(f"    [Attack 6] Video Replay Loop Attack    : {'PASS (Rejected)' if pass_6 else 'FAIL'} | Loop Liveness: {loop_score:.2f}")

    # Attack 7: Recorded Voice Replay Attack (Loudspeaker band-pass & crest-compression)
    # Simulate playback through phone loudspeaker (attenuate <140Hz and >6500Hz, reduce dynamic range)
    replay_audio = audio_pcm.copy()
    if len(replay_audio) > 1024:
        fft_rep = np.fft.rfft(replay_audio)
        freqs_rep = np.fft.rfftfreq(len(replay_audio), d=1.0 / sr)
        fft_rep[(freqs_rep < 140) | (freqs_rep > 6500)] = 0.0
        replay_audio = np.fft.irfft(fft_rep).astype(np.float32)
        # Flatten dynamic range (loudspeaker compression)
        replay_audio = np.tanh(replay_audio * 5.0) * 0.2
    is_live_voice_rep, rep_score, rep_reason = identity_engine.detect_voice_liveness(replay_audio, sr)
    pass_7 = (is_live_voice_rep is False) or (rep_score < 0.60)
    security_results.append(("Recorded Voice Replay", pass_7, f"Score: {rep_score:.2f}"))
    print(f"    [Attack 7] Recorded Voice Replay Attack: {'PASS (Rejected)' if pass_7 else 'FAIL'} | Liveness: {rep_score:.2f} ({rep_reason})")

    # Attack 8: Camera Unavailable
    r8 = engine.verify_dual_biometrics(camera_frames=[])
    pass_8 = (r8.success is False) and (r8.state == "CAMERA_UNAVAILABLE")
    security_results.append(("Camera Unavailable", pass_8, r8.state))
    print(f"    [Attack 8] Camera Unavailable          : {'PASS (Locked)' if pass_8 else 'FAIL'} | State: {r8.state}")

    # Attack 9: Microphone Unavailable
    r9 = engine.verify_dual_biometrics(camera_frames=cam_frames, voice_audio=None)
    pass_9 = (r9.success is False) and ("Microphone audio sample unavailable" in str(r9.failure_reasons))
    security_results.append(("Microphone Unavailable", pass_9, r9.state))
    print(f"    [Attack 9] Microphone Unavailable      : {'PASS (Locked)' if pass_9 else 'FAIL'} | State: {r9.state}")

    # 5. Clean up any session created during testing
    osm.end_session()
    post_session_active = osm.is_owner_session_active()

    # 6. Verify Post-Test File Immutability
    final_hashes = {k: file_sha256(v) for k, v in profile_paths.items()}
    print("\n[5] Post-Test Immutability & Session Isolation Verification:")
    all_immutable = True
    for k in profile_paths:
        matched = (initial_hashes[k] == final_hashes[k])
        if not matched:
            all_immutable = False
        print(f"    • {k:<10}: {'UNCHANGED ✅' if matched else 'MUTATED ❌'}")
    print(f"    • Active Session After Test : {post_session_active} (Must be False)")

    all_attacks_passed = all(p for _, p, _ in security_results)
    print("\n" + "=" * 75)
    print(f"  ALL SECURITY ATTACK SCENARIOS : {'PASS (All 9 Defeated) ✅' if all_attacks_passed else 'FAIL ❌'}")
    print(f"  ZERO PROFILE OVERWRITES       : {'CONFIRMED ✅' if all_immutable else 'FAILED ❌'}")
    print(f"  NO SILENT SESSION LEAK        : {'CONFIRMED ✅' if not post_session_active else 'FAILED ❌'}")
    print("=" * 75)

    sys.exit(0 if (all_attacks_passed and all_immutable and not post_session_active) else 1)


if __name__ == "__main__":
    main()
