# JARVIS MARK-LVIII — PHASE 5.2 AUTHORIZATION & CAPABILITY SPECIFICATION
## Native macOS Authentication & Restricted Enrollment Capability

### 1. Architectural Mandate
Biometric enrollment represents an administrative modification to JARVIS's trust root. Granting administrative configuration powers without opening elevated runtime operational tools requires a decoupled capability model.

---

### 2. Capability Segregation Matrix

| Operation / Resource | `ENROLLMENT_AUTHORIZED` (Phase 5.2) | `OWNER_AUTHENTICATED` (Dual Biometric) | `GUEST` (Default Standby) |
|---|---|---|---|
| **Enroll Face Biometrics** | ✅ Granted (Single-use) | ✅ Granted | ❌ Blocked |
| **Enroll Voice Identity** | ✅ Granted (Single-use) | ✅ Granted | ❌ Blocked |
| **Biometric Recovery Ceremony** | ✅ Granted (Single-use) | ✅ Granted | ❌ Blocked |
| **WhatsApp Automation** | ❌ **STRICTLY DENIED** | ✅ Granted | ❌ Blocked |
| **Computer Control / OS Shell** | ❌ **STRICTLY DENIED** | ✅ Granted | ❌ Blocked |
| **Private Memory Partitions** | ❌ **STRICTLY DENIED** | ✅ Granted | ❌ Blocked |
| **Financial / High-Risk Tools** | ❌ **STRICTLY DENIED** | ✅ Granted (with PIN) | ❌ Blocked |
| **Public Queries (Weather, Search)**| ✅ Allowed | ✅ Allowed | ✅ Allowed |

---

### 3. Native macOS Authentication (`core/macos_auth.py`)

#### LocalAuthentication via PyObjC
```python
bundle = NSBundle.bundleWithPath_('/System/Library/Frameworks/LocalAuthentication.framework')
bundle.load()
context = LAContext.alloc().init()
# Policy 2: LAPolicyDeviceOwnerAuthentication (Biometrics or System Passcode)
can_eval, err = context.canEvaluatePolicy_error_(2, None)
context.evaluatePolicy_localizedReason_reply_(2, reason, callback)
```

#### Fallback SecurityAgent Dialog
When PyObjC is unavailable or executing headlessly, a native AppleScript SecurityAgent dialog is triggered:
```bash
osascript -e 'tell application "SecurityAgent" to activate' -e 'do shell script "true" with prompt "..." with administrator privileges'
```

#### Zero Password Retention
- Python never reads, stores, hashes, or logs the user's macOS login password.
- Verification is performed out-of-process by macOS kernel/Secure Enclave.
- JARVIS receives only a binary success/failure boolean flag and status string.

---

### 4. Process Binding & Lifespan (`core/enrollment_capability.py`)
- **Process ID Binding:** `cap.pid == os.getpid()`. Tokens cannot be passed to background workers, child processes, or external processes.
- **Console User Restriction:** Enforces `subprocess.check_output(["id", "-un"]).strip() in ("amankumar", "root")`.
- **Time-to-Live (TTL):** Exactly 300.0 seconds (5 minutes). Tokens expire automatically.
- **Consumption:** Consumed immediately upon profile write.
- **Zero Disk Persistence:** Token exists purely in volatile RAM; restarting JARVIS instantly invalidates any pending session.
