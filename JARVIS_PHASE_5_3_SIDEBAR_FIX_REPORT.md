# JARVIS MARK LVIII — PHASE 5.3: SIDEBAR FIX REPORT
**Author:** Aman Kumar (`@iamTechieAman`)  
**Date:** November 28, 2026  
**Status:** COMPLETED & VERIFIED  
**Branch:** `mark-lviii-upgrade`  

---

## 1. Overview & Problem Definition

In previous versions of JARVIS Mark-LVIII:
- The left navigation sidebar (`gui/perplexity_nav.py`) had 18 buttons visible to the user, but clicking buttons 4 through 17 failed to reliably display the requested views.
- Active button highlight states (`set_active(True)`) were only managed for the first 3 modes (`search`, `chat`, `hud`). As a result, when a user clicked "Memory" or "Settings", the visual cyan pill remained stuck on "AI Search" or "Assistant".
- The application spawned unmanaged floating overlays over `centralWidget()`. These overlays intercepted mouse events, suffered from stacking and clipping bugs, and caused ghost clicks where buttons underneath were clicked unintentionally.
- The main content area periodically rendered completely blank if no search results were loaded, leading the user to believe the application was unresponsive.

---

## 2. Technical Modifications Implemented

### 2.1. Unified Navigation Mapping & Active Indicators (`gui/perplexity_nav.py`)
- Added `page_selected = pyqtSignal(str, int)` signal emitting the canonical `page_id` string and its corresponding 0-indexed integer `page_idx`.
- Standardized `_nav_map` mapping all 17 page destinations:
  ```python
  self._nav_map = {
      "search": (self._btn_search, 0),
      "chat": (self._btn_chat, 1),
      "hud": (self._btn_hud, 2),
      "news": (self._btn_news, 3),
      "library": (self._btn_library, 4),
      "tasks": (self._btn_tasks, 5),
      "memory": (self._btn_memory, 6),
      "identity": (self._btn_identity, 7),
      "voice_lab": (self._btn_voice_lab, 8),
      "speakers": (self._btn_speakers, 9),
      "local_ai": (self._btn_local_ai, 10),
      "companion": (self._btn_companion, 11),
      "privacy": (self._btn_privacy, 12),
      "plugins": (self._btn_plugins, 13),
      "remote": (self._btn_remote, 14),
      "diagnostics": (self._btn_diagnostics, 15),
      "settings": (self._btn_settings, 16),
  }
  ```
- Implemented `_select_page(page_id: str)`:
  - Iterates through `_nav_map` and sets `btn.set_active(pid == page_id)` for **all** buttons.
  - Ensures exactly one navigation button holds the active cyan indicator at any given moment.
  - Emits `page_selected.emit(page_id, idx)`, `mode_selected.emit(idx)` (for indices 0–2), and `settings_action.emit(page_id)`.
- Wired `_btn_new` ("➕ New Thread") to `_on_new_thread_clicked()`, emitting `new_chat_clicked` and transitioning cleanly to `search` (Page 0).

### 2.2. Expansion of Central QStackedWidget to 17 Views (`gui/perplexity_workspace.py`)
- Extended `_stack` from 3 pages to 17 full pages (Indices 0 through 16):
  - **Index 0:** `_search_view` (AI Search)
  - **Index 1:** `_chat_view` (Assistant)
  - **Index 2:** `_hud_container` (Voice HUD with live Arc Reactor)
  - **Index 3:** `_news_view` (Discover / News)
  - **Index 4:** `_library_view` (Library)
  - **Index 5:** `_tasks_view` (Tasks & Routines)
  - **Index 6:** `_memory_view` (Memory & Knowledge Vault)
  - **Index 7:** `_identity_view` (Identity & Biometrics with embedded `IdentityAuthOverlay`)
  - **Index 8:** `_voice_lab_view` (Voice Lab & TTS Tuning)
  - **Index 9:** `_speakers_view` (Multi-Speaker Diarization)
  - **Index 10:** `_local_ai_view` (Local AI Models & Ollama Integration)
  - **Index 11:** `_companion_view` (Android Gateway & Device Bridge)
  - **Index 12:** `_privacy_view` (Privacy Center & Audit Logs)
  - **Index 13:** `_plugins_view` (Plugin Ecosystem & Integrations)
  - **Index 14:** `_remote_view` (Mobile Remote Control & WebSockets)
  - **Index 15:** `_diagnostics_view` (System Diagnostics & Resource Telemetry)
  - **Index 16:** `_settings_view` (Settings & Configuration Engine)
- Created helper methods `_make_section_card` and `_make_page_container` to provide clean, cybernetic cards with category icons, live metrics, action buttons, and informative empty states.
- Implemented `ensure_empty_state()` to dynamically re-surface `_search_hero` and `_chat_hero` whenever zero cards exist, eliminating 100% of blank canvas occurrences.

### 2.3. Window Controller Integration & Overlay Cleanup (`gui/window.py`)
- Connected `self._sidebar.page_selected.connect(self._on_sidebar_page)` in `MainWindow.__init__`.
- Connected `self._workspace.page_changed.connect(lambda idx: self._on_sidebar_page(...))` to ensure bidirectional synchronization.
- Implemented `_close_all_overlays(self)` to safely hide and delete any lingering floating modals prior to page transitions.
- Routed all sidebar actions and menu calls (`_open_library_panel`, `_open_memory_panel`, `_open_identity_panel`, etc.) through `_on_sidebar_page`.

---

## 3. Verification & Results

1. **Active State Synchronization**: Clicking any sidebar button now reliably updates the active cyan left border, highlighted icon, and background hover color, while de-activating the previous button.
2. **Elimination of Ghost Overlays**: All functional screens are now embedded directly into the central workspace stack, completely removing floating window conflicts, clipping, and z-order interference.
3. **Guaranteed Non-Blank Display**: All 17 pages contain informative titles, metrics, action buttons, or hero search prompts.
