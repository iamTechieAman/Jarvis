# JARVIS Mark-LVIII — Security Regression & Hardening Report

**Branch:** `fix/mark-lviii-stability-ui-latency`  
**Security Framework:** Principle of Least Privilege, Fail-Closed Defense, Origin Enforcement, Anti-Spoofing.

---

## 1. Vulnerability Findings & Resolutions

### Vulnerability 1: Plugin Loader Fail-Open on Permission Exception (CWE-276 / CWE-755)
- **File:** `core/plugin_loader.py` lines 138-142.
- **Root Cause:** When `check_permission` raised an exception (e.g. database timeout, malformed session object, unexpected parameter), the loader logged the error but proceeded to call `_call_run(rec.run, parameters, ...)`.
- **Exploit Scenario:** An unauthenticated or malicious caller could trigger an exception in the permission evaluator and execute arbitrary plugin tools.
- **Remediation:** Changed handler to fail closed immediately:
  ```python
  except Exception as perm_err:
      self._logger(f"[SECURITY] Permission verification error for plugin '{name}': {perm_err}")
      return f"Security check failed for plugin '{name}': permission verification error. Access denied."
  ```
- **Regression Test:** `test_01_plugin_loader_fails_closed_on_permission_exception` verified that `rec.run` is never called when permission check raises an exception.

---

### Vulnerability 2: Local Operator Origin Under-Enforcement (CWE-306)
- **File:** `core/permissions.py` lines 543-556 & 604-610.
- **Root Cause:** The system only checked `if is_remote_origin: deny`. If a caller presented `RequestOrigin.UNKNOWN`, it passed through because it was neither explicitly local nor explicitly classified under remote origins.
- **Remediation:**
  1. Enforced strict allowlist: only `RequestOrigin.LOCAL_DESKTOP_GUI` and `RequestOrigin.LOCAL_MICROPHONE` can receive Local Operator authorization.
  2. Any non-local origin (including `UNKNOWN`, `REMOTE_HTTP`, `ANDROID_GATEWAY`, `TELEGRAM_REMOTE`) is strictly denied.
- **Regression Test:** `test_02_local_operator_strictly_rejects_unknown_and_remote_origins` verified that `RequestOrigin.UNKNOWN` and all remote origins are denied.

---

### Vulnerability 3: Sensitive Owner-Only Action Exposure (CWE-250)
- **File:** `core/permissions.py`.
- **Root Cause:** In Local Operator Mode, non-destructive tools classified under `SECURITY_OWNER_ONLY` were accessible without owner authentication.
- **Remediation:** Defined explicit `SENSITIVE_OWNER_ONLY_ACTIONS`:
  - `voice_biometrics`
  - `adaptive_identity`
  - `cyber_security`
  - `godmode_assistant`
  - `omninet_supertool`
  These actions strictly require verified Owner biometrics/session and are blocked for Local Operator.
- **Regression Test:** `test_03_sensitive_owner_only_actions_blocked_for_local_operator` verified that sensitive operations are blocked for Local Operator and permitted only for authenticated Owner.

---

### Vulnerability 4: Model Parameter Spoofing of Confirmation (CWE-20 / CWE-807)
- **File:** `core/permissions.py` lines 610-613.
- **Root Cause:** Parameters like `parameters={"confirmed": True}` or `{"__operator_confirmed__": True}` were accepted as proof of confirmation. Since the model controls tool parameters, an autonomous model could hallucinate or bypass the confirmation gate on the first turn.
- **Remediation:** Bypassing via model parameters was completely eliminated. Destructive actions strictly require human interaction via `core/confirm.py` and the on-screen UI banner.
- **Regression Test:** `test_04_model_arguments_cannot_bypass_destructive_confirmation` verified that spoofed parameters fail with: `human confirmation via the on-screen UI banner is required`.

---

## 2. Invariant Verification Summary

| Invariant Checked | Expected Result | Actual Result | Status |
|---|---|---|---|
| Plugin permission exception | Fail-closed (`Access denied`) | Denied; run() not called | ✅ PASSED |
| Origin: `UNKNOWN` | Denied | Denied | ✅ PASSED |
| Origin: `REMOTE_HTTP` | Denied | Denied | ✅ PASSED |
| Origin: `ANDROID_GATEWAY` | Denied | Denied | ✅ PASSED |
| Origin: `LOCAL_DESKTOP_GUI` | Allowed standard actions | Allowed | ✅ PASSED |
| Origin: `LOCAL_MICROPHONE` | Allowed standard actions | Allowed | ✅ PASSED |
| Sensitive Owner Actions | Blocked for Local Operator | Blocked | ✅ PASSED |
| Model param `confirmed=True` | Blocked without human UI | Blocked | ✅ PASSED |
| Biometric file quarantine | Omitted from Library index | 0 files found | ✅ PASSED |
