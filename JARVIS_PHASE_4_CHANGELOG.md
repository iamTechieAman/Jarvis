# JARVIS MARK-LVIII: PHASE 4 CHANGELOG

## [58.0.0-phase4] - 2026-11-28
### Added
- **`core/multimodal_vision.py`**:
  - `MultimodalVisionEngine`: Unified computer vision engine for images, desktop screenshots, document analysis, and optical camera frames.
  - Fail-closed permission checking via `permissions.check_permission` for screen and camera access.
  - `sanitize_visual_text`: Robust prompt injection defense and financial credential/card redaction.
  - PyMuPDF-based document and PDF text extraction with page-level metrics and untrusted data tags.
  - Optical camera frame acquisition with explicit active indicator tracking (`is_camera_active`).
- **`actions/screen_vision.py`**:
  - Upgraded to support both live desktop screenshots and user-provided image files (`image_path`).
  - Integrated with `core.multimodal_vision` for injection containment and payment lockouts.
- **`core/specialist_orchestrator.py`**:
  - Added `VISION` specialist domain routing for screen and image inquiries.
- **`tests/test_phase_4_multimodal_vision.py`**:
  - 10 unit and regression tests covering image ingestion, screen capture permissions, camera permissions, prompt injection immunity, sensitive redaction, document extraction, vision routing, and privacy modes.

### Changed
- `actions/screen_vision.py`: Extended `TOOL` parameter schema to support `image_path`.
- `core/specialist_orchestrator.py`: Updated semantic classifier for screen and visual perception keywords.

### Verified
- 198/198 tests passing across 25 test suites. Zero regressions.
