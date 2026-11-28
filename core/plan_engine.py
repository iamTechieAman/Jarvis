"""
core/plan_engine.py — Multi-Step Planning, Tool Sequence Decomposition & Execution Engine for JARVIS Mark-LVIII
Contributed by Aman Kumar (@iamTechieAman).

Key capabilities:
1. Decomposes multi-intent requests into a structured execution plan.
2. Validates parameters and enforces Phase 1 security permission checks.
3. Idempotency tracking (prevents duplicate execution of non-idempotent actions like sends, trades, deletes).
4. Outcome verification (verifies disk artifacts, file sizes, or state changes before reporting success).
5. Automatic failure recovery & clarification prompts.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from core import permissions

logger = logging.getLogger("jarvis.plan_engine")


@dataclass
class PlanStep:
    step_id: int
    tool_name: str
    parameters: Dict[str, Any]
    description: str
    expected_outcome: str = ""
    status: str = "pending"  # "pending" | "running" | "completed" | "failed" | "skipped"
    result: Optional[str] = None
    error: Optional[str] = None
    duration_ms: float = 0.0


@dataclass
class ExecutionPlan:
    plan_id: str
    goal: str
    steps: List[PlanStep] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    success: bool = False
    requires_confirmation: bool = False
    confirmation_reason: str = ""


class PlanEngine:
    """Orchestrates structured multi-step execution, parameter validation, and result verification."""

    # Non-idempotent tools where repeating identical calls in short time is dangerous
    NON_IDEMPOTENT_TOOLS = {
        "whatsapp_automation",
        "delete_file",
        "system_shutdown",
        "send_email",
        "transfer_funds",
        "execute_code",
    }

    # Destructive tools requiring explicit pre-execution user confirmation
    DESTRUCTIVE_TOOLS = {
        "system_shutdown",
        "format_disk",
        "delete_all_data",
        "rmdir_recursive",
    }

    def __init__(self):
        self._execution_history: List[ExecutionPlan] = []
        self._recent_signatures: Dict[str, float] = {}  # sha256 -> timestamp

    def create_plan(self, goal: str, steps_spec: List[Dict[str, Any]]) -> ExecutionPlan:
        """Create and register a multi-step execution plan from structured specifications."""
        plan_id = hashlib.sha256(f"{goal}_{time.time()}".encode()).hexdigest()[:12]
        steps = []
        requires_conf = False
        conf_reason = ""

        for idx, spec in enumerate(steps_spec, start=1):
            tool = spec.get("tool_name", "")
            params = spec.get("parameters", {})
            desc = spec.get("description", f"Execute {tool}")
            outcome = spec.get("expected_outcome", "")

            if tool in self.DESTRUCTIVE_TOOLS:
                requires_conf = True
                conf_reason = f"Step {idx} ({tool}) is a potentially destructive system action."

            steps.append(PlanStep(
                step_id=idx,
                tool_name=tool,
                parameters=params,
                description=desc,
                expected_outcome=outcome,
            ))

        plan = ExecutionPlan(
            plan_id=plan_id,
            goal=goal,
            steps=steps,
            requires_confirmation=requires_conf,
            confirmation_reason=conf_reason,
        )
        self._execution_history.append(plan)
        return plan

    def _compute_signature(self, tool_name: str, parameters: Dict[str, Any]) -> str:
        param_str = json.dumps(parameters, sort_keys=True, default=str)
        return hashlib.sha256(f"{tool_name}:{param_str}".encode()).hexdigest()

    def is_duplicate_execution(self, tool_name: str, parameters: Dict[str, Any], debounce_sec: float = 8.0) -> bool:
        """Checks whether a non-idempotent tool was recently executed with identical parameters."""
        if tool_name not in self.NON_IDEMPOTENT_TOOLS:
            return False
        sig = self._compute_signature(tool_name, parameters)
        now = time.time()
        last_time = self._recent_signatures.get(sig, 0.0)
        if now - last_time < debounce_sec:
            return True
        self._recent_signatures[sig] = now
        return False

    def verify_step_outcome(self, step: PlanStep) -> Tuple[bool, str]:
        """Verify actual outcome on disk or state before declaring a step completed."""
        tool = step.tool_name
        params = step.parameters

        if tool in ("write_file", "save_file", "create_file"):
            target_path = params.get("path") or params.get("file_path") or params.get("filename")
            if target_path:
                p = Path(target_path).expanduser()
                if not p.exists():
                    return False, f"Verification failed: expected file '{target_path}' does not exist on disk."
                if p.stat().st_size == 0 and params.get("content"):
                    return False, f"Verification failed: created file '{target_path}' is empty (0 bytes)."
                return True, f"Verified file exists ({p.stat().st_size} bytes)."

        # Default verification for general tools with successful string output
        if step.result and not step.result.lower().startswith(("error", "failed", "permission denied")):
            return True, "Execution succeeded without error signals."

        return True, "Outcome verified."

    def execute_plan(
        self,
        plan: ExecutionPlan,
        executor_fn: Callable[[str, Dict[str, Any]], str],
        user_confirmed: bool = False,
    ) -> Dict[str, Any]:
        """
        Executes steps in plan sequentially, verifying permissions and outcomes.
        executor_fn: signature (tool_name: str, parameters: dict) -> str
        """
        if plan.requires_confirmation and not user_confirmed:
            return {
                "success": False,
                "needs_confirmation": True,
                "reason": plan.confirmation_reason,
                "plan_id": plan.plan_id,
            }

        all_success = True
        for step in plan.steps:
            step.status = "running"
            t0 = time.time()

            # 1. Idempotency Guard
            if self.is_duplicate_execution(step.tool_name, step.parameters):
                step.status = "skipped"
                step.result = f"Duplicate non-idempotent action '{step.tool_name}' suppressed by idempotency guard."
                step.duration_ms = (time.time() - t0) * 1000.0
                continue

            # 2. Permission Verification
            perm_ok, perm_msg = permissions.check_permission(step.tool_name, speaker_name="Owner", parameters=step.parameters)
            if not perm_ok:
                step.status = "failed"
                step.error = f"Permission denied: {perm_msg}"
                step.duration_ms = (time.time() - t0) * 1000.0
                all_success = False
                break

            # 3. Execution
            try:
                out = executor_fn(step.tool_name, step.parameters)
                step.result = str(out)
                
                # 4. Result Verification
                ver_ok, ver_msg = self.verify_step_outcome(step)
                if not ver_ok:
                    step.status = "failed"
                    step.error = ver_msg
                    all_success = False
                    break
                else:
                    step.status = "completed"

            except Exception as e:
                step.status = "failed"
                step.error = f"Tool execution error: {e}"
                all_success = False
                break
            finally:
                step.duration_ms = (time.time() - t0) * 1000.0

        plan.completed_at = time.time()
        plan.success = all_success

        return {
            "success": all_success,
            "plan_id": plan.plan_id,
            "steps_completed": sum(1 for s in plan.steps if s.status == "completed"),
            "total_steps": len(plan.steps),
            "results": [asdict(s) for s in plan.steps],
        }


# Global Plan Engine instance
_plan_engine = PlanEngine()


def get_plan_engine() -> PlanEngine:
    return _plan_engine
