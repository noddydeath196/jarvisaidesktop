# J.A.R.V.I.S. Developer Guide

Version 2.0.0 · Publisher: ClickLytics · Platform: Windows 10/11 x64

This guide explains the architecture, source layout, build pipeline and release steps for the JARVIS AI Desktop Assistant. For the end-user instructions see [JARVIS-User-Guide.pdf](JARVIS-User-Guide.pdf).

## 1. Architecture at a glance

```
+---------------------------------------------------------------+
|  Electron main process (electron/main/main.cjs)               |
|  - single instance, frameless window, tray, global shortcut   |
|  - IPC validation, autostart, notifications, opacity          |
|  - BackendService (electron/services/backend.cjs)             |
|       spawns -> jarvis-backend.exe on 127.0.0.1:<free port>   |
|       health check, token, restart with bounded retries       |
+------------------------------+--------------------------------+
                               | HTTP + WebSocket (token auth)
+------------------------------v--------------------------------+
|  Renderer: React + TypeScript + Vite + Tailwind + Three.js    |
|  - window.jarvis bridge (preload.cjs, contextIsolation: true) |
|  - Zustand store, REST client, WebSocket client               |
|  - 3D holographic Earth (react-three-fiber)                   |
|  - Web Audio visualizer (mic + TTS playback)                  |
+------------------------------+--------------------------------+
                               | 127.0.0.1 only, X-Jarvis-Token
+------------------------------v--------------------------------+
|  Python backend (FastAPI + Uvicorn, backend/jarvis)           |
|  ai/         Ollama client, router, tools (21 structured)     |
|  audio/      Piper TTS, Faster-Whisper STT, OpenWakeWord, VAD |
|  vision/     MediaPipe Hands tracking + gesture engine        |
|  automation/ app launcher, media keys, volume, power          |
|  memory/     SQLite store: facts, notes, reminders, timers    |
|  weather/    Open-Meteo client with cache                     |
|  telemetry/  psutil system vitals, battery, GPU/temperature   |
|  security/   token auth, Fernet credential encryption         |
|  configuration/ paths (%LOCALAPPDATA%\JARVIS), settings       |
+---------------------------------------------------------------+
```

