# JARVIS Mark LVII — AntiSlopUI Audit & Command-Center Overhaul

**Status:** Partial implementation committed on `feature/antislop-command-center-overhaul`. Targeted Linux CI passes for changed-module compilation and 14 focused regression tests; native macOS/M1 validation remains outstanding.
**Target:** Native PyQt6 desktop app on Apple Silicon MacBook Air M1 (8 GB unified memory / 256 GB SSD), with the remote FastAPI dashboard treated as a separate surface.
**Design reference:** User-supplied Iron Man transparent-armor engineering schematic + JARVIS screenshots (Voice HUD, AI Search, Assistant, Discover, Library, Tasks, Memory, Identity, Voice Lab, Multi-Speaker, Local AI, Android Gateway, Privacy, Plugins, Remote Control, Settings and Diagnostics).
**Design method:** AntiSlopUI v3.0.0. Upstream: https://github.com/Vanszs/AntiSlopUI

## 1. Scope and source-of-truth

The production desktop UI is the PyQt6 application:
- `ui.py` — `JarvisUI` thread-safe facade.
- `gui/window.py` — `MainWindow`, app shell, sidebar, header, drawers, status strip and panels.
- `gui/hud.py` — central voice/reactor canvas and state caption.
- `gui/reactor.py` — software-rendered 3D point-cloud reactor.
- `gui/theme.py` — semantic colour palette, system values, live accent.
- `gui/style.py` — typography and shared button/control styles.
- `gui/perplexity_workspace.py` / `gui/perplexity_nav.py` / `gui/perplexity_composer.py` — workspace modes and composer.
- `gui/metrics.py` — system telemetry.
- `main.py`, `core/wake_word.py`, `core/audio_devices.py`, `core/tts.py` — voice/audio lifecycle.

`dashboard/static/app.html` is a separate remote dashboard. Do not apply desktop UI assumptions to it, and do not use it as evidence that the native Mac app has been fixed.

Follow `AGENTS.md`: Qt widgets are created and mutated only on the Qt main thread; workers/tools communicate through the `JarvisUI` facade and queued Qt signals. Use the current project dependencies; do not migrate to React, Next.js, Electron or a webview.

## 2. Existing findings verified from source

| Priority | Finding | Evidence | Required correction |
|---|---|---|---|
| P0 | UI can label the microphone live based only on mute state; stream lifecycle is not part of the same status decision. | `gui/window.py:_refresh_status_strip` currently maps `_muted=False` to `MIC · LIVE`; `main.py:_listen_audio` owns the actual InputStream lifecycle. | Add explicit stream lifecycle telemetry and distinguish permission, starting, active, degraded, muted, sleeping, disconnected and error. Never display LISTENING solely because a boolean says unmuted. |
| HIGH | Wake readiness, enabled state and awake state are separate but the header/footer does not show all relevant state. | `main.py:_wake_state`; `gui/window.py:_wake_state` and `_refresh_wake_btns`. | Render wake detector readiness separately from wake-word enabled and assistant awake. An installed model is not proof that its inference thread is running. |
| HIGH | Voice HUD is mostly a standalone particle sphere plus a generic caption, while the screenshot reference suggests a richer machine/system identity. | `gui/hud.py:paintEvent`; `gui/reactor.py:Reactor3D.paint`. | Retain the sphere as a live voice-reactive subsystem, but make the main visual language a restrained engineering console with system map, machine state and meaningful live telemetry. |
| HIGH | The workspace's existing cards and suggestion pills repeat the same anatomy and emojis. | `gui/perplexity_workspace.py:SuggestionPill`, `ChatMessageCard`, `ResearchAnswerCard`. | Vary layouts by content purpose; replace functional emoji with one consistent vector icon set; preserve native Qt controls and actual actions. |
| HIGH | Panels shown in the supplied screenshots can appear empty or like heading-only placeholders. | Screenshot review; individual panel code still needs per-surface interaction audit. | Every panel must have real data, a useful empty state with one next action, loading, error/retry, and success states. Do not invent rows, metrics, status or sample content. |
| HIGH | UI state text may imply more than the underlying runtime knows. | `gui/window.py:_apply_state`, `gui/hud.py:paintEvent`, `main.py:_listen_audio`. | Create a single state model with source-of-truth telemetry. UI must not claim listening, connected, ready, online, verified or complete without the corresponding source signal. |
| HIGH | Hardware temperature/GPU telemetry may be unavailable on Apple Silicon. | `gui/metrics.py:_get_gpu`, `_get_temp`; unsupported probes return negative sentinel values. | Render unavailable as “Not exposed by this system” / “N/A”; never substitute zero or a fabricated temperature/GPU percentage. |
| MEDIUM | Font roles are system sans + mono, without a stronger distinction between display, body and technical metadata. | `gui/style.py:DISPLAY_FAMILIES`, `MONO_FAMILIES`. | Use an intentional display/body pairing with system fallbacks, reserve mono for telemetry/code only, and use a compact 1.2 scale for dense data. Do not download or bundle fonts. |
| MEDIUM | Several labels and state chips use decorative pill styling and symbols. | `gui/window.py:_build_header`, `gui/style.py:btn_css`, shared widgets. | Reserve pills for true status; use quiet rectangular controls, strong active navigation, consistent focus, and no scaling hover. |

