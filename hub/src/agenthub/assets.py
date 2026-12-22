"""Site icons and image thumbnails for the UI.

The UI never fetches other sites itself. The hub fetches, keeps a copy in <runs>/.assets/, and serves it.
- Icons: the site's <link rel="icon">, else /favicon.ico, as a 32 px PNG. Empty if none (the UI shows a letter).
- Images: only images that appeared in the run's events (the hub is not an open proxy):
  `image.fetched` events with ok, and the `images` panel's items. Images marked as withheld
  (`image.final` withheld, or a license that needs the owner's permission) are not served.
"""

from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path

from lxml import html as lxml_html
from PIL import Image

from agenthub import http

FAVICON_PAGE_BYTES = 1_000_000
FAVICON_BYTES = 500_000
IMAGE_BYTES = 8_000_000
IMAGE_SIDE = 768

# Public host names only (no IP addresses, no internal names without a dot)
_HOST = re.compile(r"^(?=.*[a-z])[a-z0-9-]+(\.[a-z0-9-]+)+$")
_NEEDS_PERMISSION = re.compile(r"all rights reserved|著作権あり|無断転載", re.IGNORECASE)


def needs_permission(license_: str) -> bool:
    """An image whose license says the owner's permission is needed (unknown licenses are not included)."""
    return bool(_NEEDS_PERMISSION.search(license_ or ""))


def _cache(dir_: Path, name: str) -> Path:
    dir_.mkdir(parents=True, exist_ok=True)
    return dir_ / name


def favicon(host: str, dir_: Path) -> bytes:
    """The site's icon (PNG), or b"" (a miss is remembered too, so the site is not asked again)."""
    host = host.lower().strip()
    if not _HOST.match(host):
        return b""
    path = _cache(dir_, f"favicon-{host}.png")
    if path.exists():
        return path.read_bytes()
    data = b""
    try:
        hrefs = []
        try:
            page = http.get(f"https://{host}/", timeout=8, max_bytes=FAVICON_PAGE_BYTES)
        except http.ResponseTooLarge:
            page = None                                      # too large: only try /favicon.ico
        if page is not None and page.status_code == 200 and "html" in page.headers.get("content-type", ""):
            doc = lxml_html.fromstring(page.content)
            hrefs = [ln.get("href") for ln in doc.iter("link")
                     if "icon" in (ln.get("rel") or "").lower() and ln.get("href")]
        for href in hrefs[:3] + ["/favicon.ico"]:
            r = http.get(str(page.url.join(href)) if hrefs else f"https://{host}/favicon.ico", timeout=8, cache=False,
                         max_bytes=FAVICON_BYTES)
            if r.status_code == 200 and not r.headers.get("content-type", "").startswith("text"):
                data = _to_png(r.content)
                if data:
                    break
    except Exception:  # noqa: BLE001 - no icon: the UI shows a letter
        data = b""
    path.write_bytes(data)
    return data


def _to_png(raw: bytes, size: int = 32) -> bytes:
    try:
        img = Image.open(io.BytesIO(raw))
        if img.format == "ICO":
            img = max((img.ico.getimage(s) for s in img.ico.sizes()), key=lambda i: i.size[0])
        img = img.convert("RGBA")
        img.thumbnail((size, size))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:  # noqa: BLE001 - formats PIL cannot read (SVG and others)
        return b""


def shown_images(events: list[dict]) -> tuple[set[str], set[str]]:
    """(images the run showed, images it withheld) from the run's flat events."""
    allowed = {e.get("src") for e in events if e.get("type") == "image.fetched" and e.get("ok")}
    allowed |= {i.get("src") for e in events if e.get("type") == "panel" and e.get("widget") == "images"
                for i in e.get("items") or [] if isinstance(i, dict)}
    withheld = {w.get("src") for e in events if e.get("type") == "image.final" for w in e.get("withheld", [])}
    withheld |= {e.get("src") for e in events if e.get("type") in ("image.fetched", "image.done")
                 and needs_permission(e.get("license", ""))}
    return allowed - {None}, withheld


def image(src: str, events: list[dict], dir_: Path) -> bytes:
    """A JPEG thumbnail of an image the run showed, or b""."""
    allowed, withheld = shown_images(events)
    if src not in allowed or src in withheld or not src.startswith(("http://", "https://")):
        return b""
    path = _cache(dir_, "img-" + hashlib.sha1(src.encode()).hexdigest() + ".jpg")
    if path.exists():
        return path.read_bytes()
    try:
        r = http.get(src, timeout=20, cache=False, max_bytes=IMAGE_BYTES)
        if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
            return b""
        img = Image.open(io.BytesIO(r.content))
        img = img.convert("RGB")
        img.thumbnail((IMAGE_SIDE, IMAGE_SIDE))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        data = buf.getvalue()
    except Exception:  # noqa: BLE001 - blocked, too large or unreadable: the UI shows nothing
        return b""
    path.write_bytes(data)
    return data