Production runtime:
- `JARVIS.exe` = Electron 33 runtime + compiled React frontend inside `app.asar`.
- `resources/backend/jarvis-backend.exe` = standalone PyInstaller one-dir bundle with Python 3.12, FastAPI, OpenCV, MediaPipe, Faster-Whisper, Piper, OpenWakeWord, SoundDevice and all native DLLs. No Python installation is needed on the user computer.
- Data lives in `%LOCALAPPDATA%\JARVIS\` and is not deleted by upgrades or uninstall.

## 2. Source layout

```
JARVIS/
├─ electron/
│  ├─ main/main.cjs            Electron main process, window, tray, IPC
│  ├─ preload/preload.cjs      contextBridge API (window.jarvis)
│  └─ services/backend.cjs     backend process supervisor
├─ frontend/
│  ├─ src/components/          dashboard, globe, panels, settings, onboarding
│  ├─ src/services/            api.ts (REST), socket.ts (WebSocket), cameraBus.ts
│  ├─ src/stores/useJarvis.ts  Zustand application store
│  ├─ src/audio/audioEngine.ts Web Audio API capture + playback + FFT
│  ├─ src/graphics/landDots.json  land point cloud (Natural Earth 110m)
│  └─ vite.config.ts           dev/preview proxy /api and /ws to 127.0.0.1:8765
├─ backend/
│  ├─ jarvis/                  Python application (see below)
│  ├─ tests/                   pytest suite (58 tests)
│  ├─ requirements.txt         pinned runtime dependencies
│  └─ requirements-dev.txt     light dev/test dependencies
├─ installer/
│  ├─ packaging/jarvis-backend.spec   PyInstaller spec (one-dir)
│  ├─ packaging/backend_entry.py      frozen entry point
│  ├─ scripts/build_backend.py        build + frozen --selfcheck
│  ├─ nsis/installer.nsh              NSIS custom hooks
│  └─ assets/LICENSE.txt              license shown by the installer
├─ resources/
│  ├─ icons/                   icon.png, icon.ico, installerHeader.bmp, installerSidebar.bmp
│  └─ fonts/Orbitron.ttf       bundled display font (OFL)
├─ scripts/                    generate_assets.py, ensure-frontend-deps.cjs
├─ documentation/              guides, test report, notices, screenshots
├─ .github/workflows/build-windows.yml  automated Windows build + release
├─ electron-builder.yml        NSIS installer configuration
├─ Build-JARVIS.cmd            one-command Windows build script
└─ package.json                Electron scripts
```

### Backend package

| Module | Purpose |
|---|---|
| `server.py` | FastAPI app, REST endpoints, `/ws` WebSocket, token auth middleware, static log stream |
| `services.py` | `AppContext`: telemetry loop, reminders/timers scheduler, AI monitor, chat pipeline, TTS, diagnostics |
| `ai/ollama.py` | Async Ollama client: version/tags/chat stream/pull, preload, model listing |
| `ai/router.py` | Deterministic command router for fast system commands and small talk |
| `ai/tools.py` | 21 structured tool schemas + validated `ToolExecutor` (allowlist, no arbitrary shell) |
| `ai/prompts.py` | JARVIS personality system prompt and context builder |
| `audio/tts.py` | Piper voice catalog, on-demand download with resume-safe `.part` files, WAV synthesis |
| `audio/stt.py` | Faster-Whisper lazy model loading, resampling, VAD transcription |
| `audio/wake.py` | OpenWakeWord model loading and custom phrase handling |
| `audio/pipeline.py` | Continuous voice loop: wake word → record → VAD → STT → chat → TTS |
| `audio/devices.py` | SoundDevice input/output device enumeration |
| `vision/gestures.py` | Pure-Python gesture classifier + debounced `GestureEngine` |
| `vision/hands.py` | Camera thread using OpenCV + MediaPipe Hands; emits landmarks/gestures |
| `automation/apps.py` | Installed app discovery (Start Menu, registry App Paths, built-ins, custom) and launch |
| `automation/media.py` | Windows media keys and system volume via `pycaw` |
| `automation/system.py` | Screenshot, lock/sleep/restart/shutdown, open folder/website, power confirmation |
| `memory/store.py` | SQLite (§ WAL) tables: memories, notes, reminders, timers, conversations, logs, kv |
| `weather/openmeteo.py` | Open-Meteo geocoding + forecast, °C/°F conversion, cache |
| `telemetry/system.py` | CPU, RAM, disk, battery, network, uptime, optional GPU/temperature |
| `security/auth.py` | Per-install token (0600 file) and Fernet credential encryption using Windows DPAPI-derived material |
| `utilities/` | Safe AST calculator, unit conversion, natural date/time parser, notifications |

## 3. Local API

All endpoints except `/api/health` require `X-Jarvis-Token`. The Electron main process creates a random per-launch token and passes it to the backend and renderer. In browser preview the token defaults to `dev-token`.

| Area | Endpoints |
|---|---|
| Health/status | `GET /api/health`, `GET /api/status`, `GET /api/logs`, `GET /api/setup/status` |
| System | `GET /api/system/vitals`, `GET /api/system/apps`, `POST /api/system/apps/launch|close|custom`, `POST /api/system/power`, `POST /api/system/screenshot`, `POST /api/system/open-folder|open-website|search-web`, media endpoints |
| Memory | `GET/POST /api/memory`, `PUT/DELETE /api/memory/{id}`, `POST /api/memory/clear`, `GET /api/memory/export`, `POST /api/memory/import` |
| Productivity | `/api/notes`, `/api/reminders`, `/api/timers` (CRUD) |
| Weather | `GET /api/weather`, `GET /api/weather/search?q=`, `POST /api/weather/location` |
| AI | `GET /api/ai/status`, `GET /api/ai/models`, `POST /api/ai/select|pull|restart|preload` |
| Voice | `GET /api/voice/status|devices|voices`, `POST /api/voice/start|stop|ptt|test-mic|test-speaker|transcribe|tts|download|download-stt` |
| Camera | `GET /api/camera/status`, `POST /api/camera/start|stop` |
| Settings | `GET /api/settings`, `PUT /api/settings`, `POST /api/settings/reset` |
| Privacy | `POST /api/privacy/wipe`, `GET /api/privacy/credentials` |
| Diagnostics | `POST /api/diagnostics/run`, `POST /api/diagnostics/report`, `POST /api/diagnostics/repair` |

WebSocket `/ws?token=...`:
- Server → client: `hello`, `system_vitals`, `assistant_state`, `assistant_start`, `assistant_token`, `assistant_done`, `assistant_error`, `assistant_cancelled`, `speech`, `log`, `weather`, `voice_status`, `voice_partial`, `voice_transcript`, `camera_frame` (hand landmarks), `gesture`, `reminder_due`, `timer_done`, `ai_status`, `model_pull_progress`, `settings`, `pending`, `memory_changed`, `backend_status`.
- Client → server: `chat` (text, request_id), `cancel` (request_id), `voice_toggle`, `camera_toggle`, `gesture_action`, `audio_level` (mic RMS sent for wake/VAD gating), `set_ptt`.

## 4. Security model

- Backend binds only to `127.0.0.1` (refuses other hosts) and validates the token on every request and WebSocket handshake.
- Ollama URL setting accepts only `http://`/`https://` with loopback or private hosts, validated in `settings.py` and again in tests.
- Electron: `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`; IPC handlers verify `event.sender === mainWindow.webContents`; external navigation is blocked and opened with `shell.openExternal`.
- Tools are a fixed allowlist in `ai/tools.py`. There is no generic "run shell command" tool. Destructive tools (`close_application`, `delete_memory`) and power actions require explicit confirmation (`pending` flow / `confirm: true`). Application launching checks registered Start Menu/registry entries and user-configured paths only.
- Secrets: credentials are encrypted with Fernet; the key is derived with Windows DPAPI (`CryptProtectData` via ctypes) on Windows. Logs strip tokens and never include memory contents by default.
- CSP in `index.html` limits connections to self and localhost/127.0.0.1.