## 3. Visual direction — “Holographic Engineering Console”

Do not copy Iron Man assets, movie logos, copyrighted armour renders or a film UI pixel-for-pixel. Translate the supplied reference into an original JARVIS visual identity:
- A deep ink / graphite workbench, not pure #000000 everywhere. Use distinct surface elevations and fine neutral borders.
- Existing cyan/teal token is already part of this repository's visual identity; retain it as the primary signal and use it sparingly. Add warm machined-brass/amber for attention and a restrained crimson state for critical faults. Do not create a rainbow or apply a gradient to every panel.
- The engineering schematic may use fine red/copper line work, orbital circles, dimension ticks and callout leaders. Keep annotation density low enough to remain legible.
- Main centrepiece: an original, transparent/exploded MacBook Air M1 schematic showing the logic board, unified-memory package, SSD, battery, fans/thermal path (where applicable), ports, display and input devices. This is an explanatory illustration, not an assertion that the physical system exposes those sensors.
- Place live readings in separate labels sourced from `psutil` or another verified platform API. Label readings with units and freshness. Use “Unavailable” when the OS does not expose a value.
- Use the existing software renderer / QPainter / NumPy route. Do not add a heavy WebGL/Three.js/WebGPU stack for an 8 GB M1 laptop.
- Ambient movement: one subtle reactor breathing motion plus state-driven transitions. No perpetual parallax, no typewriter copy, no particle storm behind every panel. Pause or render static under reduced-motion settings.
- The user’s reference has a red/gold transparent mechanical schematic on a navy engineering sheet. Use that as the art-direction reference, while preserving JARVIS's distinctive restrained teal status language.

## 4. Colour, type and component contract

Use semantic tokens in `gui/theme.py`; no new hard-coded colours sprinkled across components.
- Background: deep graphite / ink with 3 clearly distinguishable surface levels.
- Main text: high-contrast warm white; secondary text must remain readable, not grey-on-black decoration.
- Brand: repository's established cyan/teal, retained deliberately rather than replaced by generic violet gradients.
- Accent: warm amber/brass for thought/speaking/attention; green only for confirmed healthy/ready; red only for faults, disabled mic or dangerous state.
- Status must never rely on colour alone. Every state has text and, where useful, an icon.
- Target contrast: body text at least 4.5:1; large text and UI boundaries at least 3:1. Measure actual pairs before marking PASS.
- Maximum two font families; display face distinct from body, mono only for numeric/technical readouts; use system fallback chains.
- No gradient-text headings, generic 3-card feature grids, emoji functional icons, uniform pill buttons, scaling hover, or glassmorphism as the default surface.
- Use real QPushButton/QToolButton/QLineEdit/QComboBox/QDialog semantics; icon-only controls get accessible names/tooltips; focus is visible.
- Avoid a global stylesheet that flattens every component into identical cards. Give each functional domain a layout that reflects its information.

## 5. Information architecture

