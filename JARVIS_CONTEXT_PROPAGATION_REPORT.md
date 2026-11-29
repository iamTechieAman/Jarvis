# JARVIS Mark-LVIII: Context Propagation Report

## 1. Overview
In asynchronous and multi-threaded Python applications, tracking request origins and user roles reliably across event loops, PortAudio audio callbacks, Qt GUI events, and background threads requires strict context isolation.

---

## 2. Immutable `RequestContext` Architecture
Defined in `core/permissions.py`:
```python
@dataclass(frozen=True)
class RequestContext:
    request_id: str
    origin: RequestOrigin
    role: UserRole
    source: str
    created_at: float = field(default_factory=time.time)
```
- **Immutability:** `@dataclass(frozen=True)` ensures callers or compromised plugins cannot alter `origin`, `role`, or `request_id` during execution.
- **Context Management:** Supported by `make_request_context()`, `set_request_context()`, `get_request_context()`, and `request_context_scope()`.

---

## 3. Propagation Across Boundaries

| Input Source | Capture Point | Context Assignment | Propagation Mechanism |
|---|---|---|---|
| **GUI Composer (Text)** | `main.py:_on_text_command()` | `RequestOrigin.LOCAL_DESKTOP_GUI`, Role resolved from active session/Operator Mode | Stored in `self._active_request_context` and synced to `_request_context_var` |
| **Microphone (Speech)** | `main.py:callback()` | `RequestOrigin.LOCAL_MICROPHONE`, Role resolved via cached in-memory booleans | Assigned to `self._active_request_context` on live audio frame |
| **Phone Remote (HTTP/WS)** | `main.py:_process_dashboard_commands()` | `RequestOrigin.REMOTE_HTTP` or `RequestOrigin.ANDROID_GATEWAY` | Passed into `self._active_request_context` for incoming command |
| **Tool Execution** | `main.py:_execute_tool()` | Reads `self._active_request_context or get_request_context()` | Forwarded into `check_permission(..., context=active_ctx)` |
| **Action / Plugin Loader** | `core/action_loader.py` & `core/plugin_loader.py` | Reads context via `get_request_context()` | Preserved via `contextvars.copy_context()` across executors |

---

## 4. Verification
Tested in `tests/test_final_security_context.py::test_04_immutable_request_context_propagation`:
- Mutation of fields raises `FrozenInstanceError`.
- Context variables revert accurately upon exiting `request_context_scope`.
- Cross-thread execution maintains origin integrity.
