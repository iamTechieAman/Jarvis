# JARVIS MARK LVIII — TEMPORARY LOCAL OPERATOR MODE IMPLEMENTATION REPORT

**Executive Summary**
In response to broken biometric enrollment/authentication locking the owner out of standard desktop operations, a dedicated **Temporary Local Operator Mode** (`TEMPORARY_LOCAL_OPERATOR_MODE`) has been engineered and activated in JARVIS Mark-LVIII.

This mode decouples normal interactive desktop usage (chat, application launching, web search, media control, weather, notes, library browsing) from biometric owner verification, while rigorously maintaining fail-closed security boundaries:
1. **Local Desktop Only**: Privileges are strictly scoped to physical inputs (`RequestOrigin.LOCAL_DESKTOP_GUI` and `RequestOrigin.LOCAL_MICROPHONE`).
2. **Strict Remote Exclusion**: HTTP endpoints, the Android companion gateway, Telegram bot, and external network clients are denied operator privileges and cannot execute operator-level tools.
3. **Destructive Action Confirmation Guard**: Any potentially high-risk or destructive operation (file deletion, terminal execution, WhatsApp sending, credential modification, system policy modification) requires explicit per-operation confirmation (`core.confirm` or `__operator_confirmed__`).
4. **Honest Security State**: Owner authentication state is never faked. `is_owner_authenticated` remains `False`, and UI indicators clearly state `LOCAL OPERATOR — BIOMETRIC AUTHENTICATION TEMPORARILY DISABLED`.
5. **Biometric Data Preserved**: All existing voiceprints, face profiles, and identity databases remain untouched on disk.

---

## 1. Architecture & Core Implementation

### 1.1 Role and Origin Scoping (`core/permissions.py`)
A new role and origin tracking system was introduced:
```python
class UserRole(str, Enum):
    OWNER = "OWNER"
    LOCAL_OPERATOR = "LOCAL_OPERATOR"
    AUTHORIZED_USER = "AUTHORIZED_USER"
    TEMPORARY_GUEST = "TEMPORARY_GUEST"
    UNKNOWN = "UNKNOWN"

class RequestOrigin(str, Enum):
    LOCAL_DESKTOP_GUI = "LOCAL_DESKTOP_GUI"
    LOCAL_MICROPHONE = "LOCAL_MICROPHONE"
    REMOTE_HTTP = "REMOTE_HTTP"
    ANDROID_GATEWAY = "ANDROID_GATEWAY"
    TELEGRAM_REMOTE = "TELEGRAM_REMOTE"
    NETWORK_CLIENT = "NETWORK_CLIENT"
    UNKNOWN = "UNKNOWN"
```

Origin tracking uses a thread-safe / asyncio-safe context variable (`ContextVar[RequestOrigin]`):
- `set_request_origin(origin: RequestOrigin)`
- `get_request_origin() -> RequestOrigin`
- `origin_scope(origin: RequestOrigin)` context manager

### 1.2 Mode Toggle & Configuration
- Backed by persistent configuration in `config/operator_mode.json`.
- `is_local_operator_mode_enabled()` checks this configuration, defaulting to `True` during the stabilization phase.
- `set_local_operator_mode(enabled: bool)` allows enabling or disabling dynamically.

### 1.3 High-Risk & Destructive Action Gating
To prevent runaway scripts or accidental destruction, destructive actions are explicitly categorized:
```python
DESTRUCTIVE_HIGH_RISK_ACTIONS = {
    "file_delete", "delete_file", "rmdir", "remove", "wipe",
    "shell_exec", "terminal_exec", "bash", "execute_command",
    "whatsapp_send", "whatsapp_broadcast", "send_whatsapp",
    "modify_credentials", "reset_pin", "change_password",
    "set_system_policy", "disable_security", "system_reboot"
}
```

