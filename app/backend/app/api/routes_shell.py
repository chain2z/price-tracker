"""Shell endpoints for the frontend to ask the OS to open URLs.

The Tauri-packaged app has its own Rust command for this (see
`open_urls_in_browser_window` in `src-tauri/src/main.rs`). When the user is
running the Vite dev frontend in a plain browser, the browser's popup blocker
makes "open many tabs at once" unreliable from JavaScript. This endpoint lets
the frontend round-trip through the backend and have the OS spawn the URLs in
the user's default browser instead — bypassing browser-side sandbox limits.
"""
from __future__ import annotations

import platform
import re
import shlex
import subprocess
import time
from typing import Iterable

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


router = APIRouter(prefix="/api/shell", tags=["shell"])


class OpenUrlsRequest(BaseModel):
    urls: list[str] = Field(default_factory=list, max_length=50)


class OpenUrlsResponse(BaseModel):
    opened: int


def _allowed(url: str) -> bool:
    return url.startswith(("http://", "https://"))


def _windows_default_browser_exe() -> str | None:
    """Mirror the registry lookup the Tauri Rust command does."""
    try:
        user_choice = subprocess.check_output(
            [
                "reg",
                "query",
                r"HKCU\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice",
                "/v",
                "ProgId",
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
    except Exception:
        return None
    prog_id_match = re.search(r"ProgId\s+REG_SZ\s+(\S+)", user_choice)
    if not prog_id_match:
        return None
    prog_id = prog_id_match.group(1)
    try:
        open_command = subprocess.check_output(
            ["reg", "query", rf"HKCR\{prog_id}\shell\open\command", "/ve"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
    except Exception:
        return None
    cmd_match = re.search(r"REG_SZ\s+(.+)", open_command)
    if not cmd_match:
        return None
    raw = cmd_match.group(1).strip()
    # The registry value typically looks like:  "C:\path\chrome.exe" --single-argument %1
    if raw.startswith('"'):
        end = raw.find('"', 1)
        if end > 1:
            return raw[1:end]
    # Fallback: trim at .exe
    lower = raw.lower()
    end_exe = lower.find(".exe")
    if end_exe != -1:
        return raw[: end_exe + 4].strip()
    return None


def _open_via_subprocess(args: list[str]) -> None:
    creationflags = 0
    if platform.system() == "Windows":
        # CREATE_NO_WINDOW so no stray console pops up.
        creationflags = 0x08000000
    subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
    )


def _open_urls(urls: Iterable[str]) -> int:
    items = [u for u in urls if _allowed(u)]
    # Deduplicate while preserving order.
    seen: set[str] = set()
    unique: list[str] = []
    for u in items:
        if u not in seen:
            seen.add(u)
            unique.append(u)
    if not unique:
        return 0

    system = platform.system()

    if system == "Windows":
        browser = _windows_default_browser_exe()
        if browser:
            is_firefox = "firefox" in browser.lower()
            # First URL opens a new window; subsequent ones go to tabs in that window.
            _open_via_subprocess([browser, "--new-window", unique[0]])
            time.sleep(0.7)
            for url in unique[1:]:
                args = [browser]
                if is_firefox:
                    args.append("-new-tab")
                args.append(url)
                _open_via_subprocess(args)
                time.sleep(0.08)
            return len(unique)
        # Fallback: shell out to the URL handler one at a time.
        for url in unique:
            _open_via_subprocess(["rundll32", "url.dll,FileProtocolHandler", url])
        return len(unique)

    if system == "Darwin":
        # macOS `open` opens in the default browser; passing many URLs at once
        # opens them as tabs in a single window.
        _open_via_subprocess(["open", *unique])
        return len(unique)

    # Linux / other Unix.
    for url in unique:
        try:
            _open_via_subprocess(["xdg-open", url])
        except FileNotFoundError:
            return 0
    return len(unique)


@router.post("/open-urls", response_model=OpenUrlsResponse)
def open_urls(request: OpenUrlsRequest) -> OpenUrlsResponse:
    try:
        opened = _open_urls(request.urls)
    except Exception as exc:  # never let a shell hiccup take down the request
        raise HTTPException(status_code=500, detail=f"ไม่สามารถเปิดหน้าเว็บได้: {exc}") from exc
    return OpenUrlsResponse(opened=opened)
