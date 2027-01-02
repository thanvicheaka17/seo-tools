"""Serve files of a cloned or converted site for in-browser preview."""

import hashlib
import hmac
import mimetypes
import os
import re
import time
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse, Response

from app.core.config import SECRET_KEY
from app.models import User
from app.services.billing.subscriptions import SubscriptionService
from app.services.clone.crawler import CONTENT_TYPE_EXTS, sniff_ext

# Cloned pages run third-party JavaScript, so every response is sandboxed (CSP
# ``sandbox`` without allow-same-origin): the page gets an opaque origin and
# cannot call this API with the user's session.
#
# Side effect: requests made *by* the sandboxed page (CSS, JS, images) carry no
# SameSite=Lax session cookie. Top-level navigations (opening the tab, clicking
# a link in the page) still do. So HTML pages require a logged-in user with
# clone access; static assets (copies of files that were public on the source
# site) are served without a session.

_PREVIEW_HEADERS = {
    "Content-Security-Policy": ("sandbox allow-scripts allow-forms allow-popups allow-modals"),
    "Cache-Control": "private, max-age=300",
    "Referrer-Policy": "no-referrer",
    # Sandboxed pages have a "null" origin; fonts and module scripts need CORS.
    "Access-Control-Allow-Origin": "*",
}

# The sandbox makes localStorage, sessionStorage and document.cookie throw
# SecurityError. Many sites touch them during start-up and a single uncaught
# throw leaves a JS-rendered page blank, so swap in in-memory stand-ins before
# any site script runs.
_STORAGE_SHIM = b"""<script>(function(){function m(){var d={};return{getItem:function(k){return Object.prototype.hasOwnProperty.call(d,k)?d[k]:null},setItem:function(k,v){d[k]=String(v)},removeItem:function(k){delete d[k]},clear:function(){d={}},key:function(i){return Object.keys(d)[i]||null},get length(){return Object.keys(d).length}}}["localStorage","sessionStorage"].forEach(function(n){try{window[n].length}catch(e){try{Object.defineProperty(window,n,{value:m(),configurable:true})}catch(_){}}});try{document.cookie}catch(e){var c="";try{Object.defineProperty(document,"cookie",{get:function(){return c},set:function(v){c=v},configurable:true})}catch(_){}}})();</script>"""

_EXT_CONTENT_TYPES = {ext: ct for ct, ext in reversed(list(CONTENT_TYPE_EXTS.items()))}


def _inject_shim(html: bytes) -> bytes:
    lower = html[:4096].lower()
    idx = lower.find(b"<head")
    if idx != -1:
        end = html.find(b">", idx)
        if end != -1:
            return html[: end + 1] + _STORAGE_SHIM + html[end + 1 :]
    return _STORAGE_SHIM + html


# Frames inside a sandboxed page are requested without the session cookie, so
# the page's local frame URLs carry a short-lived token valid for that site only.
_FRAME_TOKEN_PARAM = "frame_token"
_FRAME_TOKEN_TTL = 3600
_FRAME_SRC_RE = re.compile(
    rb"""(<i?frame\b[^>]*?\ssrc\s*=\s*)(["'])([^"'#]*)(#[^"']*)?\2""", re.IGNORECASE
)
_ABSOLUTE_URL_RE = re.compile(rb"\s*(?:/|[a-z][a-z0-9+.-]*:)", re.IGNORECASE)


def _frame_signature(root: str, expires: str) -> str:
    message = f"preview-frame:{expires}:{root}".encode()
    return hmac.new(SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def _frame_token_valid(root: str, token: str | None) -> bool:
    expires, _, signature = (token or "").partition(".")
    if not (expires.isascii() and expires.isdigit() and signature.isascii()):
        return False
    return int(expires) >= time.time() and hmac.compare_digest(
        signature, _frame_signature(root, expires)
    )


def _new_frame_token(root: str) -> str:
    expires = str(int(time.time()) + _FRAME_TOKEN_TTL)
    return f"{expires}.{_frame_signature(root, expires)}"


def _sign_frames(html: bytes, token: str) -> bytes:
    query = f"{_FRAME_TOKEN_PARAM}={token}".encode()

    def add_token(match: re.Match[bytes]) -> bytes:
        prefix, quote, src, fragment = match.groups()
        if not src or _ABSOLUTE_URL_RE.match(src):
            return match[0]
        joiner = b"&amp;" if b"?" in src else b"?"
        return prefix + quote + src + joiner + query + (fragment or b"") + quote

    return _FRAME_SRC_RE.sub(add_token, html)


def serve_site_file(
    root: Path,
    file_path: str,
    user: User | None,
    subscriptions: SubscriptionService,
    *,
    tool_id: str,
    frame_token: str | None = None,
) -> Response:
    """Return one file under ``root``.

    HTML needs a user with access to ``tool_id``, or a ``frame_token`` issued to
    such a user by the page that embeds it.
    """
    root = os.path.realpath(root)
    rel = file_path.replace("\\", "/").lstrip("/")
    if not rel or rel.endswith("/"):
        rel += "index.html"

    target = os.path.realpath(os.path.join(root, rel))
    if target != root and not target.startswith(root + os.sep):
        raise HTTPException(status_code=404, detail="Not found")
    if os.path.isdir(target):
        target = os.path.join(target, "index.html")
    if not os.path.isfile(target):
        raise HTTPException(status_code=404, detail="Not found in this site")

    media_type, _ = mimetypes.guess_type(target)
    if media_type == "text/html" or media_type is None:
        with open(target, "rb") as fh:
            body = fh.read()
        # Older clones saved extension-less assets (images, fonts) as
        # ``.../index.html``; serve them as what they really are.
        sniffed = sniff_ext(body)
        if sniffed:
            return Response(
                body,
                media_type=_EXT_CONTENT_TYPES.get(sniffed, "application/octet-stream"),
                headers=_PREVIEW_HEADERS,
            )
        if media_type == "text/html":
            if not _frame_token_valid(root, frame_token):
                if user is None:
                    raise HTTPException(status_code=401, detail="Log in to open previews")
                if not subscriptions.can_access_tool(user, tool_id):
                    raise HTTPException(
                        status_code=403,
                        detail="Your plan does not include access to this tool. Upgrade to Pro to unlock all tools.",
                    )
                # Nested frames reuse the token they came with, so it still expires.
                frame_token = _new_frame_token(root)
            return Response(
                _inject_shim(_sign_frames(body, frame_token)),
                media_type="text/html; charset=utf-8",
                headers=_PREVIEW_HEADERS,
            )

    return FileResponse(
        target,
        media_type=media_type or "application/octet-stream",
        headers=_PREVIEW_HEADERS,
    )