Preserve the capabilities and navigation, but regroup them into task-oriented sections:
1. **Command** — AI Search, Assistant, Voice HUD.
2. **Knowledge** — Discover, Library, Memory.
3. **Automation** — Tasks & Routines, Plugins.
4. **Voice & Models** — Voice Lab, Multi-Speaker, Local AI Models.
5. **Devices** — Android Gateway, Remote Control.
6. **System** — Diagnostics, Settings, Privacy, Identity & Access.

The main workspace should not permanently show all modules at once. The selected task owns the content area. Use a contextual right rail only when it carries relevant source/context/system data. Keep the universal composer anchored but make sure it never covers the last line of content or overlays interactive panel controls.

## 6. AI/product logic — make the interface reflect actual intelligence

Build a transparent orchestration layer rather than adding “AI-looking” animation:
- Intent classification: answer, research, coding, document, system control, scheduling, cybersecurity assessment, or clarification.
- Planner: produce a compact visible plan only for multi-step work; keep trivial questions direct.
- Tool router: choose tools by capability, permission, timeout, platform and current provider. Avoid sending a task to a tool that cannot run on the current OS.
- Execution: read-only operations can proceed within scope; external side effects, file deletion/overwrite, messages, purchases, device control, privilege changes and destructive security actions need a clear user confirmation.
- Results: show evidence, tool activity, source citations, changed files and verification status. Clearly distinguish “attempted”, “completed”, “failed” and “unverified”.
- Memory: retrieve only relevant memories, show what is saved, and provide user control to inspect/delete.
- Recovery: retries must be bounded, idempotent where possible, and visible. A fallback model/provider must be identified accurately.
- Do not claim that JARVIS is conscious, has feelings, or is inherently smarter than Claude/Gemini. Make it personable through a stable tone, context continuity, proactive suggestions with opt-out, consistent voice, and reliable execution. Benchmark capability rather than making superiority claims.
- Website crawling/scraping and REA/security analysis must stay within user-owned or explicitly authorized targets. Respect robots/terms/rate limits; no credential theft, stealth, persistence, destructive exploitation or unauthorised intrusion.

## 7. Microphone and wake-word truth contract

Implement stream telemetry as a first-class state model, not a cosmetic label:
- `UNINITIALIZED`: stream lifecycle not started.
- `REQUESTING_PERMISSION`: OS microphone permission request pending.
- `STARTING`: device chosen and stream open is being attempted.
- `ACTIVE`: sounddevice InputStream is open AND callbacks are arriving inside a freshness window.
- `DEGRADED`: callbacks report device/overflow errors or callback freshness has expired.
- `MUTED`: user intentionally muted input; do not show “listening”.
- `SLEEPING`: wake-word mode is enabled and assistant is asleep; local wake detector may still be active.
- `WAKE_DETECTOR_READY`: wake detector model loaded and inference loop running; not the same as live assistant listening.
- `DISCONNECTED` / `ERROR`: stream failed or device disappeared.

Implementation rules:
1. Add a thread-safe telemetry snapshot in the audio runtime. Track stream-open success, last callback monotonic timestamp, callback count, latest sounddevice status/error, selected input device name, and detector running/ready state.
2. Callback work remains bounded: update primitive counters/timestamps and enqueue data; no file I/O, model inference, heavy NumPy work or widget calls on the audio callback thread.
3. Emit UI updates through a Qt signal via `JarvisUI`. Never mutate Qt from the audio thread.
4. UI refreshes from a snapshot at a bounded cadence; it must not create a signal storm.
5. If no callback arrives within the freshness window, status changes to DEGRADED and explains that the input stream opened but no fresh frames are arriving.
6. Stream shutdown, exceptions, reconnects and device changes each update the state deterministically.
7. Auto-sleep must not stop the local wake detector; waking must reset the speech inactivity clock. If wake detector failed to start, do not imply wake-on-voice is available.
8. Voice Match / owner verification is separate from microphone health. Do not conflate “mic active” with “speaker verified”.

## 8. MacBook Air M1 visualization and telemetry

