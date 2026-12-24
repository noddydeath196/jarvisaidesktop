@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================================
echo   J.A.R.V.I.S. 2.0.0  -  Windows build (ClickLytics)
echo ============================================================
echo.

echo [1/9] Checking build prerequisites...
where node >nul 2>nul
if errorlevel 1 (
  echo ERROR: Node.js 20 or newer is required. Install it from https://nodejs.org and run this script again.
  goto :fail
)
where npm >nul 2>nul
if errorlevel 1 (
  echo ERROR: npm was not found. Reinstall Node.js with npm included.
  goto :fail
)
set "PYTHON=python"
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 (
    echo ERROR: Python 3.11 or 3.12 is required. Install it from https://www.python.org and run this script again.
    goto :fail
  )
  set "PYTHON=py -3.12"
)
for /f "tokens=*" %%v in ('node -v') do echo   Node.js: %%v
for /f "tokens=*" %%v in ('npm -v') do echo   npm: %%v
%PYTHON% --version
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
  echo ERROR: Python 3.11 or 3.12 is required.
  goto :fail
)

echo.
echo [2/9] Installing Node dependencies...
call npm install --no-audit --no-fund || goto :fail
call npm --prefix frontend install --no-audit --no-fund || goto :fail

echo.
echo [3/9] Building the production frontend...
call npm --prefix frontend run build || goto :fail

echo.
echo [4/9] Preparing an isolated Python build environment...
if not exist ".venv-build\Scripts\python.exe" (
  %PYTHON% -m venv .venv-build || goto :fail
)
set "BPY=.venv-build\Scripts\python.exe"
"%BPY%" -m pip install --upgrade pip wheel || goto :fail

echo.
echo [5/9] Installing pinned backend dependencies and PyInstaller...
"%BPY%" -m pip install -r backend\requirements.txt pyinstaller==6.11.1 || goto :fail

echo.
echo [6/9] Building and verifying the standalone backend...
"%BPY%" installer\scripts\build_backend.py --skip-install || goto :fail

echo.
echo [7/9] Packaging Electron and building JARVIS-Setup.exe...
call npm run dist || goto :fail

echo.
echo [8/9] Verifying artifacts and writing checksums...
if not exist "release\JARVIS-Setup.exe" (
  echo ERROR: release\JARVIS-Setup.exe was not produced.
  goto :fail
)
"%BPY%" -c "import hashlib,pathlib; out=[]; [out.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name) for p in sorted(pathlib.Path('release').glob('*')) if p.is_file() and p.suffix.lower() in ('.exe','.blockmap')]; pathlib.Path('release/SHA256SUMS.txt').write_text('\n'.join(out)+'\n'); print('\n'.join(out))" || goto :fail

echo.
echo [9/9] Build complete.
echo   Installer : release\JARVIS-Setup.exe
echo   Checksums : release\SHA256SUMS.txt
echo.
echo Distribute release\JARVIS-Setup.exe. Users do not need Python, Node.js, Git or any developer tools.
exit /b 0

:fail
echo.
echo BUILD FAILED. Read the messages above for the cause.
exit /b 1
