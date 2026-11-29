"""
core/permissions.py — Multi-User Permission & Trust Management Engine for JARVIS H3.0
Contributed by Aman Kumar (@iamTechieAman).

Enforces Role-Based Access Control (RBAC) and Least Privilege across all JARVIS tools:
  - Roles:
      1. OWNER: Complete unconstrained control over system, private memory, and tools.
      2. AUTHORIZED_PERSON: Explicitly delegated capabilities by owner (e.g. music, study, general QA).
      3. TEMPORARY_GUEST: Session-scoped limited access (public web, weather, public chat).
      4. UNKNOWN_PERSON: Zero privileged access; private data and system control locked.
  - Action Security Tiers:
      PUBLIC, AUTHORIZED, OWNER_ONLY, HIGH_RISK_FINANCIAL.
  - Fail-Closed Gate:
      If speaker authorization is insufficient, privileged operations fail immediately with:
      "Sorry, owner authorization is required for this operation."
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

from enum import Enum
import contextlib
import contextvars

BASE_DIR = Path(__file__).resolve().parent.parent
MEMORY_DIR = BASE_DIR / "memory"
USERS_FILE = MEMORY_DIR / "authorized_users.json"
PERM_AUDIT_LOG = MEMORY_DIR / "permission_audit.jsonl"

# ── Role Definitions ─────────────────────────────────────────────────────────
class UserRole(str, Enum):
    OWNER             = "OWNER"
    LOCAL_OPERATOR    = "LOCAL_OPERATOR"
    AUTHORIZED_PERSON = "AUTHORIZED_PERSON"
    TEMPORARY_GUEST   = "TEMPORARY_GUEST"
    UNKNOWN           = "UNKNOWN"

ROLE_OWNER             = UserRole.OWNER.value
ROLE_LOCAL_OPERATOR    = UserRole.LOCAL_OPERATOR.value
ROLE_AUTHORIZED_PERSON = UserRole.AUTHORIZED_PERSON.value
ROLE_TEMPORARY_GUEST   = UserRole.TEMPORARY_GUEST.value
ROLE_UNKNOWN           = UserRole.UNKNOWN.value

# ── Request Origin Classification ─────────────────────────────────────────────
class RequestOrigin(str, Enum):
    LOCAL_DESKTOP_GUI = "LOCAL_DESKTOP_GUI"
    LOCAL_MICROPHONE  = "LOCAL_MICROPHONE"
    REMOTE_HTTP       = "REMOTE_HTTP"
    ANDROID_GATEWAY   = "ANDROID_GATEWAY"
    TELEGRAM_REMOTE   = "TELEGRAM_REMOTE"
    NETWORK_CLIENT    = "NETWORK_CLIENT"
    UNKNOWN           = "UNKNOWN"

ORIGIN_LOCAL_DESKTOP_GUI = RequestOrigin.LOCAL_DESKTOP_GUI.value
ORIGIN_LOCAL_MICROPHONE  = RequestOrigin.LOCAL_MICROPHONE.value
ORIGIN_REMOTE_HTTP       = RequestOrigin.REMOTE_HTTP.value
ORIGIN_ANDROID_GATEWAY   = RequestOrigin.ANDROID_GATEWAY.value
ORIGIN_TELEGRAM_REMOTE   = RequestOrigin.TELEGRAM_REMOTE.value
ORIGIN_NETWORK_CLIENT    = RequestOrigin.NETWORK_CLIENT.value
ORIGIN_UNKNOWN           = RequestOrigin.UNKNOWN.value

_origin_context: contextvars.ContextVar[RequestOrigin] = contextvars.ContextVar(
    "request_origin", default=RequestOrigin.UNKNOWN
)
_current_origin: RequestOrigin = RequestOrigin.UNKNOWN


def set_request_origin(origin: RequestOrigin | str) -> None:
    """Sets the request origin context for current turn / task."""
    global _current_origin
    target_origin = RequestOrigin.UNKNOWN
    if isinstance(origin, str):
        val = origin.upper()
        for o in RequestOrigin:
            if o.value == val or o.name == val:
                target_origin = o
                break
    elif isinstance(origin, RequestOrigin):
        target_origin = origin

    _current_origin = target_origin
    try:
        _origin_context.set(target_origin)
    except Exception:
        pass


def get_request_origin() -> RequestOrigin:
    """Returns active RequestOrigin for current turn / coroutine."""
    try:
        return _origin_context.get()
    except Exception:
        return _current_origin


@contextlib.contextmanager
def origin_scope(origin: RequestOrigin | str):
    """Context manager scoping request origin to a specific execution block."""
    target_origin = RequestOrigin.UNKNOWN
    if isinstance(origin, str):
        val = origin.upper()
        for o in RequestOrigin:
            if o.value == val or o.name == val:
                target_origin = o
                break
    elif isinstance(origin, RequestOrigin):
        target_origin = origin

    token = _origin_context.set(target_origin)
    try:
        yield
    finally:
        _origin_context.reset(token)


# ── Request Context ──────────────────────────────────────────────────────────
@dataclass(frozen=True)
class RequestContext:
    """Immutable per-request context carrying identity and origin across threads and tasks."""
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    origin: RequestOrigin = RequestOrigin.UNKNOWN
    role: UserRole = UserRole.UNKNOWN
    source: str = "unknown"
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "request_id": self.request_id,
            "origin": self.origin.value,
            "role": self.role.value,
            "source": self.source,
            "created_at": self.created_at,
        }


def make_request_context(
    origin: RequestOrigin | str,
    role: UserRole | str,
    source: str = "unknown",
    request_id: Optional[str] = None
) -> RequestContext:
    """Creates a validated immutable RequestContext instance."""
    target_origin = RequestOrigin.UNKNOWN
    if isinstance(origin, str):
        val = origin.upper()
        for o in RequestOrigin:
            if o.value == val or o.name == val:
                target_origin = o
                break
    elif isinstance(origin, RequestOrigin):
        target_origin = origin

    target_role = UserRole.UNKNOWN
    if isinstance(role, str):
        val = role.upper()
        for r in UserRole:
            if r.value == val or r.name == val:
                target_role = r
                break
    elif isinstance(role, UserRole):
        target_role = role

    return RequestContext(
        request_id=request_id or str(uuid.uuid4()),
        origin=target_origin,
        role=target_role,
        source=str(source),
    )


_request_context_var: contextvars.ContextVar[Optional[RequestContext]] = contextvars.ContextVar(
    "request_context", default=None
)


def set_request_context(ctx: Optional[RequestContext]) -> None:
    """Sets active RequestContext and syncs context variables."""
    _request_context_var.set(ctx)
    if ctx is not None:
        set_request_origin(ctx.origin)
        set_current_speaker(ctx.role)
    else:
        set_request_origin(RequestOrigin.UNKNOWN)
        set_current_speaker(UserRole.UNKNOWN)


def get_request_context() -> Optional[RequestContext]:
    """Returns active RequestContext if one is set."""
    return _request_context_var.get()


@contextlib.contextmanager
def request_context_scope(ctx: RequestContext):
    """Context manager scoping RequestContext across execution blocks."""
    token = _request_context_var.set(ctx)
    with origin_scope(ctx.origin):
        with speaker_scope(ctx.role):
            try:
                yield ctx
            finally:
                _request_context_var.reset(token)


# ── Temporary Local Operator Mode ─────────────────────────────────────────────
OPERATOR_CONFIG_FILE = BASE_DIR / "config" / "operator_mode.json"
_local_operator_mode_override: Optional[bool] = None


def is_local_operator_mode_enabled() -> bool:
    """Returns True if Temporary Local Operator Mode is active.
    Default is True while biometric authentication is unverified / in repair.
    """
    global _local_operator_mode_override
    if _local_operator_mode_override is not None:
        return _local_operator_mode_override
    try:
        if OPERATOR_CONFIG_FILE.is_file():
            data = json.loads(OPERATOR_CONFIG_FILE.read_text(encoding="utf-8"))
            return bool(data.get("temporary_local_operator_mode", True))
    except Exception:
        pass
    return True


def set_local_operator_mode(enabled: bool) -> None:
    """Enables or disables Temporary Local Operator Mode."""
    global _local_operator_mode_override
    _local_operator_mode_override = bool(enabled)
    try:
        OPERATOR_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        OPERATOR_CONFIG_FILE.write_text(
            json.dumps({"temporary_local_operator_mode": bool(enabled), "updated_at": time.time()}, indent=2),
            encoding="utf-8"
        )
    except Exception:
        pass


# High-Risk / Irreversible Actions requiring explicit per-operation confirmation in Local Operator Mode
DESTRUCTIVE_HIGH_RISK_ACTIONS: set[str] = {
    "delete_file", "rm", "file_delete", "clean_disk",
    "send_message", "whatsapp_send", "whatsapp_automation", "phone_caller", "telegram_remote",
    "ai_trading", "travel_booking_confirm",
    "set_api_key", "privacy_lock", "owner_auth", "user_manager", "change_pin",
    "shell_exec", "terminal_exec",
    "package_install", "remote_control",
    "shutdown_jarvis", "shutdown",
}


def _is_destructive_request(action_name: str, parameters: Optional[dict] = None) -> bool:
    if action_name in DESTRUCTIVE_HIGH_RISK_ACTIONS:
        return True
    if parameters:
        p_act = str(parameters.get("action", "")).lower()
        if p_act in ("delete", "remove", "wipe", "format", "kill", "purge_all", "destroy"):
            return True
        if parameters.get("delete") is True or parameters.get("destructive") is True:
            return True
    return False

# ── Action Security Classification ───────────────────────────────────────────
class SecurityTier(str, Enum):
    PUBLIC              = "PUBLIC"
    AUTHORIZED          = "AUTHORIZED"
    OWNER_ONLY          = "OWNER_ONLY"
    HIGH_RISK_FINANCIAL = "HIGH_RISK_FINANCIAL"

SECURITY_PUBLIC             = SecurityTier.PUBLIC.value
SECURITY_AUTHORIZED         = SecurityTier.AUTHORIZED.value
SECURITY_OWNER_ONLY         = SecurityTier.OWNER_ONLY.value
SECURITY_HIGH_RISK          = SecurityTier.HIGH_RISK_FINANCIAL.value

# Per-request / per-coroutine execution context (defaults strictly to UNKNOWN, fail-closed)
_speaker_context: contextvars.ContextVar[UserRole] = contextvars.ContextVar(
    "current_speaker", default=UserRole.UNKNOWN
)
_current_speaker: UserRole = UserRole.UNKNOWN


def set_current_speaker(role: UserRole | str) -> None:
    """Thread-safe and async-safe: sets speaker role in current context."""
    global _current_speaker
    target_role = UserRole.UNKNOWN
    if isinstance(role, str):
        val = role.strip().upper()
        if val in ("OWNER",):
            target_role = UserRole.OWNER
        elif val in ("LOCAL_OPERATOR", "OPERATOR"):
            target_role = UserRole.LOCAL_OPERATOR
        elif val in ("AUTHORIZED_PERSON", "TRUSTED_PERSON"):
            target_role = UserRole.AUTHORIZED_PERSON
        elif val in ("GUEST", "TEMPORARY_GUEST"):
            target_role = UserRole.TEMPORARY_GUEST
        else:
            target_role = UserRole.UNKNOWN
    elif isinstance(role, UserRole):
        target_role = role

    _current_speaker = target_role
    try:
        _speaker_context.set(target_role)
    except Exception:
        pass


def get_current_speaker() -> str:
    """Returns the active speaker role value, defaulting to UNKNOWN."""
    try:
        return _speaker_context.get().value
    except Exception:
        return _current_speaker.value


def get_current_speaker_role() -> UserRole:
    """Returns the active speaker UserRole enum instance."""
    try:
        return _speaker_context.get()
    except Exception:
        return _current_speaker


@contextlib.contextmanager
def speaker_scope(role: UserRole | str):
    """Context manager to scope speaker identity to a specific request/turn without leaking."""
    target_role = UserRole.UNKNOWN
    if isinstance(role, str):
        val = role.upper()
        for r in UserRole:
            if r.value == val or r.name == val:
                target_role = r
                break
    elif isinstance(role, UserRole):
        target_role = role

    token = _speaker_context.set(target_role)
    try:
        yield
    finally:
        _speaker_context.reset(token)

# Actions strictly restricted to verified Owner even in Local Operator Mode
# (Biometric tampering, identity baseline changes, root system overrides)
SENSITIVE_OWNER_ONLY_ACTIONS: set[str] = {
    "voice_biometrics",
    "adaptive_identity",
    "cyber_security",
    "godmode_assistant",
    "omninet_supertool",
}

# Safe everyday capabilities allowed in Local Operator Mode
LOCAL_OPERATOR_ALLOWED_ACTIONS: Set[str] = {
    # Public Tools
    "weather_report", "web_search", "music_recognition", "youtube_video",
    "video_player", "reminder", "anime_control", "movie_control",
    "google_maps", "creator_info", "mac_deep_scan", "system_status",
    # Safe Everyday Authorized Tools
    "code_helper", "study_copilot", "document_studio", "resume_studio",
    "image_generator", "video_studio", "game_updater", "media_downloader",
    "smart_lights", "excel_writer", "build_guide", "download_manager",
    "concierge_service", "flight_finder", "travel_booking",
    "close_camera", "save_memory", "recall_memory", "undo", "rea_tool",
}

# Tool Classification Catalog
ACTION_SECURITY_LEVELS: Dict[str, str] = {
    # Public (Anyone including guest can ask)
    "weather_report": SECURITY_PUBLIC,
    "web_search": SECURITY_PUBLIC,
    "music_recognition": SECURITY_PUBLIC,
    "youtube_video": SECURITY_PUBLIC,
    "video_player": SECURITY_PUBLIC,
    "reminder": SECURITY_PUBLIC,
    "anime_control": SECURITY_PUBLIC,
    "movie_control": SECURITY_PUBLIC,
    "google_maps": SECURITY_PUBLIC,
    "creator_info": SECURITY_PUBLIC,
    "mac_deep_scan": SECURITY_PUBLIC,
    "download_manager": SECURITY_AUTHORIZED,
    "system_status": SECURITY_PUBLIC,
    
    # Authorized (Owner + Approved Friends/Colleagues)
    "code_helper": SECURITY_AUTHORIZED,
    "study_copilot": SECURITY_AUTHORIZED,
    "document_studio": SECURITY_AUTHORIZED,
    "resume_studio": SECURITY_AUTHORIZED,
    "image_generator": SECURITY_AUTHORIZED,
    "video_studio": SECURITY_AUTHORIZED,
    "game_updater": SECURITY_AUTHORIZED,
    "media_downloader": SECURITY_AUTHORIZED,
    "concierge_service": SECURITY_AUTHORIZED,  # Discovery only; booking is gated
    "flight_finder": SECURITY_AUTHORIZED,      # Search only; booking is gated
    "travel_booking": SECURITY_AUTHORIZED,     # Search is authorized; purchase is high-risk
    "smart_lights": SECURITY_AUTHORIZED,
    "excel_writer": SECURITY_AUTHORIZED,
    "build_guide": SECURITY_AUTHORIZED,
    "close_camera": SECURITY_AUTHORIZED,
    "save_memory": SECURITY_AUTHORIZED,
    "recall_memory": SECURITY_AUTHORIZED,
    "undo": SECURITY_AUTHORIZED,

    # Owner-Only (Private or System Modifications)
    "dev_agent": SECURITY_OWNER_ONLY,
    "autonomous_code_agent": SECURITY_OWNER_ONLY,
    "coding_pipeline": SECURITY_OWNER_ONLY,
    "code_interpreter": SECURITY_OWNER_ONLY,
    "file_controller": SECURITY_OWNER_ONLY,
    "file_processor": SECURITY_OWNER_ONLY,
    "computer_control": SECURITY_OWNER_ONLY,
    "computer_settings": SECURITY_OWNER_ONLY,
    "desktop_control": SECURITY_OWNER_ONLY,
    "browser_control": SECURITY_OWNER_ONLY,
    "system_monitor": SECURITY_OWNER_ONLY,
    "screen_processor": SECURITY_OWNER_ONLY,
    "screen_process": SECURITY_OWNER_ONLY,
    "visual_recon": SECURITY_OWNER_ONLY,
    "phone_caller": SECURITY_OWNER_ONLY,
    "send_message": SECURITY_OWNER_ONLY,
    "cyber_security": SECURITY_OWNER_ONLY,
    "voice_biometrics": SECURITY_OWNER_ONLY,
    "adaptive_identity": SECURITY_OWNER_ONLY,
    "self_learning": SECURITY_OWNER_ONLY,
    "self_repair": SECURITY_OWNER_ONLY,
    "routines": SECURITY_OWNER_ONLY,
    "background_tasks": SECURITY_OWNER_ONLY,
    "background_monitor": SECURITY_OWNER_ONLY,
    "shutdown_jarvis": SECURITY_OWNER_ONLY,
    "manage_monitor": SECURITY_OWNER_ONLY,
    "job_hunter": SECURITY_OWNER_ONLY,
    "rea_tool": SECURITY_AUTHORIZED,
    "telegram_remote": SECURITY_OWNER_ONLY,
    "godmode_assistant": SECURITY_OWNER_ONLY,
    "omninet_supertool": SECURITY_OWNER_ONLY,

    # High-Risk / Financial (Requires explicit owner confirmation card)
    "ai_trading": SECURITY_HIGH_RISK,
}

ACTION_SECURITY_TIERS = ACTION_SECURITY_LEVELS


@dataclass
class UserProfile:
    user_id: str
    name: str
    role: str
    allowed_capabilities: List[str] = field(default_factory=list)
    denied_capabilities: List[str] = field(default_factory=list)
    voice_vector: Optional[List[float]] = None
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%d %H:%M:%S"))
    expires_at: Optional[float] = None  # Epoch timestamp for temporary guests
    is_revoked: bool = False

    def is_expired(self) -> bool:
        if self.expires_at and time.time() > self.expires_at:
            return True
        return False

    def to_dict(self) -> dict:
        return asdict(self)


def _load_users() -> Dict[str, UserProfile]:
    if not USERS_FILE.is_file():
        return {}
    try:
        data = json.loads(USERS_FILE.read_text(encoding="utf-8"))
        res = {}
        for uid, udata in data.items():
            res[uid] = UserProfile(**udata)
        return res
    except Exception as e:
        print(f"[Permissions] ⚠️ Error loading authorized users: {e}")
        return {}


def _save_users(users: Dict[str, UserProfile]) -> None:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    payload = {uid: u.to_dict() for uid, u in users.items()}
    USERS_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _log_audit(event: str, speaker: str, action: str, allowed: bool, detail: str = "") -> None:
    try:
        record = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "event": event,
            "speaker": speaker,
            "action": action,
            "allowed": allowed,
            "detail": detail
        }
        with open(PERM_AUDIT_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except Exception:
        pass


# ── User Authorization Management ─────────────────────────────────────────────

def authorize_person(
    name: str,
    role: str | UserRole = ROLE_AUTHORIZED_PERSON,
    allowed_caps: Optional[List[str]] = None,
    denied_caps: Optional[List[str]] = None,
    duration_minutes: Optional[int] = None,
    voice_vector: Optional[np.ndarray] = None,
    tier: Optional[str | SecurityTier] = None,
    capabilities: Optional[List[str]] = None
) -> dict:
    """
    Authorizes a new person with explicit scoped capabilities.
    Only permitted when called by or confirmed by OWNER.
    """
    users = _load_users()
    clean_name = name.strip()
    uid = f"user_{clean_name.lower().replace(' ', '_')}"
    role_str = role.value if hasattr(role, "value") else str(role)

    expires = None
    if duration_minutes:
        expires = time.time() + (duration_minutes * 60)

    caps = capabilities or allowed_caps or ["weather_report", "web_search", "youtube_video", "study_copilot", "music"]
    denied = denied_caps or ["dev_agent", "file_controller", "system_settings", "ai_trading"]

    vec = voice_vector.tolist() if voice_vector is not None else None

    profile = UserProfile(
        user_id=uid,
        name=clean_name,
        role=role_str,
        allowed_capabilities=caps,
        denied_capabilities=denied,
        voice_vector=vec,
        expires_at=expires,
        is_revoked=False
    )
    users[uid] = profile
    _save_users(users)
    _log_audit("AUTHORIZE_USER", "OWNER", f"Grant {role_str} to {clean_name}", True)

    return {
        "status": "AUTHORIZED",
        "user_id": uid,
        "name": clean_name,
        "role": role_str,
        "allowed_capabilities": caps,
        "expires_in_minutes": duration_minutes or "Unlimited"
    }


def revoke_person(name_or_id: str) -> bool:
    """Revokes permissions for a given user immediately."""
    users = _load_users()
    target_uid = None
    clean_target = name_or_id.lower().strip()

    for uid, u in users.items():
        if uid.lower() == clean_target or u.name.lower() == clean_target:
            target_uid = uid
            break

    if target_uid and target_uid in users:
        users[target_uid].is_revoked = True
        _save_users(users)
        _log_audit("REVOKE_USER", "OWNER", f"Revoked {users[target_uid].name}", True)
        return True
    return False


authorize_user = authorize_person
revoke_user = revoke_person


def list_authorized_users() -> List[dict]:
    """Returns list of active, non-revoked users."""
    users = _load_users()
    active = []
    for u in users.values():
        if not u.is_revoked and not u.is_expired():
            active.append(u.to_dict())
    return active


def match_authorized_user(feature_vector: np.ndarray, threshold: float = 0.68) -> Optional[dict]:
    """
    Checks if incoming acoustic vector matches any enrolled authorized user.
    """
    users = _load_users()
    best_match = None
    best_score = 0.0

    for u in users.values():
        if u.is_revoked or u.is_expired() or not u.voice_vector:
            continue
        ref = np.array(u.voice_vector, dtype=np.float32)
        score = float(np.dot(ref, feature_vector))
        if score > best_score:
            best_score = score
            best_match = u

    if best_match and best_score >= threshold:
        return {
            "user_id": best_match.user_id,
            "name": best_match.name,
            "role": best_match.role,
            "score": best_score,
            "allowed_capabilities": best_match.allowed_capabilities,
            "denied_capabilities": best_match.denied_capabilities
        }
    return None


# ── Action Permission Gatekeeper ──────────────────────────────────────────────

def check_permission(
    first_arg: str | SecurityTier,
    second_arg: Optional[str] = None,
    speaker_name: str = "Unknown",
    parameters: Optional[dict] = None,
    context: Optional[RequestContext] = None
) -> Tuple[bool, str]:
    """
    Evaluates whether the speaker is authorized to run the requested action.
    Supports both signatures:
      check_permission(action_name, speaker_auth_state)
      check_permission(tier, action_name)
      check_permission(..., context=request_context)
    """
    # Normalize inputs
    if isinstance(first_arg, (SecurityTier, str)) and second_arg is not None and (
        isinstance(first_arg, SecurityTier) or first_arg in [t.value for t in SecurityTier]
    ):
        tier_str = first_arg.value if hasattr(first_arg, "value") else str(first_arg)
        action_name = str(second_arg)
        speaker_auth_state = None
    else:
        action_name = str(first_arg)
        speaker_auth_state = str(second_arg) if second_arg is not None else None
        tier_str = ACTION_SECURITY_LEVELS.get(action_name, SECURITY_AUTHORIZED)

    # Resolve active RequestContext
    active_ctx = context or get_request_context()
    if active_ctx is not None:
        active_role = active_ctx.role
        active_origin = active_ctx.origin
    else:
        active_role = get_current_speaker_role()
        active_origin = get_request_origin()

    is_local_origin = active_origin in (RequestOrigin.LOCAL_DESKTOP_GUI, RequestOrigin.LOCAL_MICROPHONE)
    is_remote_origin = active_origin in (RequestOrigin.REMOTE_HTTP, RequestOrigin.ANDROID_GATEWAY, RequestOrigin.TELEGRAM_REMOTE, RequestOrigin.NETWORK_CLIENT)

    if speaker_auth_state is not None:
        norm_auth = str(speaker_auth_state).strip().upper()
        if norm_auth in ("GUEST", "TEMPORARY_GUEST"):
            speaker_auth_state = "TEMPORARY_GUEST"
        elif norm_auth in ("OWNER", "OWNER_AUTHENTICATED"):
            speaker_auth_state = "OWNER_AUTHENTICATED"
        elif norm_auth in ("LOCAL_OPERATOR", "OPERATOR"):
            speaker_auth_state = "LOCAL_OPERATOR"

    # Local Operator privileges are strictly restricted to local origins (Desktop GUI and Microphone).
    # UNKNOWN origins and any remote clients are strictly denied.
    if (active_role == UserRole.LOCAL_OPERATOR or speaker_auth_state == "LOCAL_OPERATOR") and not is_local_origin:
        origin_val = active_origin.value if hasattr(active_origin, 'value') else str(active_origin)
        _log_audit("CHECK_PERM", speaker_name, action_name, False, f"Origin '{origin_val}' denied Local Operator privileges")
        return False, f"Remote requests / origin '{origin_val}' are not authorized for Local Operator mode. Only local desktop GUI and microphone are permitted."

    if speaker_auth_state is None:
        try:
            from core.owner_session import get_owner_session
            owner_sess = get_owner_session()
            if owner_sess.is_owner_session_active() and active_role == UserRole.OWNER:
                speaker_auth_state = "OWNER_AUTHENTICATED"
        except Exception:
            pass

    if speaker_auth_state is None:
        if active_role == UserRole.OWNER:
            try:
                from core.owner_session import get_owner_session
                if get_owner_session().is_owner_session_active():
                    speaker_auth_state = "OWNER_AUTHENTICATED"
                else:
                    speaker_auth_state = "UNKNOWN"
            except Exception:
                speaker_auth_state = "UNKNOWN"
        elif active_role == UserRole.LOCAL_OPERATOR and is_local_origin:
            speaker_auth_state = "LOCAL_OPERATOR"
        elif active_role == UserRole.AUTHORIZED_PERSON:
            speaker_auth_state = "TRUSTED_PERSON"
        elif active_role == UserRole.TEMPORARY_GUEST:
            speaker_auth_state = "TEMPORARY_GUEST"
        else:
            speaker_auth_state = "UNKNOWN"

    # In Local Operator Mode: only explicit LOCAL_OPERATOR role with local origin gets LOCAL_OPERATOR
    if (speaker_auth_state != "OWNER_AUTHENTICATED"
            and active_role == UserRole.LOCAL_OPERATOR
            and is_local_operator_mode_enabled()
            and is_local_origin):
        speaker_auth_state = "LOCAL_OPERATOR"

    # 1. OWNER has full access to PUBLIC, AUTHORIZED, and OWNER_ONLY
    if speaker_auth_state == "OWNER_AUTHENTICATED":
        try:
            from core.owner_session import get_owner_session
            if not get_owner_session().is_owner_session_active():
                _log_audit("CHECK_PERM", speaker_name, action_name, False, "Session expired / not authenticated")
                return False, "Sorry, owner authorization is required for this operation."
        except Exception:
            return False, "Sorry, owner authorization is required for this operation."

        if tier_str == SECURITY_HIGH_RISK:
            return True, "Owner authenticated for high-risk action."
        _log_audit("CHECK_PERM", speaker_name, action_name, True, "Owner granted")
        return True, "Owner authenticated."

    # 2. Public actions are accessible to anyone
    if tier_str == SECURITY_PUBLIC:
        _log_audit("CHECK_PERM", speaker_name, action_name, True, "Public tool granted")
        return True, "Public capability."

    # 3. Temporary Local Operator Mode (Safe everyday tools only; strictly blocks OWNER_ONLY)
    if speaker_auth_state == "LOCAL_OPERATOR":
        if not is_local_origin:
            _log_audit("CHECK_PERM", speaker_name, action_name, False, "Non-local origin denied Local Operator privileges")
            return False, "Local Operator privileges are strictly restricted to local desktop GUI and microphone."

        # High-risk / Destructive operations strictly require human UI confirmation
        if tier_str == SECURITY_HIGH_RISK or _is_destructive_request(action_name, parameters):
            _log_audit("CHECK_PERM", speaker_name, action_name, False, "Destructive action blocked in Local Operator mode without human UI confirmation")
            return False, f"Operation '{action_name}' is high-risk / destructive. In Local Operator Mode, human confirmation via the on-screen UI banner is required."

        # OWNER_ONLY tools strictly require verified Owner
        if tier_str == SECURITY_OWNER_ONLY or action_name in SENSITIVE_OWNER_ONLY_ACTIONS:
            _log_audit("CHECK_PERM", speaker_name, action_name, False, f"OWNER_ONLY action '{action_name}' blocked in Local Operator mode")
            return False, f"Action '{action_name}' is an owner-level capability (OWNER_ONLY) and strictly requires verified Owner authentication (strictly requires owner verification)."

        # Safe Authorized & Public everyday actions
        if tier_str in (SECURITY_PUBLIC, SECURITY_AUTHORIZED) or action_name in LOCAL_OPERATOR_ALLOWED_ACTIONS:
            _log_audit("CHECK_PERM", speaker_name, action_name, True, "Local Operator granted standard desktop action")
            return True, "Local Operator authorized."

        # Unlisted actions default to deny
        _log_audit("CHECK_PERM", speaker_name, action_name, False, f"Action '{action_name}' not in everyday allowlist")
        return False, f"Action '{action_name}' is not in the Local Operator everyday allowlist. Verified Owner required."

    # 3. Authorized Users check
    if speaker_auth_state == "TRUSTED_PERSON":
        users = _load_users()
        user = next((u for u in users.values() if u.name.lower() == speaker_name.lower() and not u.is_revoked), None)
        if user:
            if action_name in user.denied_capabilities:
                _log_audit("CHECK_PERM", speaker_name, action_name, False, "Explicitly denied in user profile")
                return False, f"Sorry {speaker_name}, access to '{action_name}' is restricted by the owner."
            if action_name in user.allowed_capabilities or tier_str == SECURITY_AUTHORIZED:
                _log_audit("CHECK_PERM", speaker_name, action_name, True, "Authorized capability granted")
                return True, "Authorized person granted."

    # 3b. Restricted ENROLLMENT_AUTHORIZED Capability Check
    # Strictly gated for biometric enrollment & recovery; never authorizes personal data or system controls
    if action_name in ("voice_biometrics", "adaptive_identity", "biometric_recovery"):
        try:
            from core.enrollment_capability import get_enrollment_manager
            em = get_enrollment_manager()
            if em.is_enrollment_authorized("biometric_recovery"):
                _log_audit("CHECK_PERM", speaker_name, action_name, True, "Restricted ENROLLMENT_AUTHORIZED granted")
                return True, "Enrollment authorized via native macOS authentication."
        except Exception:
            pass

    # 4. Guest / Unknown person requesting privileged actions
    _log_audit("CHECK_PERM", speaker_name, action_name, False, f"Denied {tier_str} action to {speaker_auth_state}")
    return False, "Sorry, owner authorization is required for this operation."