- Add a local machine panel with an original transparent/exploded M1 MacBook schematic; keep the image visually rich but low-power.
- Use `psutil` for CPU, memory, disk, process and network counters where available.
- Display RAM as used / total and percentage; clearly state it is shared unified memory, not a separate GPU memory pool.
- Display disk used / total and read/write only if supported by a measured source.
- Display thermal/temperature only when a supported macOS API provides it. If not available, label it N/A. Do not infer SoC temperature from CPU load.
- Display GPU utilization only if a valid Apple Silicon source can be read; otherwise N/A.
- Include sensor source and updated-at time. Stale readings must be visually marked.
- Never display example values as real system values, and never use a stock NVIDIA GPU readout on the M1.
- Do not run frequent power-intensive probes. Cache slow metrics and poll on a reasonable interval; pause nonessential animations while window is hidden or app is backgrounded.

## 9. AntiSlopUI required audit

Before each surface is marked complete, report PASS / FAIL / N-A / UNVERIFIED with a concrete evidence pointer:
- Colour: no generic purple/indigo; no gradient headlines; semantic tokens; measured contrast.
- Type: distinct display/body roles, bounded weights and readable technical numbers.
- Layout: varying anatomy and content-driven widths; no repeated identical card grids.
- Components: no emoji functional icons; no scaling hover; no excessive pills; no default glass surfaces.
- States: meaningful loading, empty, error, disconnected, stale, success and disabled states.
- Accessibility: keyboard navigation, visible focus, labels, accessible icon-only controls, text status in addition to colour, reduced motion.
- Semantics: actual Qt controls, focus order, dialog close handling and announcements where supported by Qt.
- Performance: no heavy 3D dependency; no expensive layout rebuild every frame; no unbounded timer/subscription; worker/UI thread separation.
- Copy: specific action labels, no invented metrics or unsubstantiated claims.
- Count P0/HIGH tells per element per AntiSlopUI rules. Any P0 or 3+ P0/HIGH tells blocks delivery. UNVERIFIED P0 blocks too.

## 10. Regression / acceptance tests

### UI
- Open every sidebar section; confirm useful content or an explicit honest empty state.
- Test 940×620, 1280×800 and 1440×900 layouts; no clipped composer, inaccessible controls or horizontal overflow.
- Keyboard-only navigation: tab order, focus ring, Enter/Space activation, Escape closes overlays.
- Reduced-motion mode keeps the UI legible and static.
- Check contrast ratios with a script and record measured pairs.

### Microphone / wake
- Mic permission denied: show ERROR/permission guidance, never LISTENING.
- Mic device missing or removed: show DISCONNECTED/DEGRADED and recover cleanly.
- Stream opens but callback stops: stale frame timestamp flips UI to DEGRADED.
- Muted: no LISTENING claim.
- Wake-word on and assistant asleep: show SLEEPING + detector ready/not-ready independently.
- Wake-word detector failure: fallback is explicit; no fake WAKE READY status.
- Unmute/device switch/reconnect: status follows stream lifecycle and callback freshness.

### Mac / telemetry
- Apple Silicon M1: memory/CPU/network/disk should use actual host readings.
- Unsupported temperature/GPU: N/A, never 0%.
- Verify UI idle CPU, renderer frame rate and memory footprint; target low idle overhead.

### AI orchestration
- Test answer/research/code/document/system-control paths and provider fallback.
- Verify every tool status corresponds to actual tool result; failed/unverified is never shown as completed.
- Destructive action confirmation cannot be self-approved by the model.
- Test local-only mode and network unavailable.
- Security research only runs against a supplied authorized target and respects explicit scope.

## 11. Do not do

- Do not rewrite the native application in React or convert the desktop app into a browser page.
- Do not install a large 3D engine or GPU-heavy dependency for the MacBook visualization.
- Do not use generated placeholder metrics, fake “online/listening/ready” states, fake test pass counts, or fake sources.
- Do not auto-enable all permissions or elevate local/remote clients to Owner just to remove a verification prompt. A temporary local-operator mode must remain separate from Owner privilege; remote clients remain least-privilege.
- Do not remove confirmation for destructive actions, financial actions, external messages, remote access or security-sensitive changes.
- Do not add arbitrary external fonts, image URLs, API keys or bundled secrets.
- Do not close/merge the pull request until type/syntax checks and the relevant regression suite pass.

