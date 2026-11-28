#!/usr/bin/env python3
"""
tools/run_owner_recovery.py — CLI Biometric Recovery Ceremony Runner for JARVIS Mark-LVIII
Executes the physical owner recovery ceremony directly on macOS Apple Silicon hardware.
"""
import sys
import argparse
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.biometric_recovery import BiometricRecoveryCeremony


def main():
    parser = argparse.ArgumentParser(description="JARVIS Mark-LVIII Owner Biometric Recovery Ceremony")
    parser.add_argument("--pin", type=str, default=None, help="Optional known fallback PIN (or leave empty for zero-PIN)")
    parser.add_argument("--camera", type=int, default=0, help="Camera device index (default: 0)")
    parser.add_argument("--verify-only", action="store_true", help="Only run live dual biometric test without modifying enrollment")
    args = parser.parse_args()

    ceremony = BiometricRecoveryCeremony(owner_name="Aman Kumar")

    print("=" * 70)
    print("  JARVIS MARK-LVIII DUAL BIOMETRIC OWNER RECOVERY CEREMONY")
    print("=" * 70)

    # 1. Verification Authority
    ok, msg = ceremony.verify_console_authorization()
    print(f"[*] Physical Console Authority : {'[PASS] ' + msg if ok else '[FAIL] ' + msg}")
    if not ok:
        sys.exit(1)

    if args.verify_only:
        print("\n[*] Running Live Dual Biometric Test (Verification Only)...")
        ok, msg, details = ceremony.verify_live_dual_biometrics(camera_index=args.camera)
        print(f"[*] Live Auth Result          : {'GRANTED (Owner Mode)' if ok else 'LOCKED (Access Denied)'}")
        print(f"[*] State                     : {details.get('state')}")
        print(f"[*] Face Score                : {details.get('face_score', 0.0):.3f}")
        print(f"[*] Face Liveness             : {details.get('face_liveness', 0.0):.3f}")
        print(f"[*] Voice Score               : {details.get('voice_score', 0.0):.3f}")
        print(f"[*] Details                   : {msg}")
        sys.exit(0 if ok else 2)

    # 2. Archive legacy credentials & clear unknown PIN
    print("\n[*] Archiving legacy credentials and removing unknown PIN...")
    ok_bak, msg_bak = ceremony.backup_legacy_credentials()
    print(f"    Backup Status              : {msg_bak}")
    ok_pin, msg_pin = ceremony.reset_and_clear_unknown_pin(new_pin=args.pin)
    print(f"    PIN Configuration          : {msg_pin}")

    # 3. Live Face Enrollment
    print("\n[*] Capturing live owner face profile from camera 0...")
    print("    Please look directly at the camera...")
    ok_face, msg_face, data_face = ceremony.enroll_live_face(camera_index=args.camera)
    print(f"    Face Enrollment            : {'[SUCCESS] ' + msg_face if ok_face else '[FAILED] ' + msg_face}")
    if not ok_face:
        print(f"[!] Face enrollment failed: {msg_face}")
        sys.exit(3)

    # 4. Live Voice Enrollment
    print("\n[*] Recording live owner voice acoustic profile...")
    print("    Please speak clearly: 'JARVIS, this is Aman Kumar. Authorize system.'")
    ok_voice, msg_voice, data_voice = ceremony.enroll_live_voice()
    print(f"    Voice Enrollment           : {'[SUCCESS] ' + msg_voice if ok_voice else '[FAILED] ' + msg_voice}")
    if not ok_voice:
        print(f"[!] Voice enrollment failed: {msg_voice}")
        sys.exit(4)

    # 5. Live Post-Enrollment Dual Verification Gate
    print("\n[*] Testing live dual biometric verification gate...")
    ok_verify, msg_verify, details = ceremony.verify_live_dual_biometrics(camera_index=args.camera)
    print(f"    Dual Biometric Outcome     : {'[AUTHENTICATED] Owner Mode Unlocked!' if ok_verify else '[DENIED] ' + msg_verify}")
    print(f"    Face Match Score           : {details.get('face_score', 0.0):.3f}")
    print(f"    Face Liveness Score        : {details.get('face_liveness', 0.0):.3f}")
    print(f"    Voice Match Score          : {details.get('voice_score', 0.0):.3f}")

    print("\n" + "=" * 70)
    if ok_verify:
        print("  CEREMONY COMPLETE: DUAL BIOMETRIC OWNER RECOVERY SUCCESSFUL")
        print("  JARVIS Mark-LVIII is now locked to Aman Kumar's Face and Voice.")
    else:
        print("  CEREMONY INCOMPLETE: Post-enrollment check failed. System remains LOCKED.")
    print("=" * 70)
    sys.exit(0 if ok_verify else 5)


if __name__ == "__main__":
    main()
