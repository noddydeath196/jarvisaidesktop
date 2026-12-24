"""Build the release deliverable bundles in artifacts/ (run from project root).

Creates:
  artifacts/JARVIS-Source-Code.zip        full working source project
  artifacts/JARVIS-Installer-Source.zip   installer config, packaging and build pipeline
  artifacts/JARVIS-User-Guide.pdf
  artifacts/JARVIS-Developer-Guide.md
  artifacts/JARVIS-Test-Report.md
  artifacts/THIRD-PARTY-NOTICES.txt
  artifacts/Build-JARVIS.cmd
  artifacts/build-windows.yml
  artifacts/SHA256SUMS.txt

JARVIS-Setup.exe is intentionally NOT created here: it must be compiled on Windows
(Build-JARVIS.cmd or .github/workflows/build-windows.yml).
"""

from __future__ import annotations

import hashlib
import os
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"

EXCLUDE_DIRS = {".venv", "venv", "node_modules", "dist", "build", "release", "artifacts", "__pycache__", ".pytest_cache", ".git", "htmlcov", ".mypy_cache"}
EXCLUDE_FILES = {".DS_Store", "Thumbs.db", "screenshot-startup.png"}


def excluded(rel_parts: tuple[str, ...], name: str) -> bool:
    if any(p in EXCLUDE_DIRS for p in rel_parts):
        return True
    if name in EXCLUDE_FILES or name.endswith((".pyc", ".pyo", ".spec.bak", ".log", ".blockmap")):
        return True
    return name == "jarvis-backend.exe"


def add_tree(zf: zipfile.ZipFile, base: Path, prefix: str = "") -> int:
    count = 0
    for dirpath, dirnames, filenames in os.walk(base):
        dp = Path(dirpath)
        rel = dp.relative_to(base)
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS and d != ".git"]
        for fn in filenames:
            if excluded(rel.parts, fn):
                continue
            arc = (Path(prefix) / rel / fn) if prefix else (rel / fn)
            zf.write(dp / fn, str(arc).replace("\\", "/"))
            count += 1
    return count


INSTALLER_README = """JARVIS Installer & Packaging Sources (ClickLytics) - Version 2.0.0
====================================================================

This bundle contains the installer configuration, PyInstaller spec, NSIS hook,
branding artwork, build script and GitHub Actions workflow for the JARVIS
Windows installer.

It is meant to be overlaid on the complete JARVIS project source
(JARVIS-Source-Code.zip). To build JARVIS-Setup.exe:

  Option A (Windows PC, prerequisites: Node.js 20+, Python 3.12 x64):
    1. Extract JARVIS-Source-Code.zip.
    2. Extract this zip and copy its files over the extracted JARVIS folder
       (merge folders; files are identical to the ones already inside the
       source zip - this bundle is provided separately for review and CI use).
    3. Run Build-JARVIS.cmd from the JARVIS folder.
    4. Collect release\\JARVIS-Setup.exe and release\\SHA256SUMS.txt.

  Option B (GitHub Actions, no Windows PC needed):
    Push the project to GitHub and run the workflow "Build Windows Installer"
    (.github/workflows/build-windows.yml), or push a tag such as v2.0.0.
    Download the artifact "JARVIS-Windows-Installer".

Key files:
  electron-builder.yml                    electron-builder + NSIS configuration
  installer/packaging/jarvis-backend.spec PyInstaller one-dir backend bundle
  installer/packaging/backend_entry.py    frozen entry point
  installer/scripts/build_backend.py      builds and runs --selfcheck on the frozen backend
  installer/nsis/installer.nsh            NSIS custom hooks
  installer/assets/LICENSE.txt            installer license page text
  resources/icons/*                       icon.ico, icon.png, installer bitmaps
  resources/fonts/Orbitron.ttf            display font included in the app resources
  Build-JARVIS.cmd                        one-command Windows build
  .github/workflows/build-windows.yml     automated Windows build and release workflow
  scripts/generate_assets.py              regenerates icons and installer artwork
  scripts/build_user_guide.py             regenerates JARVIS-User-Guide.pdf

JARVIS-Setup.exe is NOT included in this bundle because it must be compiled on
Windows. No prebuilt executable was produced in the Linux preparation
environment.
"""

INSTALLER_PATHS = [
    "electron-builder.yml", "Build-JARVIS.cmd", "package.json", "LICENSE",
    ".github/workflows/build-windows.yml",
    "installer", "resources/icons", "resources/fonts/Orbitron.ttf",
    "scripts/generate_assets.py", "scripts/build_user_guide.py", "scripts/ensure-frontend-deps.cjs",
    "documentation/THIRD-PARTY-NOTICES.txt",
]

FLAT_COPIES = {
    "documentation/JARVIS-User-Guide.pdf": "JARVIS-User-Guide.pdf",
    "documentation/JARVIS-Developer-Guide.md": "JARVIS-Developer-Guide.md",
    "documentation/JARVIS-Test-Report.md": "JARVIS-Test-Report.md",
    "documentation/THIRD-PARTY-NOTICES.txt": "THIRD-PARTY-NOTICES.txt",
    "Build-JARVIS.cmd": "Build-JARVIS.cmd",
    ".github/workflows/build-windows.yml": "build-windows.yml",
}


def main() -> None:
    if ART.exists():
        shutil.rmtree(ART)
    ART.mkdir(parents=True)

    src_zip = ART / "JARVIS-Source-Code.zip"
    with zipfile.ZipFile(src_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        n = add_tree(zf, ROOT, "JARVIS")
    print(f"{src_zip.name}: {n} files, {src_zip.stat().st_size} bytes")

    readme = ART / "README-INSTALLER.txt"
    readme.write_text(INSTALLER_README, encoding="utf-8")
    ins_zip = ART / "JARVIS-Installer-Source.zip"
    with zipfile.ZipFile(ins_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(readme, "README-INSTALLER.txt")
        count = 1
        for relp in INSTALLER_PATHS:
            p = ROOT / relp
            if p.is_dir():
                count += add_tree(zf, p, relp)
            elif p.is_file():
                zf.write(p, relp)
                count += 1
            else:
                print("WARNING missing:", relp)
    print(f"{ins_zip.name}: {count} files, {ins_zip.stat().st_size} bytes")

    for src, dst in FLAT_COPIES.items():
        shutil.copyfile(ROOT / src, ART / dst)

    lines = []
    for p in sorted(ART.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}")
    (ART / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for z in (src_zip, ins_zip):
        with zipfile.ZipFile(z) as zf:
            bad = zf.testzip()
            if bad:
                raise SystemExit(f"{z.name}: corrupt entry {bad}")
    print("Artifacts:")
    for p in sorted(ART.iterdir()):
        print(f"  {p.stat().st_size:>9}  {p.name}")


if __name__ == "__main__":
    main()
