# JARVIS MARK-LVIII: PHASE 3 MEMORY ARCHITECTURE REPORT

**Date:** 2026-11-28  
**Author:** Aman Kumar (@iamTechieAman)  
**System Status:** Production Ready  
**Branch:** `mark-lviii-upgrade`  

---

## 1. Structured Partitioning

Long-term memory is partitioned into 8 distinct category spaces:
1. `identity`: Core user profile fields (name, age, city, language preference, address). Always retained in core context.
2. `preferences`: Persistent behavioral, coding, and workflow preferences.
3. `projects`: Ongoing user projects, goals, repositories, and development tracks.
4. `relationships`: People, colleagues, family, and associated personal context.
5. `wishes`: Future intentions, aspirational projects, and roadmaps.
6. `facts`: User-approved knowledge items and permanent factual assertions.
7. `task_history`: Summaries of recently completed autonomous tasks.
8. `notes`: General unstructured notes.

---

## 2. Privacy & Credential Sanitization Guard

To prevent API keys, private tokens, passwords, and authorization headers from leaking into memory storage:
- Implemented `sanitize_memory_content(text: str) -> str`.
- Automatically redacts Google API keys (`AIza...`), OpenAI/Anthropic keys (`sk-...`), GitHub tokens (`ghp_...`, `gho_...`), Slack tokens (`xoxb-...`), JWT Bearer tokens, and inline passwords/secrets into `[REDACTED_CREDENTIAL]`.
- Applied automatically across both `remember()` and short-term context ingest.

---

## 3. Explicit Memory Correction & Deletion

- **`delete_memory_entry(category: str, key: str) -> bool`**: Explicit point deletion of stored keys.
- **`forget_memory_by_query(query: str) -> int`**: Keyword-based search and purge across all memory categories, returning total deleted items.
- **`get_memory_provenance(query: str) -> list[dict]`**: Transparent inspection API exposing match score, partition category, key name, stored value, and modification date.
- **`ShortTermContext`**: In-memory ring buffer (thread-safe, capacity-capped) tracking recent conversation turns isolated per speaker.
