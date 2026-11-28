# JARVIS MARK-LVIII: PHASE 3 CHANGELOG

## [58.0.0-phase3] - 2026-11-28
### Added
- **`core/plan_engine.py`**:
  - `PlanEngine`: Multi-step reasoning decomposition, parameter validation, and dependency resolution.
  - `PlanStep` and `ExecutionPlan` dataclasses.
  - Idempotency guard suppressing rapid duplicate executions of non-idempotent tools (`delete_file`, `whatsapp_automation`, `system_shutdown`).
  - Pre-execution confirmation enforcement for destructive system actions.
  - Verification of physical outcomes (file existence and non-zero byte size) prior to completing steps.
- **`memory/memory_manager.py`**:
  - Structured 8-category memory partitions (`identity`, `preferences`, `projects`, `relationships`, `wishes`, `facts`, `task_history`, `notes`).
  - Credential Sanitization Guard (`sanitize_memory_content`) filtering API keys (`AIza...`, `sk-...`, `ghp_...`), JWT tokens, and passwords.
  - Explicit point deletion API (`delete_memory_entry`).
  - Keyword query purge API (`forget_memory_by_query`).
  - Explainable memory provenance API (`get_memory_provenance`).
  - Thread-safe short-term context ring buffer (`ShortTermContext`).
- **Specialist Agents Framework (`agents/` & `core/specialist_orchestrator.py`)**:
  - `agents/coding_dev.md`: Coding & Development Specialist profile.
  - `agents/sysadmin.md`: System Administration Specialist profile.
  - `agents/cybersecurity.md`: Cybersecurity Education & Defense Specialist profile.
  - `agents/productivity.md`: Productivity & Task Specialist profile.
  - `agents/file_doc.md`: File & Document Intelligence Specialist profile.
  - `agents/voice_conv.md`: Voice & Conversation Specialist profile.
  - `agents/personal_mem.md`: Personal Memory Specialist profile.
  - Semantic router integration in `SpecialistOrchestrator.route_query` handling all 9 specialist profiles.
- **Model Router & Fallback Ladder (`core/model_router.py`)**:
  - `OperationMode.ADAPTIVE_SMART`: Probes local Ollama health and automatically falls back to cloud Gemini/OpenAI on timeout.
  - Preserved strict `LOCAL_PRIVATE_MODE` privacy boundary preventing packet egress.
- **`tests/test_phase_3_ai_brain.py`**:
  - 10 unit and integration tests covering memory partitions, sanitization, ring buffer, specialist routing, router modes, plan execution, and idempotency.

### Changed
- `memory/memory_manager.py`: Updated `_CATEGORY_LABELS` and `_score()` to support raw key and partitioned query evaluation.
- `core/model_router.py`: Enhanced `generate()` dispatcher with local health check and adaptive routing.

### Verified
- 188/188 tests passing across 24 test suites. Zero regressions.
