# J.A.R.V.I.S. 2.0.0 — Test and Verification Report

Date: 24 December 2026
Prepared for: ClickLytics
Project: JARVIS AI Desktop Assistant 2.0.0

## Test environment (important)

Testing ran in a **Linux container** (Ubuntu-based, 2 vCPU, 4 GB RAM, no audio hardware, no webcam, no Windows, no Wine). Node.js 24.22.1, npm 11.19.1, Python 3.12.3.

The production installer (`JARVIS-Setup.exe`) is a Windows x64 build. It **could not be compiled or executed in this environment**. The complete build pipeline (PyInstaller spec, NSIS configuration, `Build-JARVIS.cmd`, GitHub Actions workflow) is included, but the Windows build and installer tests are **NOT TESTED**. This report never marks anything as PASS unless it was executed successfully.

Status legend: **PASS** = executed and succeeded · **FAIL** = executed and failed · **NOT TESTED** = not executed in this environment.

---

## 1. Automated checks — PASS

| Check | Command | Result |
|---|---|---|
| Backend test suite | `pytest tests -q` in `backend/` | **PASS** — 58 passed, 1 warning (deprecation from Starlette TestClient), 9.34 s |
| Frontend type check + production build | `npm --prefix frontend run build` (`tsc --noEmit && vite build`) | **PASS** — 0 TypeScript errors; JS 1,225.79 kB (gzip 333.24 kB), CSS 67.18 kB (gzip 22.58 kB), built in 7.46 s |
| Electron main/preload/service syntax | `node --check electron/main/main.cjs electron/preload/preload.cjs electron/services/backend.cjs` | **PASS** |
| Packaging scripts compile | `python -m py_compile scripts/generate_assets.py scripts/build_user_guide.py installer/scripts/build_backend.py installer/packaging/backend_entry.py` | **PASS** |
| YAML configuration parse | `yaml.safe_load` on `electron-builder.yml`, `.github/workflows/build-windows.yml` | **PASS** (syntax only; not executed by electron-builder/GitHub here) |
| CLI entry point | `python -m jarvis --version`; `python -m jarvis --host 0.0.0.0` | **PASS** — prints `2.0.0`; refuses a non-loopback bind with exit code 2 (`tests/test_cli.py`) |
| Frontend dev proxy | `GET /api/status` with token through Vite preview proxy to the backend | **PASS** |
| Generated assets | Opened with Pillow | **PASS** — `icon.ico` has 7 sizes (16–256), `icon.png` 512×512, `installerSidebar.bmp` 164×314, `installerHeader.bmp` 150×57 |
| User guide PDF | `python scripts/build_user_guide.py` | **PASS** — PDF generated, 140,375 bytes (rendered pages not inspected) |

### 1.1 What the 58 backend tests cover

Files: `tests/test_api.py`, `test_cli.py`, `test_core_utils.py`, `test_gestures.py`, `test_llm_integration.py`, `test_memory.py`, `test_router.py`.

- **API and WebSocket** — public health; token required on `/api/status` (401 for missing or wrong token); real CPU/RAM vitals; settings update and Ollama URL validation; memory CRUD, search, export, clear confirmation; notes/reminders/timers CRUD and validation; desktop automation permission gate; application close/power confirmation requirement; diagnostics run and report generation (report contains no private memory text); event log; WebSocket rejects a wrong token; WebSocket hello payload; deterministic chat through WebSocket ("what time is it" → "It is HH:MM, Sir."); setup status; camera/voice start responses without permissions; screenshot confirmation requirement.
- **Memory database** — add/list/search/update/pin/delete, notes, reminders, timers, conversation history, logs, export/import, wipe, persistence on disk across store reopen.
- **Core utilities** — safe calculator (including rejection of unsafe expressions), unit conversion, natural date/time parsing, path handling, download/update cache helpers.
- **Gesture engine** — pure classification of synthetic landmark sets (open palm, pinch, thumbs up, fist, victory, swipe), smoothing/debounce/cooldown and emitted action names.
- **Deterministic router** — greetings, time/date, vitals, volume/media, weather, camera/voice toggles, memory save/recall (including special characters), reminders, notes, timers, math, open/close apps, help, pending destructive confirmations, name vs. location memory handling ("I am from India" is a location, not a name).
- **Speech-state recovery** — watchdog resets a stuck "speaking" state when the renderer never acknowledges playback; `on_speech_done` cancels the watchdog.
- **LLM streaming and structured tool loop** — against a **local Ollama-compatible stub server** (not real Ollama): streaming tokens, first round returns a `get_current_time` tool call, backend executes it, sends the result back, stub returns final answer; verifies request options (`model=qwen3.5:4b`, `stream=true`, `num_ctx=4096`, tools list) and tool result JSON. Also verifies the friendly error path when the AI engine is unreachable.

