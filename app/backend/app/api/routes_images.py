"""Image proxy.

Some store CDNs (Tops) hotlink-block requests whose Origin/Referer don't match
their own site. In the bundled Tauri WebView the page origin is
``http://tauri.localhost``, which trips the block. This endpoint fetches the
image server-side with the right Referer and streams it back so <img> tags
can load from a same-origin URL.
"""
from __future__ import annotations

import logging
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse


log = logging.getLogger("price_tracker.image_proxy")
router = APIRouter(prefix="/api/image-proxy", tags=["images"])


# Suffix-matched allowlist. Any subdomain of these registered hosts is
# proxied; anything else returns 400 so we don't turn the local backend into
# an open proxy. Suffix matching avoids the failure mode where a store rotates
# its CDN hostname (e.g. Tops moving images to a new Scene7 subdomain).
_ALLOWED_HOST_SUFFIXES = (
    "tops.co.th",
    "scene7.com",     # Adobe Scene7 — Central Group / Tops CDN
    "central.co.th",  # Central Group asset host occasionally referenced by Tops
    "lotuss.com",
    "watsons.co.th",
    "bigc.co.th",
    "konvy.com",
)


def _host_allowed(host: str) -> bool:
    return any(host == suffix or host.endswith("." + suffix) for suffix in _ALLOWED_HOST_SUFFIXES)


def _referer_for(host: str) -> str:
    if "tops" in host or "scene7" in host or "central" in host:
        return "https://www.tops.co.th/"
    if "lotuss" in host or "lotus" in host:
        return "https://www.lotuss.com/"
    if "watsons" in host:
        return "https://www.watsons.co.th/"
    if "bigc" in host:
        return "https://www.bigc.co.th/"
    if "konvy" in host:
        return "https://www.konvy.com/"
    return f"https://{host}/"


@router.get("")
async def proxy_image(url: str = Query(..., min_length=8, max_length=2048)):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        log.warning("image proxy rejected: unsupported scheme %r (url=%s)", parsed.scheme, url)
        raise HTTPException(status_code=400, detail="unsupported scheme")
    host = (parsed.hostname or "").lower()
    if not _host_allowed(host):
        log.warning("image proxy rejected: host %r not allowed (url=%s)", host, url)
        raise HTTPException(status_code=400, detail=f"host not allowed: {host}")
    log.info("image proxy fetching host=%s url=%s", host, url)

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        ),
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        "Referer": _referer_for(host),
    }

    # verify=False matches every other httpx call in the codebase. The frozen
    # PyInstaller build doesn't reliably pick up certifi's CA bundle, and the
    # user's network has had trouble with OCSP/CRL revocation checks; without
    # this every Tops image upstream-fetch was silently failing TLS.
    client = httpx.AsyncClient(timeout=15.0, follow_redirects=True, verify=False)
    try:
        upstream = await client.get(url, headers=headers)
    except httpx.HTTPError as exc:
        await client.aclose()
        log.warning("image proxy upstream failed host=%s err=%s: %s", host, type(exc).__name__, exc)
        raise HTTPException(status_code=502, detail=f"upstream fetch failed: {type(exc).__name__}: {exc}") from exc

    if upstream.status_code >= 400:
        log.warning("image proxy upstream %d host=%s url=%s", upstream.status_code, host, url)
        await client.aclose()
        raise HTTPException(status_code=upstream.status_code, detail=f"upstream returned {upstream.status_code}")

    media_type = upstream.headers.get("content-type", "application/octet-stream")

    async def _stream():
        try:
            async for chunk in upstream.aiter_bytes():
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    response_headers = {"Cache-Control": "public, max-age=86400"}
    return StreamingResponse(_stream(), media_type=media_type, headers=response_headers)
