# JARVIS MARK-LVIII — PHASE 5.2 ENROLLMENT ARCHITECTURE & LIFECYCLE
## Technical Specification & Operational Workflow for Biometric Enrollment

### 1. Overview
Phase 5.2 introduces a clean, tamper-resistant enrollment engine that decouples first-time biometric enrollment and re-calibration from owner execution sessions. Enrollment is gated strictly by native macOS authentication and restricted to an isolated `ENROLLMENT_AUTHORIZED` capability token.

---

### 2. Enrollment Lifecycle State Machine

```
   [UNAUTHENTICATED USER]
             │
             │ Initiates "Enroll New Owner" / "Re-enroll Face" / "Re-enroll Voice"
             ▼
   [MACOS AUTHENTICATION REQUIRED]
             │
             ├──► LocalAuthentication.framework (Touch ID / System Passcode)
             │    Validated console user: 'amankumar'
             │
             ├──► REJECTED: Emits ACCESS_DENIED -> Abort
             ▼
   [ENROLLMENT AUTHORIZED] (TTL: 300s, Single-Use, Bound to PID)
             │
             ├──► Phase A: Face Capture & Liveness
             │    - 10 video frames acquired from cv2.VideoCapture(0)
             │    - Eye aspect ratio, motion gradient & synthetic loop check
             │    - 128-dimensional AC-DCT frequency projection
             │    - In-place liveness validation >= 0.50
             │
             ├──► Phase B: Acoustic Voiceprint Calibration
             │    - 2.5s live audio capture @ 16,000 Hz via CoreAudio (sounddevice)
             │    - RMS energy filter (>= 0.004) to reject silent/background frames
             │    - 32-dimensional spectral representation (MFCC, contrast, pitch)
             │    - Loudspeaker replay bandpass filter (100 Hz - 7500 Hz validation)
             │
             ▼
   [SAVING PROFILES (ATOMIC)]
             │
             ├──► Atomic backup of existing profiles
             ├──► Write memory/face_profiles.json (128-dim)
             ├──► Write memory/owner_identity.json & ~/.jarvis_voiceprint.json (32-dim)
             ├──► Consume ENROLLMENT_AUTHORIZED token (Permanent invalidation)
             │
             ▼
   [OWNER VERIFICATION REQUIRED]
             │
             └──► System stays LOCKED (Zero automatic owner session grant)
                  Fresh live Dual Biometric pass required to unlock
```

---

### 3. Model Dimensionality & Feature Extraction Standards

| Biometric Modality | Model Dimension | Algorithm / Transform | Storage Location | Anti-Spoofing Filter |
|---|---|---|---|---|
| **Facial Biometrics** | 128 dimensions | AC-DCT frequency projection & multi-scale spatial decomposition | `memory/face_profiles.json` | Blink detection, motion variance (>0.15), synthetic video loop penalty |
| **Acoustic Voiceprint** | 32 dimensions | Mel-Frequency Cepstral Coefficients + Spectral Contrast + Pitch Contour | `memory/owner_identity.json`, `~/.jarvis_voiceprint.json` | Phone loudspeaker bandpass attenuation (<100Hz, >7500Hz clipping penalty) |

---

### 4. Zero Automatic Session Grant Guarantee
Enrolling a new biometric profile does **not** grant access to JARVIS Owner Mode:
1. When profiles are saved, `em.consume_capability()` is executed immediately.
2. `OwnerSessionManager.is_owner_session_active()` remains `False`.
3. `IdentityAuthOverlay` status badge displays `⚪ STANDBY (Dual Biometrics Enrolled)`.
4. The user must click **⚡ Verify Both (Unlock)** or trigger an optical/voice wake-up event to obtain an active 15-minute owner session (`OWNER_AUTHENTICATED`).