## 12. Implementation order

1. Establish baseline: run current unit/regression tests and record actual status.
2. Fix mic stream truth telemetry and wake/sleep state reporting.
3. Consolidate semantic palette and typography roles; run contrast calculation.
4. Redesign native shell, navigation, command workspace, voice HUD and composer.
5. Redesign each module one at a time with real states and preserved functionality.
6. Add low-power M1 hardware schematic/telemetry panel.
7. Refine AI planner/tool activity/result rendering and permission transparency.
8. Run AntiSlopUI audit, project tests, macOS M1 manual validation and update evidence report.

**Definition of done:** JARVIS looks intentionally designed, every visible control works, status reflects observed runtime state, unsupported hardware readings say N/A, the M1 remains responsive, and the AntiSlopUI audit contains no blocking P0 / HIGH pattern failures.

## 13. Implementation tranche — committed, not yet runtime-verified

### Implemented in this branch
- `gui/theme.py`: moved the global theme from flat pure-black surfaces to layered graphite with the existing JARVIS cyan retained, warm-metal attention accents and semantic state colours. Preserved the legacy `C.ERR` token for the diagnostics panel.
- `gui/style.py`: updated the macOS display fallback to Avenir Next / Helvetica Neue while retaining Menlo for technical readouts.
- `gui/perplexity_nav.py`: replaced sidebar emoji glyphs with locally drawn monochrome Qt vector icons; added accessible names, tooltips and visible focus styling.
- `gui/window.py`: removed emoji from the top mode switcher; replaced the false mic-live calculation with measured telemetry; routes telemetry to the composer and refreshes it when voice state changes.
- `gui/reactor.py`: changed the reactor point cloud to a restrained JARVIS teal / warm-metal / neutral palette, without a new GPU-heavy renderer.
- `gui/perplexity_composer.py`: microphone button now distinguishes muted, starting, active-with-fresh-frames, degraded, offline and not-started states. It no longer claims `Mic Active` just because mute is off.
- `main.py` and `ui.py`: added bounded, thread-safe microphone stream telemetry based on the actual sounddevice stream and the monotonic timestamp of incoming callbacks. Audio callbacks only update primitive telemetry and do not call Qt widgets.
- `core/wake_word.py`, `main.py`, `gui/window.py`: wake detector readiness now requires the inference worker to be alive; model availability and active detector state are represented separately in the GUI.
- `core/specialist_orchestrator.py`: replaced single-token substring routing with whole-word matching; a `star` keyword no longer spuriously matches `start`. Multi-specialist results preserve successful responses if another specialist fails.
- `main.py`: typed-command specialist routing now runs off the Qt thread with a bounded timeout and fallback to the main assistant. Partial specialist failures are disclosed rather than hidden.
- `gui/perplexity_workspace.py`: replaced generic emoji suggestion pills and unverified demo prompts with low-chrome command rows tied to existing application capabilities.
- `tests/test_specialist_orchestrator.py`: added regression cases for substring false positives, partial specialist failures and all-specialist failure fallback.

### Static checks completed
- Scanned all 18 Python files under `gui/`, plus `main.py` and `ui.py`, for referenced `C.*` semantic colour tokens. No missing tokens remained after restoring `C.ERR`.
- Calculated selected foreground/background contrasts for the new palette: primary text on the main background 17.49:1; secondary text on the main panel 9.68:1; muted text on the main panel 6.98:1; cyan accent on the main background 10.77:1; amber accent on the main background 10.33:1; green status on the main background 9.84:1; interactive border on the main background 3.05:1. These are token-pair measurements, not a full widget-level contrast audit.
- Reviewed the actual repository entry points and `AGENTS.md`; retained the PyQt6 architecture and main-thread widget constraint.