---

## 2. Live runtime checks (Linux, real backend process) — PASS

The backend was started with `python -m jarvis --port 8765` and exercised through HTTP with the token.

| Feature | Observation | Result |
|---|---|---|
| Health endpoint | `{"status":"ok","name":"JARVIS AI Desktop Assistant","version":"2.0.0","publisher":"ClickLytics",...}` | **PASS** |
| Weather city search (Open-Meteo geocoding) | Query "London" → London, United Kingdom (51.50853, -0.12574) and London, Canada | **PASS** |
| Live weather fetch and persistence (Open-Meteo) | Selected London, UK → 11.1 °C, "Clear sky", humidity 73 %, wind 10.8, 12 hourly entries, 7 daily entries | **PASS** |
| Piper TTS (piper-tts 1.9.2, Linux wheel) | Downloaded `en_GB-alan-medium` voice from Hugging Face; synthesized 4.48 s WAV (1 channel, 22,050 Hz, 197,676 bytes) locally; via REST `/api/voice/tts` returned base64 WAV (236,264 chars) | **PASS** |
| Faster-Whisper STT (faster-whisper 1.2.1, base model, CPU int8) | Downloaded the `base` model from Hugging Face; transcribed the synthesized WAV to "Good evening sir. All systems are online and ready." in 4.3 s on 2 vCPU; the later REST `/api/voice/transcribe` round trip returned "Good evening, sir. The voice system is operational." | **PASS** |
| Voice catalog and download state | `/api/voice/voices` lists 5 Piper voices and installed/selected flags correctly | **PASS** |
| Speaker test endpoint | `/api/voice/test-speaker` synthesized the test sentence and returned WAV audio when the voice was installed; falls back to a 440 Hz tone otherwise | **PASS** (audio data produced; playback through real speakers NOT TESTED) |
| Audio device discovery error clarity | On this host PortAudio is absent: `/api/voice/devices` returns `available: false` with "PortAudio (the system audio library) could not be loaded..." instead of claiming the package is missing | **PASS** |
| Setup status | Reports Ollama/model/voice/STT/audio/camera components with actual states and details | **PASS** |
| Diagnostics run | 21 checks executed: **13 pass, 8 fail, 0 skipped**. Passes include Python runtime, backend service, FastAPI, Uvicorn, WebSockets, SQLite database, Faster-Whisper import, Whisper model, Piper import, desktop automation enabled, psutil telemetry, configuration integrity, storage. Fails are honest environment gaps (see section 3). | **PASS** (mechanism works; see failures below) |

---

## 3. Browser UI and interaction checks (real Chromium, real backend) — PASS