## 5. AI behaviour

- `qwen3.5:4b` is the default model. Simple commands (time, date, apps, volume, media, memory, weather, timers, calculations) go through `ai/router.py` with no LLM wait.
- Everything else streams from Ollama `/api/chat` with structured tools (up to 4 tool rounds). Model reasoning fields (`thinking`) are ignored and never shown.
- Auto-detection polls Ollama every few seconds when offline; model listing and pull progress are sent over the WebSocket.
- Hardware-aware options: `num_ctx`, `num_predict`, `temperature`, optional `fast_mode` (smaller prediction budget) and `reasoning` toggle map to Ollama `options` / `think`.

## 6. Build pipeline

### Local Windows build (one command)

Prerequisites: Windows 10/11 x64, Node.js 20+, Python 3.12 x64, Git (optional), internet access.

```bat
Build-JARVIS.cmd
```

The script:
1. Checks Node.js, npm, Python 3.11/3.12.
2. Installs root (Electron, electron-builder) and frontend (React, Three.js, Vite) dependencies.
3. Builds the production frontend (`tsc --noEmit && vite build`).
4. Creates `.venv-build` and installs pinned `backend/requirements.txt` plus `pyinstaller==6.11.1`.
5. Runs `installer/scripts/build_backend.py`: PyInstaller builds `backend/dist/jarvis-backend/` and then executes `jarvis-backend.exe --selfcheck` **from inside the frozen bundle** to prove that FastAPI, cryptography, OpenCV, MediaPipe, Faster-Whisper, Piper, OpenWakeWord, SoundDevice and NumPy import without DLL errors.
6. Runs `npm run dist` (electron-builder → NSIS installer at `release/JARVIS-Setup.exe`).
7. Writes `release/SHA256SUMS.txt`.

### GitHub Actions

