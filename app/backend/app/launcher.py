"""Backend entrypoint.

Two modes, picked at startup:

* **Sidecar mode** (``PRICE_TRACKER_SIDECAR=1``): bind to the port Tauri tells
  us via ``PRICE_TRACKER_PORT`` and run uvicorn in the foreground. No tray,
  no browser, no stdout writes — the exe is built windowed so stdio is None.
* **Browser mode** (default): start uvicorn in a background thread on a free
  port, open the user's default browser, and park behind a system-tray icon
  with Open / Quit.
"""
from __future__ import annotations

import logging
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path


def _configure_file_logging() -> None:
    """Send INFO+ logs to a file in the data dir so we can diagnose problems
    in the packaged build (where stdout is captured by Tauri and invisible)."""
    data_dir = os.environ.get("PRICE_TRACKER_DATA_DIR")
    if not data_dir:
        return
    log_path = Path(data_dir) / "backend.log"
    try:
        handler = logging.FileHandler(log_path, encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _configure_playwright_browsers() -> None:
    """Point Playwright at the Chromium bundled inside the PyInstaller payload."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        browsers_path = Path(meipass) / "ms-playwright"
        if browsers_path.exists():
            os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(browsers_path))


def _configure_data_dir() -> None:
    """Make sure the SQLite DB, cache, and logs land in %APPDATA% rather than
    the (potentially read-only) install directory."""
    if os.environ.get("PRICE_TRACKER_DATA_DIR"):
        return
    appdata = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
    if appdata:
        target = Path(appdata) / "PriceTracker"
    else:
        target = Path.home() / ".price-tracker"
    target.mkdir(parents=True, exist_ok=True)
    os.environ["PRICE_TRACKER_DATA_DIR"] = str(target)


def _load_tray_icon_image():
    """Pick the best icon source we can find for the tray icon."""
    from PIL import Image

    meipass = getattr(sys, "_MEIPASS", None)
    candidates = []
    if meipass:
        candidates.extend(
            [
                Path(meipass) / "icons" / "icon.png",
                Path(meipass) / "icons" / "128x128.png",
                Path(meipass) / "icon.ico",
            ]
        )
    candidates.append(Path(__file__).resolve().parent / "icon.png")

    for path in candidates:
        if path.is_file():
            return Image.open(str(path))

    # Fallback: solid color so pystray has something to render.
    return Image.new("RGB", (64, 64), color=(14, 116, 144))


def _open_browser(url: str) -> None:
    try:
        webbrowser.open(url, new=2)
    except Exception:
        pass


def _run_uvicorn(port: int) -> None:
    import uvicorn

    from app.main import app

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def _silence_stdio() -> None:
    """Replace None stdio handles with /dev/null so uvicorn / Python's logging
    framework can blindly write to them without raising. PyInstaller's
    windowed (``console=False``) builds set sys.stdout and sys.stderr to None,
    which crashes anything that calls ``.write`` on them."""
    null_path = os.devnull
    if sys.stdout is None:
        sys.stdout = open(null_path, "w", buffering=1, encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(null_path, "w", buffering=1, encoding="utf-8")
    if sys.stdin is None:
        sys.stdin = open(null_path, "r", encoding="utf-8")


def _run_sidecar() -> None:
    """Tauri-shell mode: bind to the port Tauri picked for us, then block on uvicorn."""
    _silence_stdio()
    _configure_data_dir()
    _configure_playwright_browsers()
    _configure_file_logging()
    # Tauri picks a free port on its side, passes it via env var, and polls
    # the socket until we're listening. We must honor whatever it sent.
    raw_port = os.environ.get("PRICE_TRACKER_PORT", "").strip()
    try:
        port = int(raw_port)
    except ValueError:
        port = 0
    if port <= 0:
        # No port supplied — log it and pick one. Tauri can't reach us in this
        # case, but at least the process won't crash trying to write to stdout
        # (sys.stdout is None in a windowed PyInstaller exe).
        port = _find_free_port()
        logging.getLogger("price_tracker.launcher").warning(
            "PRICE_TRACKER_PORT env var missing/invalid (%r); falling back to %d",
            raw_port, port,
        )
    _run_uvicorn(port)


def _run_browser_with_tray() -> None:
    _silence_stdio()
    _configure_data_dir()
    _configure_playwright_browsers()
    _configure_file_logging()

    port = int(os.environ.get("PORT", 0) or _find_free_port())
    url = f"http://127.0.0.1:{port}/"

    # Run the API in a daemon thread so the tray icon owns the main thread.
    server_thread = threading.Thread(
        target=_run_uvicorn, args=(port,), name="uvicorn", daemon=True
    )
    server_thread.start()

    # Give uvicorn a beat to bind before opening the browser. Polling /health
    # is overkill — a fixed wait is plenty on localhost.
    time.sleep(1.2)
    _open_browser(url)

    import pystray
    from pystray import MenuItem as Item

    icon_image = _load_tray_icon_image()

    def _on_open(icon, item):  # noqa: ARG001
        _open_browser(url)

    def _on_quit(icon, item):  # noqa: ARG001
        icon.visible = False
        icon.stop()
        os._exit(0)

    tray = pystray.Icon(
        "PriceTracker",
        icon_image,
        "Price Tracker",
        menu=pystray.Menu(
            Item("Open Price Tracker", _on_open, default=True),
            Item("Quit", _on_quit),
        ),
    )
    tray.run()


def main() -> None:
    try:
        if os.environ.get("PRICE_TRACKER_SIDECAR", "").strip().lower() in {"1", "true", "yes", "on"}:
            _run_sidecar()
        else:
            _run_browser_with_tray()
    except SystemExit:
        raise
    except BaseException:
        # Last-resort crash logger so a windowed PyInstaller exe never shows
        # the "Unhandled exception in script" dialog box. The traceback lands
        # in backend.log inside the data dir.
        try:
            _configure_data_dir()
            _configure_file_logging()
            logging.getLogger("price_tracker.launcher").exception("fatal startup error")
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
