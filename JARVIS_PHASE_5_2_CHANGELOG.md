# JARVIS MARK-LVIII — PHASE 5.2 CHANGELOG
## Circular Owner Authorization Fix & Biometric Enrollment Decoupling

### 1. New Modules
- **`core/macos_auth.py`**:
  - Implements fail-closed native macOS user authentication via `LocalAuthentication.framework` (Touch ID / account credentials) through `PyObjC`, with `osascript` SecurityAgent fallback.
  - Enforces zero password capture by Python code.
  - Includes deterministic testing hooks (`set_mock_macos_auth_result`, `clear_mock_macos_auth_result`, `JARVIS_TEST_MACOS_AUTH`).
- **`core/enrollment_capability.py`**:
  - Implements `EnrollmentCapability` dataclass and `EnrollmentCapabilityManager` singleton (`get_enrollment_manager()`).
  - Issues process-bound (`os.getpid()`), short-lived (300s TTL), single-use enrollment tokens.
  - Scoped strictly to `AUTHORIZED_ENROLLMENT_OPERATIONS`.
- **`tests/test_phase_5_2_enrollment.py`**:
  - Comprehensive unit and security test suite covering 16 verification scenarios.
- **`tools/render_identity_auth_screenshot.py`**:
  - Offscreen Qt renderer producing UI artifact `identity_auth_phase_5_2.png`.

---

### 2. Modified Modules
- **`core/permissions.py`**:
  - Added Step 3b evaluation: checks `em.is_enrollment_authorized()` for biometric administrative actions (`voice_biometrics`, `adaptive_identity`, `biometric_recovery`).
  - Elevated tools (`whatsapp_automation`, `computer_control`, `system_settings`, `private_memory`) strictly reject `ENROLLMENT_AUTHORIZED`.
- **`actions/voice_biometrics.py`**:
  - In `enroll` and `calibrate` actions, unauthenticated users automatically trigger an enrollment capability request.
  - Consumes capability token upon profile finalization.
  - Added `run = voice_biometrics` alias for interface consistency.
- **`core/biometric_recovery.py`**:
  - `BiometricRecoveryCeremony.verify_console_authorization()` invokes `get_enrollment_manager().request_enrollment_capability()`.
- **`gui/overlays.py`**:
  - Implemented `_EnrollmentWorker(QThread)` with step transitions: `MACOS AUTHENTICATION REQUIRED` -> `ENROLLMENT AUTHORIZED` -> `CAPTURING FACE` -> `VERIFYING FACE LIVENESS` -> `CAPTURING VOICE` -> `VALIDATING VOICE` -> `SAVING PROFILES` -> `OWNER VERIFICATION REQUIRED`.
  - Enhanced `_LiveBiometricWorker(QThread)` to support individual ("face", "voice") and combined ("both") verification modes.
  - Updated `IdentityAuthOverlay` layout (`_OW = 580`) with separated action sections:
    - Group 1: Biometric Enrollment (Requires macOS Auth)
    - Group 2: Live Biometric Verification (Face, Voice, Both)
    - Group 3: Control Buttons (`Lock JARVIS`, `View Audit Log`, `Done`)
- **`tests/test_h3_1_suite.py`, `tests/test_h3_2_owner_session.py`, `tests/test_biometric_recovery.py`**:
  - Added proper file backup, teardown restoration, and `_load_credentials()` invocation to guarantee disk and memory isolation between test suites.
- **`memory/owner_auth.json`**:
  - Preserved Zero-PIN policy (`"pin_hash": ""`).