`.github/workflows/build-windows.yml` runs on `windows-latest`:
- Node 20, Python 3.12 x64, pinned pip install, backend pytest suite, PyInstaller build + frozen selfcheck, electron-builder, checksum generation, artifact upload (`JARVIS-Windows-Installer`).
- On tags `v*` it also attaches `JARVIS-Setup.exe` and `SHA256SUMS.txt` to a GitHub Release.
- Trigger manually with "Run workflow", or push a tag such as `git tag v2.0.0 && git push origin v2.0.0`.

### Installer configuration (`electron-builder.yml`)

- `appId: com.clicklytics.jarvis`, `productName: JARVIS AI Desktop Assistant`, executable `JARVIS.exe`.
- NSIS assisted installer (`oneClick: false`, `perMachine: false` → default `%LOCALAPPDATA%\Programs\JARVIS`), directory selection, desktop and Start Menu shortcuts (menu folder ClickLytics), uninstall entry "JARVIS AI Desktop Assistant", `deleteAppDataOnUninstall: false`.
- Bundled resources: `resources/backend/**` (frozen Python backend), icons, Orbitron font, installer assets, docs.
- `requestedExecutionLevel: asInvoker` → no administrator rights needed for the default per-user install.

### Code signing

Builds are unsigned by default, so Windows SmartScreen may show "Windows protected your PC" on first run. For public releases, obtain a code-signing certificate (EV or OV) and set the electron-builder environment variables before running `Build-JARVIS.cmd`:

```bat
set CSC_LINK=C:\path\to\certificate.pfx
set CSC_KEY_PASSWORD=your-password
Build-JARVIS.cmd
```

Do not disable SmartScreen or antivirus on user computers.

## 7. Development mode

```bash
# 1. Backend (from backend/ so `jarvis` is importable)
cd backend
python -m venv ..\.venv
..\.venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
set JARVIS_TOKEN=dev-token
..\.venv\Scripts\python -m jarvis --port 8765

# 2. Frontend (second terminal)
cd frontend
npm install
npm run dev            # http://localhost:5173 (proxies /api and /ws to 127.0.0.1:8765)

# 3. Electron shell (optional, third terminal at project root)
npm install
npm run start          # loads JARVIS_DEV_URL if set, otherwise frontend/dist
```

Set `JARVIS_DEV_URL=http://localhost:5173` for hot reload inside Electron.

### Tests

```bash
cd backend
..\.venv\Scripts\python -m pytest tests -q     # 58 tests
```

The suite covers: configuration validation and path sandboxing, memory database, natural date parsing, calculator, gesture classification/debounce, deterministic router, REST/WebSocket API with token auth, and an LLM streaming + tool-call loop against a local Ollama-compatible stub server.

Regenerate icons: `python scripts/generate_assets.py` (requires Pillow).

## 8. Known limitations (this source drop)

- The Linux build environment used to prepare this source tree cannot compile Windows executables or run the NSIS installer. `JARVIS-Setup.exe` is produced by `Build-JARVIS.cmd` or the GitHub Actions workflow on a Windows runner.
- Ollama and the `qwen3.5:4b` model are not bundled in the installer; the first-run wizard helps the user install Ollama and download the model on demand.
- GPU acceleration for Faster-Whisper/Ollama depends on the user's hardware and drivers; the app defaults to CPU-safe settings.
- Code signing is not configured (see section 6).

## 9. Data and file locations

| Path | Content |
|---|---|
| `%LOCALAPPDATA%\Programs\JARVIS\` | Application files (`JARVIS.exe`, `resources\backend\...`) |
| `%LOCALAPPDATA%\JARVIS\config\` | `settings.json`, `.backend_token` |
| `%LOCALAPPDATA%\JARVIS\database\jarvis.db` | SQLite database (memories, notes, reminders, timers, conversations, logs) |
| `%LOCALAPPDATA%\JARVIS\models\` | Faster-Whisper and wake-word models |
| `%LOCALAPPDATA%\JARVIS\voices\` | Piper voices (`*.onnx`, `*.onnx.json`) |
| `%LOCALAPPDATA%\JARVIS\logs\` | Rotating log files and backend process log |
| `%LOCALAPPDATA%\JARVIS\cache\`, `backups\`, `updates\`, `screenshots\` | Cache, exports/backups, update staging, screenshots |
