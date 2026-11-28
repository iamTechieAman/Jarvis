# JARVIS MARK-LVIII: PHASE 3 SPECIALIST AGENTS REPORT

**Date:** 2026-11-28  
**Author:** Aman Kumar (@iamTechieAman)  
**System Status:** Production Ready  
**Branch:** `mark-lviii-upgrade`  

---

## 1. Specialist Agents Framework

JARVIS Mark-LVIII unifies domain-specific intelligence under `core/specialist_orchestrator.py` and modular agent profiles in `agents/`:

1. **General Intelligence Agent (`general.md`)**:
   - Universal autonomous workflow orchestration, multi-turn task completion, writing, and formatting.
2. **Coding & Development Specialist (`coding_dev.md`)**:
   - Systems programming, syntax repair, refactoring, test execution, and architecture compliance.
   - Tools: `file_processor`, `write_file`, `dev_agent`, `code_helper`, `terminal_runner`.
3. **Research & Web Specialist (`researcher.md`)**:
   - Multi-source citation verification, deep web reading, literature review, and fact synthesis.
   - Tools: `search_web`, `fetch_page`, `file_processor`.
4. **System Administration Specialist (`sysadmin.md`)**:
   - OS-level diagnostics, Apple Silicon telemetry, process monitoring, disk space, and network health.
   - Tools: `system_status`, `computer_control`, `mac_deep_scan`, `network_status`.
5. **Cybersecurity Education & Defensive Specialist (`cybersecurity.md`)**:
   - Threat modeling, vulnerability scanning, permission audits, zero-trust boundary verification.
   - Tools: `red_team_engine`, `cyber_security`, `security_audit`, `permission_checker`.
6. **Productivity & Task Specialist (`productivity.md`)**:
   - Non-repeating reminders, schedule orchestration, routine tracking, calendar integration.
   - Tools: `reminder`, `routines`, `timer`, `task_manager`, `notes`.
7. **File & Document Intelligence Specialist (`file_doc.md`)**:
   - PDF analysis, document synthesis, markdown processing, and artifact integrity verification.
   - Tools: `file_processor`, `document_studio`, `pdf_reader`, `write_file`, `file_tracker`.
8. **Voice & Conversation Specialist (`voice_conv.md`)**:
   - Trilingual fluency (Hindi, English, Hinglish), natural prosody, Barge-In interruption handling.
   - Tools: `conversation_state`, `tts`, `voice_intelligence`, `language_detector`.
9. **Personal Memory Specialist (`personal_mem.md`)**:
   - Long-term memory curation, credential filtering, provenance auditing, and forgetting APIs.
   - Tools: `recall_memory`, `remember`, `forget`, `get_memory_provenance`.

---

## 2. Multi-Specialist Coordination

When an inquiry spans multiple domains (e.g. astrophysical theory combined with mythological cosmology, or coding security combined with sysadmin telemetry), `SpecialistOrchestrator.route_query` coordinates parallel execution across specialists and synthesizes a structured, attributed response.