In `core/permissions.py:check_permission()`, when a caller operates under `UserRole.LOCAL_OPERATOR`:
1. If the request origin is NOT `LOCAL_DESKTOP_GUI` or `LOCAL_MICROPHONE`, access is rejected immediately (`PermissionResult.DENIED`).
2. If the tool or its payload involves a destructive operation:
   - It checks `parameters.get("__operator_confirmed__")` or `parameters.get("confirmed")`.
   - If not confirmed, access is rejected with `REQUIRES_CONFIRMATION: Operator confirmation required for destructive action '<action>'`.
3. If the tool is a standard utility (notes, weather, search, apps, player, diagnostics, ui, etc.), access is granted (`PermissionResult.AUTHORIZED`).

### 1.4 Dispatcher Parameter Forwarding
Both action and plugin dispatchers were updated to pass `parameters` into `check_permission`:
- `core/action_loader.py`: `check_permission(tier, action_name, parameters=parameters)`
- `core/plugin_loader.py`: `check_permission(tier, plugin_name, parameters=parameters)`

This guarantees that parameter-based destructive flags (e.g. `file_controller(action="delete")`) are intercepted before execution.

---

## 2. Audio & Text Loop Integration (`main.py`)

### 2.1 Text Input Commands
When the user types commands into the desktop GUI input bar:
- Origin is set to `RequestOrigin.LOCAL_DESKTOP_GUI`.
- If owner session is not authenticated, caller role is assigned `UserRole.LOCAL_OPERATOR`.
- Standard commands execute cleanly without requesting biometrics or PINs.

### 2.2 Voice Input Loop
In the live microphone capture thread:
- Origin is set to `RequestOrigin.LOCAL_MICROPHONE`.
- If biometrics do not match owner, the speaker is assigned `UserRole.LOCAL_OPERATOR` (unless explicitly recognized as guest).
- The assistant processes the spoken command instead of dropping the turn or demanding master PINs.

### 2.3 Remote Dashboard & Companion Isolation
In `_process_dashboard_commands()` and API endpoints:
- Origin is set to `RequestOrigin.REMOTE_HTTP`.
- Remote callers default to `UserRole.TEMPORARY_GUEST` and are strictly barred from inheriting `UserRole.LOCAL_OPERATOR`.

---

## 3. UI Status Synchronization (`gui/overlays.py`)

The Identity & Access Control overlay (`IdentityAuthOverlay`) was updated to render:
```
⚪ LOCAL OPERATOR — BIOMETRIC AUTHENTICATION TEMPORARILY DISABLED
```
When biometric authentication is temporarily bypassed, users see unambiguous visual confirmation of the operating mode without false claims of owner identity.

---

## 4. Summary of Invariants Enforced
| Invariant | Implementation Mechanism | Test Status |
|---|---|---|
| Local everyday commands run without biometrics | `check_permission` allows `LOCAL_OPERATOR` standard actions | PASS (Unit & Integration) |
| Remote HTTP cannot elevate to Local Operator | `check_permission` verifies origin is physical local input | PASS |
| Android Companion cannot elevate to Local Operator | Origin `ANDROID_GATEWAY` rejected for operator role | PASS |
| Telegram Remote cannot elevate to Local Operator | Origin `TELEGRAM_REMOTE` rejected for operator role | PASS |
| File deletion blocked without confirmation | `_is_destructive_request` requires `__operator_confirmed__` | PASS |
| Terminal commands blocked without confirmation | Destructive command inspection in `check_permission` | PASS |
| WhatsApp automation blocked without confirmation | Destructive action list check | PASS |
| System config changes blocked without confirmation | Destructive policy check | PASS |
| Guest role isolated | `TEMPORARY_GUEST` explicitly excluded from operator mode | PASS |
| Zero fake auth tokens | `core/owner_session.py` maintains honest unverified state | PASS |
| Fail-closed on unknown origin | Unknown origin defaults to deny | PASS |
| Biometric templates preserved intact | Zero destructive writes to `memory/voiceprint*` or `memory/face*` | PASS |
