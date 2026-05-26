# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Price Tracker browser-mode launcher.

Bundles the Python runtime, all backend dependencies, the React frontend
build, the Playwright Chromium binary, and the tray-icon assets into a
single onedir distribution that the NSIS installer wraps for shipping.

Run from app/backend/ with:
    pyinstaller price-tracker-backend.spec --noconfirm
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

ROOT = Path(SPECPATH).resolve()
REPO_ROOT = ROOT.parents[1]
ENTRY = ROOT / "app" / "launcher.py"

# --- Frontend build -------------------------------------------------------
frontend_dist = REPO_ROOT / "app" / "frontend" / "dist"
if not frontend_dist.is_dir():
    raise SystemExit(
        f"Frontend build not found at {frontend_dist}. "
        "Run `npm --prefix app/frontend run build` first (the build script does this for you)."
    )

# --- Playwright browsers --------------------------------------------------
playwright_browsers_dir = ROOT / "ms-playwright"
if not playwright_browsers_dir.exists():
    raise SystemExit(
        f"Expected Playwright browsers at {playwright_browsers_dir}. "
        "Run scripts/build-backend.ps1 which stages the browsers before invoking PyInstaller."
    )

# --- Tray icon ------------------------------------------------------------
icons_dir = REPO_ROOT / "app" / "frontend" / "src-tauri" / "icons"

datas = [
    (str(frontend_dist), "frontend_dist"),
    (str(playwright_browsers_dir), "ms-playwright"),
]
if icons_dir.is_dir():
    datas.append((str(icons_dir), "icons"))

datas += collect_data_files("playwright", include_py_files=False)

# --- Hidden imports -------------------------------------------------------
hiddenimports = []
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("fastapi")
hiddenimports += collect_submodules("sqlmodel")
hiddenimports += collect_submodules("sqlalchemy")
hiddenimports += collect_submodules("pydantic")
hiddenimports += collect_submodules("playwright")
hiddenimports += collect_submodules("httpx")
hiddenimports += collect_submodules("bs4")
hiddenimports += collect_submodules("rapidfuzz")
hiddenimports += collect_submodules("apscheduler")
hiddenimports += collect_submodules("pystray")
hiddenimports += collect_submodules("PIL")
hiddenimports += [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "app.main",
    "app.config",
    "app.database",
    "app.models",
    "app.schemas",
    "app.api.routes_images",
    "app.api.routes_prices",
    "app.api.routes_search",
    "app.api.routes_shell",
    "app.api.routes_watchlist",
]

a = Analysis(
    [str(ENTRY)],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PyQt5", "PyQt6", "PySide2", "PySide6"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

icon_path = icons_dir / "icon.ico"
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="price-tracker-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_path) if icon_path.is_file() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="price-tracker-backend",
)