### Not yet verified
- GitHub Actions on commit `ec01df9e17858177f7a71acc87461176c9df613f` successfully ran `py_compile` for all changed Python modules and 14 focused `unittest` cases (4 specialist-routing + 10 permission tests). The full project-wide test suite, `pytest`, and Qt startup were not run.
- The microphone and wake-word behavior still needs a physical microphone / macOS permission / M1 test. Device switching, stream errors, callback staleness, sleep and wake cycles must be observed on the target machine.
- Every secondary panel has not yet been individually rebuilt. Some historical dialogs and inner-panel layouts may still need a separate AntiSlopUI pass.
- The user-requested transparent MacBook Air M1 engineering visualization has not yet been added as an asset or verified against live hardware telemetry.
- The full AntiSlopUI checklist remains UNVERIFIED for layouts, keyboard-only navigation, reduced motion, widget-level contrast, resize behavior and M1 idle CPU/memory overhead.

**Delivery state:** Partial implementation only. Do not describe this branch as fully fixed or production-ready until the outstanding runtime and target-device checks pass.
## 14. Security review tranche — implemented and CI-verified

### Identity and permissions
- Added reversible `LOCAL_OPERATOR_MODE = True` in `core/permissions.py`. In this temporary mode, normal local desktop interaction uses `LOCAL_OPERATOR`, and startup face prompts / live voice-match prompts are skipped. Set the flag to `False` to return to the biometric/speaker-verification flow.
- `LOCAL_OPERATOR` is not `OWNER`. Local mode can use reviewed `AUTHORIZED` tools and an explicit allowlist for local coding, REA request analysis, screen capture, and bounded system workflows. Owner-only remote messaging, Telegram remote, Godmode, Omninet, shutdown, financial and identity/security operations remain blocked.
- Owner role is honored only while `OwnerSessionManager.is_owner_session_active()` reports a valid session. A bare `OWNER` role label is not sufficient.
- Unknown action names default to `OWNER_ONLY`. Action and plugin permission-check exceptions now fail closed instead of silently permitting execution.
- Plugins now have an explicit security map. Reviewed local plugins (`build_guide`, `excel_writer`, `smart_lights`) are `AUTHORIZED`; `telegram_remote`, `godmode_assistant`, `omninet_supertool`, and unknown plugins require an Owner session.

### Local browser read scope
- Local Operator can use website navigation, search, page-text extraction, scrolling and page scanning through `browser_control`.
- Local Operator cannot use page click/type, smart click/type, form filling, key presses, tab-closing or autonomous browser-agent flags. Remote Guest cannot use `browser_control` at all.
- This is a read-oriented browser workflow, not a general multi-domain web crawler. The existing `rea_tool` analyzes URL/cURL/API request structure and local APK/binary files; it does not itself fetch and crawl arbitrary live websites.

### Local / remote request isolation
- Local typed commands and dashboard text requests run through one serialized turn runner. Local commands use `LOCAL_OPERATOR` (or a currently valid Owner session when biometric mode is restored); paired dashboard commands use `TEMPORARY_GUEST` and do not invoke local specialist routing.
- Paired phone audio is assigned `TEMPORARY_GUEST`, prevents local microphone mixing, and does not establish a guest context until its audio is actually queued.
- Tool-call intermediate turns retain the current request role until the final assistant turn completes.
- A timed-out remote turn discards session resumption; if the old session does not close, command and microphone input remain quarantined until a fresh session connects.

### Current CI evidence
- GitHub Actions run `46406887688` (run 11) completed successfully after the final code changes; the tested PR head included the phone-audio isolation and syntax-compile workflow.
- `py_compile`: all changed Python application and test modules passed.
- Specialist routing: 4/4 tests passed.
- Local operator / remote guest / plugin / browser-scope permissions: 10/10 tests passed.
- Total focused regression tests: **14/14 passed**.

### Still outstanding
- Physical MacBook Air M1 microphone permission, device switching, callback freshness, wake/sleep, phone audio handoff and UI rendering/performance checks.
- Full test suite and end-to-end Qt app launch on macOS.
- Panel-by-panel AntiSlopUI completion and the transparent M1 engineering illustration with live, truthful hardware data.
- A separate bounded multi-page crawler is not implemented yet; do not describe REA request parsing or page scanning as unrestricted crawling.

**Delivery state:** Targeted code checks are green, but this is still a partial implementation. Keep the PR in draft until the Mac M1 checks and remaining UI work are complete.