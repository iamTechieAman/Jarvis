# JARVIS MARK-LVIII — PHASE 5.2 ROOT CAUSE ANALYSIS
## Technical Autopsy: Circular Owner Authorization & Biometric Enrollment Deadlock

### 1. Executive Summary
In Phase 5 and early Phase 5.1, JARVIS implemented a strict Dual Biometric policy requiring both Face Recognition (128-dimensional embedding with active liveness) and Voice Recognition (32-dimensional spectral representation with anti-replay detection) before granting `OWNER_AUTHENTICATED` status. 

However, users encountered a catastrophic bootstrapping deadlock:
- **Condition A:** An unauthenticated user attempting to enroll or calibrate face or voice biometrics was blocked by `core/permissions.py` because biometric actions were classified as `SECURITY_OWNER_ONLY`.
- **Condition B:** Gaining `OWNER_AUTHENTICATED` status required successfully passing live dual biometric verification against already-enrolled biometric profiles.
- **Condition C:** Legacy fallback routines attempted to resolve this by checking a secondary PIN; when no PIN had been set by the user, earlier code generated an ephemeral random 6-digit PIN hash on disk that was never displayed in speech or UI, prompting the user for an unknown PIN.

This document details the architectural flaw, root causes, call-graph analysis, and the cryptographic decoupling implemented in Phase 5.2.

---

### 2. The Circular Dependency Topology

```
                  ┌────────────────────────────────────────┐
                  │       First-Time Setup / Recovery      │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │    User initiates Face/Voice Setup     │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ Deadlock Call Graph:                                                         │
│                                                                              │
│  1. actions/voice_biometrics.py (action="enroll")                           │
│     │                                                                        │
│     ├──► Checked by core/permissions.py: check_permission(...)               │
│     │    • Action tier: SECURITY_OWNER_ONLY                                  │
│     │    • Speaker state: GUEST / UNAUTHENTICATED                             │
│     │    • Result: BLOCKED ("Sorry, owner authorization is required...")     │
│     │                                                                        │
│     └──► Cannot invoke DualBiometricEngine.enroll_voice_sample()             │
│                                                                              │
│  2. To satisfy core/permissions.py:                                          │
│     • Speaker must have OWNER_AUTHENTICATED session                          │
│     • OwnerSessionManager requires DualBiometricEngine.verify_dual_biometrics│
│     • DualBiometricEngine requires enrolled face + voice profiles            │
│     • Profiles do not exist yet!                                             │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

### 3. Root Cause Breakdown

#### Root Cause 1: Conflation of "Session Authority" and "Administrative Configuration"
- **Defect:** In `core/permissions.py`, `voice_biometrics`, `adaptive_identity`, and `biometric_recovery` were grouped into the same category as elevated runtime tools (`computer_control`, `whatsapp_automation`, `system_settings`).
- **Impact:** Administrative setup of hardware biometrics could not be performed unless the system was already unlocked in owner mode.

#### Root Cause 2: Ephemeral Secret PIN Generation
- **Defect:** In `core/owner_session.py` (`_load_credentials`), when `owner_auth.json` was missing or uninitialized, legacy logic created a random 6-digit salt and hash.
- **Impact:** When face/voice verification failed, JARVIS prompted the user: *"Please provide your 6-digit Master PIN."* The user had never set this PIN, rendering recovery impossible.

#### Root Cause 3: Direct File Mutation without Process Isolation
- **Defect:** Unit tests and helper functions frequently wrote mock values into `memory/owner_auth.json` without in-memory state synchronization on the `OwnerSessionManager` singleton.
- **Impact:** In-memory cached hashes overwrote clean disk states upon subsequent save operations, causing persistent PIN prompt regressions.

---

### 4. Phase 5.2 Architectural Resolution

1. **Separation of Capabilities:**
   - Introduced `ENROLLMENT_AUTHORIZED` (`core/enrollment_capability.py`), entirely isolated from `OWNER_AUTHENTICATED`.
   - `ENROLLMENT_AUTHORIZED` enables profile calibration and biometric registration *only*. It grants zero access to privileged tools, private memory partitions, messaging, or OS automation.

2. **Native macOS Console User Verification:**
   - Gated via `core/macos_auth.py`, calling native `LocalAuthentication.framework` (Touch ID / system passcode) or AppleScript `SecurityAgent`.
   - Enforces console identity: must run under local user `amankumar` (or `root`) on Darwin. JARVIS never prompts for, captures, or stores the macOS user password.

3. **Short-Lived, Process-Bound Token (TTL: 300s):**
   - Cryptographic token bound to `os.getpid()`. Cannot be hijacked by external processes or background daemons.
   - Single-use: consumed immediately upon writing biometric profiles to disk.

4. **Zero-PIN Enforcement:**
   - Permanent zero-PIN policy: `pin_hash=""` in `memory/owner_auth.json`.
   - Zero random PIN generation. Biometrics are the sole authentication authority.

5. **Strict Lock Post-Enrollment:**
   - Completing enrollment does **not** activate `OWNER_AUTHENTICATED`.
   - The user must perform a fresh, live Dual Biometric verification pass (Face + Voice) to unlock Owner Mode.