The production frontend build was served by Vite preview and proxied to the live backend on `127.0.0.1:8765` (through the chat's preview host). It was opened in the cloud Chromium browser and inspected with DOM queries and screenshots.

| Check | Observation | Result |
|---|---|---|
| First-run wizard | Modal rendered with title "FIRST-RUN SETUP — J.A.R.V.I.S.", steps Welcome / Hardware check / Local AI / Voice / Permissions / Finish, logo, feature cards and Skip / Begin setup buttons. Screenshot inspected. | **PASS** |
| Dashboard at 1440×900 | Three-column layout rendered: System Vitals (real CPU 3–4 %, RAM 28–29 %, disk, uptime, network from the Linux backend), Hand Tracking panel with gesture guide, 3D Earth canvas with land point-cloud continents, atmosphere, rings and arcs, assistant panel, local clock, London weather with hourly + 7-day forecast, System Log with real timestamped events. No horizontal or vertical page overflow at 1440×900. Screenshot `documentation/screenshot-dashboard.png` inspected. | **PASS** |
| Console health | No application console errors or page errors during load, chat, tab switching, Command Center and Settings. The only console error was a CSP block of a Cloudflare beacon script injected by the preview proxy host (not part of the app; does not exist in the packaged Electron app). | **PASS** |
| Text command routing | Typed "what time is it" + Enter → assistant replied "It is 05:32, Sir." Typed "remember that my name is Asim" → "I will remember that, Sir." and the memory appeared in the Memory tab. | **PASS** |
| Memory bug fixes verified live | "i am from india" → reply "Noted, Sir. I shall remember that you are from India." with no overwrite of the user's name. Ordinary phrases like "i am tired" / "i am studying computer science" no longer become names. | **PASS** |
| Speech state recovery | After a reply with Piper TTS installed, the UI returned to "AI CORE // STANDBY" instead of remaining stuck in "SPEAKING" (browser audio was blocked by autoplay policy; the new client fallback + backend watchdog released the state). | **PASS** |
| Quick commands from chat input | Typing `/help` into the assistant chat input showed the toast "QUICK COMMANDS: /note, /weather [city], /camera, /listen, /vitals, /memory [fact], /reminder <text>, /timer 5m, /settings, /help" and did not call the LLM. | **PASS** |
| Command Center | Opens from the bottom bar; shows Quick commands, Applications list (Windows apps shown as "Not found" on Linux with an honest label), custom app form. Screenshot `documentation/screenshot-command-center.png` inspected. | **PASS** |
| Settings Center | Opens from the top bar; tabs General, Artificial Intelligence, Voice, Camera, Appearance, Privacy & Security, Diagnostics & Advanced; profile and startup controls rendered. Screenshot `documentation/screenshot-settings.png` inspected. | **PASS** |

Notes from the visual review:
- The right-side preview panel renders the page at about 500 px width. That is narrower than the Electron window minimum (1100 px) and is not a target layout; at 1440×900 the three-column dashboard is correct.
- On a 900 px tall window, the gesture guide and the 7-day forecast scroll inside their panels (internal scroll areas); no controls overlap.
- The UI was not viewed inside the Electron shell, at 1366×768, 1920×1080, 2560×1440, or with Windows display scaling (see section 5).

### Bugs found by these runtime checks and fixed before delivery

1. `audio/tts.py` called `chunk.audio_int16_bytes()` as a method, but in piper-tts 1.9.2 it is a property. Fixed to accept both; re-test passed.
2. `jarvis/__main__.py` was missing the top-level `import uvicorn`, so the server failed to start. Fixed; server start verified; regression test added (`test_cli.py`).
3. `audio/devices.py` reported "sounddevice is not installed" when PortAudio was missing. Fixed to distinguish and explain both cases.
4. Assistant could remain stuck in the "speaking" state when audio playback never ended (blocked autoplay or lost audio device). Fixed with a backend watchdog that resets to idle after the speech duration plus grace period, and a frontend fallback timer plus immediate release when the AudioContext is not running. Covered by two new tests.
5. `/help` typed in the chat input reached the LLM instead of running the quick command. Fixed by routing any leading-slash input through the quick-command handler before sending to the backend.
6. "i am from india" was misread as a name ("The user's name is From India.") and overwrote the user's name. Fixed: location phrases save a location fact; only "my name is …" (any length) or single-word "I am X" (excluding common adjectives/states) update the name. Covered by a new test.

---

## 4. Environment failures observed — FAIL (not product defects in the target build)

These diagnostics returned `fail` on the Linux test container because the components are absent here. They do not indicate failures on a built Windows installation, but the packaged Windows build itself is NOT TESTED.

| Item | Observed state | Explanation |
|---|---|---|
| Cryptography | `No module named 'cryptography'` | Not installed in the lightweight Linux test venv; pinned `cryptography==43.0.3` is in `backend/requirements.txt` and installed by the Windows build. The frozen-bundle selfcheck verifies the import during the Windows build. |
| OpenCV / MediaPipe | Not installed in the Linux test venv | Pinned in `requirements.txt`; camera/hand tracking could not run on this host. |
| OpenWakeWord | Not installed in the Linux test venv | Wake-word engine returns fallback "whisper" here; the packaged build installs `openwakeword==0.6.0`. |
| Ollama service / AI model | Not installed; port 11434 closed | Real Ollama + `qwen3.5:4b` chat could not be run here. (Model tag verified in the Ollama library: 3.3–4.0 GB, native tool calling.) |
| Audio library | PortAudio library not found | No audio hardware/library in the container; microphone capture, wake word, VAD and speaker playback were not executed. |
| Hardware compatibility | 4.0 GB RAM, 2 logical cores | Below the recommended profile; report correctly flags the VM. |

---

## 5. NOT TESTED (not executable in this environment)

| Area | Why it was not tested | What was done instead |
|---|---|---|
| `JARVIS-Setup.exe` build (PyInstaller + electron-builder + NSIS) | Needs Windows x64; no Wine/Windows available in this container | PyInstaller spec with `collect_all` for native packages, `--selfcheck` verification step inside the frozen bundle, electron-builder NSIS config, Build-JARVIS.cmd, GitHub Actions workflow on `windows-latest` |
| Installer UI, install/uninstall/upgrade/repair, shortcuts, Installed Apps entry, rollback, Unicode/space paths, clean Windows 10/11 machines without Python/Node | Needs a Windows machine or Windows VM | Configured per-user NSIS installer (`%LOCALAPPDATA%\Programs\JARVIS`), data preservation on uninstall/upgrade, branded artwork |
| Frozen backend selfcheck (`jarvis-backend.exe --selfcheck`) | The Windows executable cannot be built here; the Linux dev environment intentionally lacks OpenCV, MediaPipe, OpenWakeWord and Cryptography | Selfcheck implemented and wired into `build_backend.py` and the workflow; on the dev host it correctly reported `ok=false` with missing modules |
| Real Ollama `qwen3.5:4b` responses, model pull progress, reasoning/fast modes | No Ollama/model in the container | Client/streaming/tool loop verified against a local Ollama-compatible stub; offline error handling tested |
| Wake-word detection ("Jarvis"), custom phrase, activation chime, VAD, continuous listening | No microphone hardware, OpenWakeWord not installed in test venv | Piper TTS and Faster-Whisper STT verified separately with real models and synthesized speech |
| Microphone capture, push-to-talk recording, echo suppression while speaking, Web Audio playback through speakers | No microphone/speakers in container | Backend TTS/STT verified via HTTP; playback state handling verified in the browser; voice-command round trip with a real microphone NOT TESTED |
| Camera capture, MediaPipe landmarks, live hand gestures, gesture tutorial | No webcam; OpenCV/MediaPipe not installed in test venv | Pure-Python gesture classifier and debounce engine passed unit tests with synthetic landmarks |
| Windows automation (open/close apps, media keys, volume via pycaw, screenshot, lock/sleep/restart/shutdown, notifications) | Requires Windows | Permission/confirmation logic and router paths covered by tests; allowlists implemented; Command Center shows "Not found" on Linux |
| Electron shell startup, single-instance, tray, global shortcut, autostart, compact mode, fullscreen, window transparency, IPC | Root Electron dependencies were not installed and no display is available | `node --check` passed on all Electron files; IPC validation, preload bridge and backend supervisor code reviewed; UI verified in Chromium via the preview host instead |
| Dashboard at 1366×768, 1920×1080, 2560×1440, Windows display scaling, 500-px preview width, Electron window resize | Only 1440×900 was captured in the browser; no Windows display scaling available | Layout at 1440×900 checked; CSS uses scalable rem/clamp units and grid breakpoints |
| 10× launch/shutdown cycles, backend crash recovery, port conflict handling, launch after Windows restart, offline launch | Requires a Windows desktop | Supervisor implements health checks, 3 bounded restarts, free-port selection and process-tree cleanup; not executed |
| Performance targets (startup time, CPU/GPU usage, animation FPS) | No Windows desktop/GPU and no visual runtime measurements | No performance numbers are claimed |
| Code signing / SmartScreen behavior of a signed build | No certificate available | Documented in the guides; unsigned-build warning explained |
| Installer file size | Installer not built | Not measured |

---

## 6. Summary

| Category | PASS | FAIL | NOT TESTED |
|---|---|---|---|
| Automated backend tests (58) | 58 | 0 | — |
| Frontend type-check and production build | 1 | 0 | — |
| Electron/scripts syntax and YAML parse | 1 | 0 | — |
| Live REST features (health, weather, TTS, STT, diagnostics, setup) | 9 | 0 | — |
| Browser UI checks (wizard, dashboard 1440×900, routing, memory, recovery, quick commands, Command Center, Settings) | 12 | 0 | — |
| Environment diagnostics on Linux container | 13 checks | 8 checks (missing optional components) | — |
| Windows packaging, installer, Electron shell, camera, microphone/wake word, real Ollama model, Windows automation, other screen sizes | — | — | See section 5 |

**Bottom line:** backend logic, deterministic routing, memory, live weather, Piper TTS and Faster-Whisper STT (real downloaded models), the production frontend, the holographic dashboard at 1440×900, Command Center, Settings, onboarding and the packaging configuration are verified to the extent possible on Linux. Six real defects found during runtime testing were fixed and re-tested. The Windows installer, the packaged Windows runtime, Electron shell behaviour, live Ollama chat, camera gestures, microphone/wake-word capture and Windows automation were **not** executed here. Build `JARVIS-Setup.exe` on Windows with `Build-JARVIS.cmd` or the GitHub Actions workflow, then run the installation and reliability checks in section 5 on a Windows test machine before public release.
