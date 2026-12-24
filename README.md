# J.A.R.V.I.S. — Just A Rather Very Intelligent System

**JARVIS AI Desktop Assistant 2.0.0** · Publisher: **ClickLytics** · Windows 10/11 x64

A local, privacy-focused AI desktop assistant with a futuristic holographic dashboard, a real-time 3D Earth, live system telemetry, local voice (wake word, speech-to-text, text-to-speech), webcam hand-gesture control, Windows automation, persistent memory, live weather and an integrated first-run setup wizard.

## What is in this repository

| Path | Content |
|---|---|
| `frontend/` | React + TypeScript + Vite + Tailwind + Three.js (react-three-fiber) UI |
| `electron/` | Electron main process, preload bridge, backend process supervisor |
| `backend/` | FastAPI + WebSocket Python backend (AI, voice, vision, automation, memory, weather, telemetry) |
| `installer/` | PyInstaller spec and scripts for the standalone backend, NSIS hooks, installer assets |
| `resources/` | Custom icon set, installer artwork, bundled display font |
| `scripts/`, `Build-JARVIS.cmd` | Windows build automation |
| `.github/workflows/build-windows.yml` | GitHub Actions workflow that builds `JARVIS-Setup.exe` on `windows-latest` |
| `documentation/` | User guide (PDF), developer guide, test report, third-party notices |
| `artifacts/` | Deliverable bundles: source zips, build script, docs, checksums |

## Quick start for users

1. Get `JARVIS-Setup.exe` from the ClickLytics release (built with `Build-JARVIS.cmd` or GitHub Actions, see below).
2. Double-click it, choose Install, wait, and launch JARVIS.
3. Complete the first-run wizard (hardware check, local AI / Ollama, voice models, permissions).
4. See [documentation/JARVIS-User-Guide.pdf](documentation/JARVIS-User-Guide.pdf) for full instructions.

Users do **not** need Python, Node.js, Git, pip or any developer tools. The installer bundles the Electron app, the compiled frontend, a standalone Python backend and all native libraries.

## Build the Windows installer

The installer must be built on Windows (or with the provided GitHub Actions workflow). This repository was prepared in a Linux environment, which cannot compile Windows `.exe` files.

### Option A — GitHub Actions (no Windows PC needed)

1. Push this repository to GitHub.
2. Open **Actions → Build Windows Installer → Run workflow**.
3. Download the artifact **JARVIS-Windows-Installer** (contains `JARVIS-Setup.exe` and `SHA256SUMS.txt`).
4. Pushing a tag like `v2.0.0` also creates a GitHub Release with the installer attached.

### Option B — Local Windows build

Requirements: Windows 10/11 x64, Node.js 20+, Python 3.12 x64, internet access.

```bat
Build-JARVIS.cmd
```

Result: `release\JARVIS-Setup.exe` and `release\SHA256SUMS.txt`.

> **Unsigned build warning:** without a code-signing certificate, Windows SmartScreen may show "Windows protected your PC". Choose **More info → Run anyway**, or configure `CSC_LINK` / `CSC_KEY_PASSWORD` for signed builds (see the Developer Guide).

## Development

```bash
# Backend
cd backend
python -m venv ..\.venv
..\.venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
set JARVIS_TOKEN=dev-token
..\.venv\Scripts\python -m jarvis --port 8765

# Frontend (new terminal)
cd frontend
npm install
npm run dev

# Tests
cd backend
..\.venv\Scripts\python -m pytest tests -q     # 58 tests
```

Further reading: [documentation/JARVIS-Developer-Guide.md](documentation/JARVIS-Developer-Guide.md).

## Privacy and security

- AI inference runs locally through Ollama (`http://127.0.0.1:11434`); voice and vision models run locally.
- The backend listens on `127.0.0.1` only and requires a per-launch token.
- Electron runs with context isolation, no Node.js integration in the renderer, and validated IPC.
- Tool calls are restricted to a fixed allowlist; power actions and closing apps require confirmation.
- Data is stored in `%LOCALAPPDATA%\JARVIS\` and kept during upgrades and uninstall.
- The only network calls are: model/voice downloads you request, Open-Meteo weather (when you set a location), and websites you explicitly open.

## License

Project code: MIT (see `LICENSE`). Third-party components: see [documentation/THIRD-PARTY-NOTICES.txt](documentation/THIRD-PARTY-NOTICES.txt).
