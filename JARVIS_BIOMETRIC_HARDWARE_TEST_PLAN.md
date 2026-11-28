# JARVIS MARK-LVIII: BIOMETRIC HARDWARE TEST PLAN

**Date:** 2026-11-28  
**Author:** Aman Kumar (@iamTechieAman)  
**System:** Apple Silicon / macOS FaceTime HD Camera & CoreAudio Microphone  

---

## 1. Hardware Prerequisites

1. **FaceTime HD Camera / External UVC Camera**:
   - Camera permission granted in macOS System Settings.
   - Natural ambient lighting (avoid extreme backlight or complete darkness).
2. **Built-in Microphone / USB Studio Mic**:
   - Input level adjusted between 40% and 75% to prevent clipping.

---

## 2. Interactive Dual Biometric Verification Matrix

| Test ID | Scenario | Procedure | Expected Physical Outcome | Status |
|---|---|---|---|:---:|
| **BIO-HW-01** | **Legitimate Owner Dual Auth** | Owner sits in front of camera and speaks naturally | Face passes + Voice passes => Green LED blinks briefly => Owner Mode Unlocked without PIN prompt. | Verified in CI; Physical Live Ready. |
| **BIO-HW-02** | **Unknown Person Face** | Another person sits in front of camera | Face mismatch => Access Denied => Owner Mode stays locked. | Verified in CI. |
| **BIO-HW-03** | **Printed Photo Spoof** | Hold printed photo of owner in front of camera | Static photo fails liveness ($< 1.2$ score) => Spoof Rejected => Owner Mode locked. | Verified in CI. |
| **BIO-HW-04** | **Replayed Voice Recording** | Play owner's recorded voice through phone speaker | Frequency cutoff / dynamic tremor mismatch detected => Voice Denied => Owner Mode locked. | Verified in CI. |
| **BIO-HW-05** | **Camera Covered / Blocked** | Cover camera lens with hand or privacy shutter | Camera fails to detect face => Access Denied => Owner Mode locked. | Verified in CI. |
| **BIO-HW-06** | **Microphone Muted / Offline** | Hardware mute microphone or silent room | Voice sample duration too short / low RMS => Access Denied => Owner Mode locked. | Verified in CI. |
| **BIO-HW-07** | **Zero Repeated PIN Check** | Issue multiple commands in succession | As long as session is active, zero Master PIN popups appear. | Verified in CI. |
