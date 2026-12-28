import os
import queue as stdlib_queue
import re
import asyncio
import logging
import threading
import time
import warnings
from collections import OrderedDict, deque
from collections.abc import Callable, Iterator
from concurrent.futures import (
    FIRST_COMPLETED,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
    wait,
)

import requests
from urllib.parse import unquote, urljoin, urlparse, urldefrag
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from tqdm import tqdm

from app.config import CLONED_SITE_DIR
from app.services.mojibake import repair_mojibake
from app.services.cloudflare_clearance import (
    USER_AGENT,
    FlareSolverrClient,
    apply_flaresolverr_solution,
    browser_fetch_bytes,
    browser_load_page,
    fetch_page_with_browser,
    flaresolverr_is_available,
    html_looks_like_cloudflare_challenge,
    is_cloudflare_challenge,
    try_http_cf_bypass,
    _close_camoufox,
    _flaresolverr_proxy_payload,
    fetch_with_browser_tls,
    _open_camoufox,
)

DEFAULT_MAX_PAGES = 50
ASSET_DOWNLOAD_WORKERS = 10
PAGE_REQUEST_TIMEOUT = 12
ASSET_REQUEST_TIMEOUT = 8

# ---------------- CONFIG ----------------
output_folder = str(CLONED_SITE_DIR)

logger = logging.getLogger(__name__)

# Per-crawl state (thread-local so parallel clone streams do not clobber each other).
_tls = threading.local()


class _CrawlContext:
    __slots__ = (
        "base_domain",
        "requested_hostname",
        "seeds",
        "blocked_reason",
        "visited_pages",
        "downloaded_files",
        "asset_paths",
        "queue",
        "max_pages",
        "progress",
        "dl_lock",
        "http_session",
        "on_progress",
        "pages_finished",
        "first_page_path",
        "in_page",
        "current_page_assets_total",
        "current_page_assets_done",
        "_last_progress_key",
        "_last_progress_at",
        "_peak_percent",
        "cf_browser_attempted",
        "flaresolverr",
    )

    def __init__(
        self,
        *,
        base_domain: str,
        seeds: list[str],
        max_pages: int,
        http_session: requests.Session,
        on_progress: Callable[[int, int, int], None] | None = None,
    ) -> None:
        self.base_domain = base_domain
        # Stable identity for UI/SSE; never changes when a seed redirects.
        self.requested_hostname = base_domain
        # Live FlareSolverr client during a FlareSolverr crawl (asset fallback).
        self.flaresolverr = None
        self.seeds = list(seeds)
        self.visited_pages: set[str] = set()
        self.downloaded_files: set[str] = set()
        # Asset URL -> local file path (assets are named by host + content type,
        # so the path cannot be recomputed from the URL alone).
        self.asset_paths: dict[str, str] = {}
        self.queue: deque[str] = deque(seeds)
        self.max_pages = max_pages
        self.progress = None
        self.dl_lock = threading.Lock()
        self.http_session = http_session
        self.on_progress = on_progress
        self.pages_finished = 0
        self.first_page_path = ""
        self.in_page = False
        self.current_page_assets_total = 0
        self.current_page_assets_done = 0
        self._last_progress_key = (-1, -1, -1)
        self._last_progress_at = 0.0
        self._peak_percent = 0
        self.blocked_reason = None
        self.cf_browser_attempted = False


def _try_cloudflare_browser_bypass(
    url: str, ctx: _CrawlContext
) -> tuple[str, str] | None:
    """One browser attempt per crawl to clear Cloudflare and seed session cookies."""
    if ctx.cf_browser_attempted:
        return None
    ctx.cf_browser_attempted = True
    return fetch_page_with_browser(url, ctx.http_session)


def _probe_needs_browser_crawl(session: requests.Session, url: str) -> bool:
    """Detect a real Cloudflare challenge interstitial (not normal CF-CDN sites)."""
    try:
        res = session.get(url, timeout=PAGE_REQUEST_TIMEOUT)
    except Exception:
        return False
    return is_cloudflare_challenge(res)


async def _browser_fix_css(
    context,
    css_content: bytes,
    css_url: str,
    css_local: str,
    ctx: _CrawlContext,
    sem: asyncio.Semaphore,
) -> bytes:
    import re

    text = css_content.decode(errors="ignore")
    found: dict[str, str] = {}
    for u in set(re.findall(r'url\(\s*["\']?(.*?)["\']?\s*\)', text)):
        if not u or u.startswith(("data:", "#", "blob:")):
            continue
        full = clean_url(urljoin(css_url, u))
        _, local = await _browser_download_asset(context, full, ctx, sem, None)
        if local:
            found[full] = local

    return _rewrite_css_urls(text, css_url, css_local, found.get).encode()


async def _browser_download_asset(
    context,
    asset_url: str,
    ctx: _CrawlContext,
    sem: asyncio.Semaphore,
    kind: str | None = None,
) -> tuple[str, str | None]:
    async with sem:
        if asset_url in ctx.downloaded_files:
            return asset_url, ctx.asset_paths.get(asset_url)
        body = await browser_fetch_bytes(
            context, asset_url, timeout_ms=ASSET_REQUEST_TIMEOUT * 1000
        )
        if not body:
            return asset_url, None
        local_path = _asset_local_path(asset_url, ctx, body=body, kind=kind)
        save_file(local_path, body)
        ctx.downloaded_files.add(asset_url)
        ctx.asset_paths[asset_url] = local_path
        return asset_url, local_path


async def _browser_download_page_assets(
    soup,
    page_url: str,
    ctx: _CrawlContext,
    context,
) -> None:
    jobs = _collect_asset_jobs(soup, page_url)

    if not jobs:
        ctx.current_page_assets_total = 0
        ctx.current_page_assets_done = 0
        _emit_progress(ctx)
        return

    ctx.current_page_assets_total = len(jobs)
    ctx.current_page_assets_done = 0
    _emit_progress(ctx)

    sem = asyncio.Semaphore(ASSET_DOWNLOAD_WORKERS)
    results = await asyncio.gather(
        *[_browser_download_asset(context, full, ctx, sem, kind) for _, _, full, kind in jobs]
    )
    by_url = dict(results)

    page_dir = os.path.dirname(get_local_path(page_url, ctx))
    for el, attr, full_url, _kind in jobs:
        local_path = by_url.get(full_url)
        if not local_path:
            ctx.current_page_assets_done = min(
                ctx.current_page_assets_done + 1, ctx.current_page_assets_total
            )
            continue
        el[attr] = os.path.relpath(local_path, page_dir).replace(os.sep, "/")
        _strip_integrity(el)
        if local_path.endswith(".css"):
            try:
                with open(local_path, "rb") as f:
                    fixed = await _browser_fix_css(
                        context, f.read(), full_url, local_path, ctx, sem
                    )
                save_file(local_path, fixed)
            except Exception:
                pass
        ctx.current_page_assets_done = min(
            ctx.current_page_assets_done + 1, ctx.current_page_assets_total
        )
    _emit_progress(ctx, force=True)


async def _async_browser_crawl(ctx: _CrawlContext) -> None:
    """Crawl an entire site inside one Camoufox session (no proxy, no requests)."""
    session_attempts = 2
    for attempt in range(session_attempts):
        xvfb, cm, context, page, user_data_dir = await _open_camoufox()
        browser_died = False
        try:
            while ctx.queue and len(ctx.visited_pages) < ctx.max_pages:
                url = ctx.queue.popleft()
                if url in ctx.visited_pages:
                    continue

                ctx.in_page = True
                ctx.current_page_assets_total = 0
                ctx.current_page_assets_done = 0
                _emit_progress(ctx, force=True)

                loaded = await browser_load_page(page, context, url)
                if loaded.get("error") == "browser_closed" and attempt + 1 < session_attempts:
                    ctx.queue.appendleft(url)
                    ctx.in_page = False
                    browser_died = True
                    break

                if not loaded.get("ok"):
                    detail = loaded.get("detail") or loaded.get("error") or "unknown"
                    ctx.blocked_reason = f"cloudflare_challenge:{detail}"
                    ctx.in_page = False
                    break

                html = loaded.get("html") or ""
                if _is_challenge_html(html):
                    ctx.blocked_reason = "cloudflare_challenge:browser_challenge_page"
                    ctx.in_page = False
                    logger.warning(
                        "Browser still on Cloudflare interstitial for %s — not saving",
                        url,
                    )
                    break

                page_url = _resolve_redirect_url(url, loaded.get("url"))
                if ctx.pages_finished == 0 and page_url != url:
                    prev_host = ctx.base_domain
                    page_url = _apply_seed_redirect(ctx, url, page_url)
                    if ctx.base_domain != prev_host:
                        _clear_site_output_dir(prev_host)
                if ctx.pages_finished > 0 and not _same_site(page_url, ctx.base_domain):
                    ctx.visited_pages.add(url)
                    ctx.in_page = False
                    continue

                soup = _make_soup(html)
                ctx.visited_pages.add(url)
                ctx.visited_pages.add(page_url)
                _emit_progress(ctx)
                await _browser_download_page_assets(soup, page_url, ctx, context)

                for a in soup.find_all("a"):
                    href = a.get("href")
                    if not href:
                        continue
                    full = urljoin(page_url, href)
                    parsed = urlparse(full)
                    if parsed.scheme not in ("http", "https"):
                        continue
                    if site_key(parsed.netloc) == ctx.base_domain:
                        if (
                            full not in ctx.visited_pages
                            and len(ctx.visited_pages) + len(ctx.queue) < ctx.max_pages
                        ):
                            ctx.queue.append(full)
                        a["href"] = os.path.relpath(
                            get_local_path(full, ctx),
                            os.path.dirname(get_local_path(page_url, ctx)),
                        )

                _save_page(page_url, soup, ctx)
                ctx.pages_finished += 1
                ctx.in_page = False
                ctx.current_page_assets_total = 0
                ctx.current_page_assets_done = 0
                _emit_progress(ctx, force=True)
                if ctx.progress:
                    ctx.progress.total = min(
                        ctx.max_pages, len(ctx.visited_pages) + len(ctx.queue)
                    )
                    ctx.progress.update(1)
                    ctx.progress.refresh()
        finally:
            await _close_camoufox(xvfb, cm, user_data_dir)

        if browser_died:
            logger.warning(
                "Camoufox browser closed mid-crawl (attempt %s); reopening session",
                attempt + 1,
            )
            continue
        break


def _browser_crawl_timeout_seconds(ctx: _CrawlContext) -> int:
    from app.services.cloudflare_clearance import CF_BROWSER_PROCESS_TIMEOUT

    return max(300, CF_BROWSER_PROCESS_TIMEOUT * max(1, min(ctx.max_pages, 30)))


def _run_flaresolverr_crawl(ctx: _CrawlContext) -> None:
    """Full-site crawl via FlareSolverr persistent session (official API)."""
    fs = FlareSolverrClient()
    if not fs.available():
        return

    # Prefer proxy when enabled; fall back to a direct session if create fails.
    created = fs.create_session(use_proxy=True)
    if not created and _flaresolverr_proxy_payload():
        logger.warning("FlareSolverr proxy session failed; retrying without proxy")
        created = fs.create_session(use_proxy=False)
    if not created:
        logger.warning("FlareSolverr session create failed; using one-shot requests")
    ctx.flaresolverr = fs if created else None
    try:
        while ctx.queue and len(ctx.visited_pages) < ctx.max_pages:
            url = ctx.queue.popleft()
            if url in ctx.visited_pages:
                continue

            ctx.in_page = True
            ctx.current_page_assets_total = 0
            ctx.current_page_assets_done = 0
            _emit_progress(ctx, force=True)

            result = fs.fetch(url)
            if not result.get("ok"):
                msg = result.get("message") or result.get("error") or "unknown"
                ctx.blocked_reason = f"cloudflare_challenge:flaresolverr:{msg}"
                ctx.in_page = False
                break

            html = result.get("html") or ""
            if _is_challenge_html(html):
                ctx.blocked_reason = "cloudflare_challenge:flaresolverr:challenge_page"
                ctx.in_page = False
                logger.warning(
                    "FlareSolverr returned a Cloudflare interstitial for %s — not saving",
                    url,
                )
                break

            apply_flaresolverr_solution(
                result.get("solution") or {}, ctx.http_session
            )
            page_url = _resolve_redirect_url(url, result.get("url"))
            if ctx.pages_finished == 0 and page_url != url:
                prev_host = ctx.base_domain
                page_url = _apply_seed_redirect(ctx, url, page_url)
                if ctx.base_domain != prev_host:
                    _clear_site_output_dir(prev_host)
            if ctx.pages_finished > 0 and not _same_site(page_url, ctx.base_domain):
                logger.info("Skipping off-site FlareSolverr redirect: %s → %s", url, page_url)
                ctx.visited_pages.add(url)
                ctx.in_page = False
                continue

            soup = _make_soup(html)
            ctx.visited_pages.add(url)
            ctx.visited_pages.add(page_url)
            _emit_progress(ctx)
            _download_page_assets(soup, page_url, ctx)

            for a in soup.find_all("a"):
                href = a.get("href")
                if not href:
                    continue
                full = urljoin(page_url, href)
                parsed = urlparse(full)
                if parsed.scheme not in ("http", "https"):
                    continue
                if site_key(parsed.netloc) == ctx.base_domain:
                    if (
                        full not in ctx.visited_pages
                        and len(ctx.visited_pages) + len(ctx.queue) < ctx.max_pages
                    ):
                        ctx.queue.append(full)
                    a["href"] = os.path.relpath(
                        get_local_path(full, ctx),
                        os.path.dirname(get_local_path(page_url, ctx)),
                    )

            _save_page(page_url, soup, ctx)
            ctx.pages_finished += 1
            ctx.in_page = False
            ctx.current_page_assets_total = 0
            ctx.current_page_assets_done = 0
            _emit_progress(ctx, force=True)
            if ctx.progress:
                ctx.progress.total = min(
                    ctx.max_pages, len(ctx.visited_pages) + len(ctx.queue)
                )
                ctx.progress.update(1)
                ctx.progress.refresh()
    finally:
        ctx.flaresolverr = None
        fs.destroy_session()


def _run_browser_crawl(ctx: _CrawlContext) -> None:
    """Run full-site browser crawl in a worker thread (keeps FastAPI loop free)."""

    def worker() -> None:
        _set_crawl_ctx(ctx)
        asyncio.run(_async_browser_crawl(ctx))

    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(worker).result(timeout=_browser_crawl_timeout_seconds(ctx))


def _reset_for_browser_retry(ctx: _CrawlContext) -> None:
    ctx.blocked_reason = None
    ctx.cf_browser_attempted = False
    ctx.pages_finished = 0
    ctx.first_page_path = ""
    ctx.visited_pages.clear()
    ctx.downloaded_files.clear()
    ctx.queue.clear()
    for seed in ctx.seeds:
        ctx.queue.append(seed)


def _compute_progress_percent(ctx: _CrawlContext) -> int:
    """Map crawl state to a monotonic 1–99% value (100 reserved for site_complete)."""
    cap = max(ctx.max_pages, 1)
    done = ctx.pages_finished

    page_pct = (done / cap) * 65.0

    current_pct = 0.0
    if ctx.in_page:
        page_slice = 65.0 / cap
        if ctx.current_page_assets_total > 0:
            asset_frac = ctx.current_page_assets_done / ctx.current_page_assets_total
            current_pct = page_slice * (0.12 + asset_frac * 0.88)
        else:
            current_pct = page_slice * 0.06

    file_pct = min(25.0, len(ctx.downloaded_files) * 0.55)

    raw = max(1, min(99, int(5 + page_pct + current_pct + file_pct)))
    if raw > ctx._peak_percent:
        ctx._peak_percent = raw

    return ctx._peak_percent


def _emit_progress(ctx: _CrawlContext, *, force: bool = False) -> None:
    if ctx.on_progress is None:
        return
    pages = len(ctx.visited_pages)
    files = len(ctx.downloaded_files)
    percent = _compute_progress_percent(ctx)
    key = (pages, files, percent)
    now = time.monotonic()
    if not force:
        if key == ctx._last_progress_key:
            return
        if now - ctx._last_progress_at < 0.05:
            return
    ctx._last_progress_key = key
    ctx._last_progress_at = now
    ctx.on_progress(pages, files, percent)


def _crawl_ctx() -> _CrawlContext:
    ctx = getattr(_tls, "crawl", None)
    if ctx is None:
        raise RuntimeError("clone crawl context is not active")
    return ctx


def _set_crawl_ctx(ctx: _CrawlContext | None) -> None:
    if ctx is None:
        if hasattr(_tls, "crawl"):
            delattr(_tls, "crawl")
    else:
        _tls.crawl = ctx


# ---------------- HELPERS ----------------
def clean_url(url):
    url, _ = urldefrag(url)
    url = (url or "").strip()
    if url and not url.startswith(("http://", "https://")):
        url = f"https://{url}"
    return url


def site_key(netloc: str) -> str:
    """Normalize host for grouping and same-site checks: lowercase, strip leading ``www.``, keep port."""
    n = (netloc or "").strip().lower()
    if not n:
        return ""
    if ":" in n:
        h, p = n.split(":", 1)
    else:
        h, p = n, None
    if h.startswith("www."):
        h = h[4:]
    return f"{h}:{p}" if p is not None else h


def save_file(path, content):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    if isinstance(content, str):
        content = content.encode("utf-8")
    with open(path, "wb") as f:
        f.write(content)


def _save_page(page_url: str, soup: BeautifulSoup, ctx: _CrawlContext) -> None:
    path = get_local_path(page_url, ctx)
    save_file(path, soup.prettify("utf-8"))
    if not ctx.first_page_path:
        ctx.first_page_path = path


def _ensure_root_index(ctx: _CrawlContext) -> None:
    """Give the mirror a root ``index.html`` when the homepage was not cloned.

    Cloning only ``/about-us`` saves ``about-us/index.html``. The preview, web
    hosts and the AMP tool all open the root ``index.html``, so save the first
    cloned page there as well, with its relative links adjusted.
    """
    source = ctx.first_page_path
    root = os.path.join(output_folder, ctx.base_domain)
    target = os.path.join(root, "index.html")
    if not source or not os.path.isfile(source) or os.path.exists(target):
        return

    with open(source, "rb") as f:
        soup = _make_soup(f.read().decode("utf-8", errors="replace"))
    source_dir = os.path.dirname(source)
    for el in soup.find_all(True):
        for attr, value in list(el.attrs.items()):
            if not isinstance(value, str) or not value or value[0] in "/#?":
                continue
            path, suffix = re.match(r"([^?#]*)(.*)", value, re.S).groups()
            if not path or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", path):
                continue
            local = os.path.normpath(os.path.join(source_dir, path))
            is_link = el.name == "a" and attr == "href"
            try:
                if is_link or os.path.isfile(local) or os.path.isfile(unquote(local)):
                    rel = os.path.relpath(local, root).replace(os.sep, "/")
                    el[attr] = rel + suffix
            except (OSError, ValueError):
                continue  # not a path, e.g. a long text attribute
    save_file(target, soup.prettify("utf-8"))


def _is_challenge_html(html: str | bytes | None) -> bool:
    if html is None:
        return False
    if isinstance(html, bytes):
        try:
            text = html.decode("utf-8", errors="ignore")
        except Exception:
            return False
    else:
        text = html
    return html_looks_like_cloudflare_challenge(text)


def _clear_site_output_dir(hostname: str) -> None:
    """Remove a previous mirror folder so stale CF interstitials are not downloaded."""
    key = site_key(hostname)
    if not key or ".." in key or "/" in key or "\\" in key:
        return
    path = os.path.join(output_folder, key)
    if not os.path.isdir(path):
        return
    try:
        import shutil

        shutil.rmtree(path)
        logger.info("Cleared previous clone output for %s", key)
    except OSError as exc:
        logger.warning("Could not clear clone output for %s: %s", key, exc)


def _looks_like_xml(text: str, content_type: str | None = None) -> bool:
    ct = (content_type or "").split(";")[0].strip().lower()
    if ct in ("application/xml", "text/xml", "image/svg+xml", "application/xhtml+xml"):
        return True
    head = (text or "").lstrip()[:200]
    return head.startswith("<?xml") or head.startswith("<svg")


def _ensure_meta_charset(soup: BeautifulSoup) -> None:
    """Pages are saved as UTF-8; declare it so opened-from-disk copies render right."""
    head = soup.head
    if head is None:
        return
    for meta in head.find_all("meta"):
        if meta.get("charset"):
            meta["charset"] = "utf-8"
            return
        if (meta.get("http-equiv") or "").lower() == "content-type":
            meta["content"] = "text/html; charset=utf-8"
            return
    head.insert(0, soup.new_tag("meta", charset="utf-8"))


def _make_soup(text: str, content_type: str | None = None) -> BeautifulSoup:
    if isinstance(text, str):
        text = repair_mojibake(text)
    if _looks_like_xml(text, content_type):
        try:
            return BeautifulSoup(text, features="xml")
        except Exception:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
                return BeautifulSoup(text, "html.parser")
    soup = BeautifulSoup(text, "html.parser")
    _ensure_meta_charset(soup)
    return soup


def _canonical_path_key(url_path: str) -> str:
    """Stable key for matching URL paths (home, overrides)."""
    p = (url_path or "").strip()
    if not p or p == "/":
        return "/"
    if not p.startswith("/"):
        p = "/" + p
    if len(p) > 1 and p.endswith("/"):
        p = p.rstrip("/")
    return p.lower()


def _sanitize_relpath(relp: str) -> str:
    """No absolute paths, no ``..``."""
    s = (relp or "").strip().replace("\\", "/").lstrip("/")
    parts = [x for x in s.split("/") if x and x != ".."]
    return os.path.join(*parts) if parts else "index.html"


def _normalize_path_overrides(raw: dict[str, str] | None) -> dict[str, str]:
    """Map canonical path key -> safe relative path under site folder."""
    if not raw:
        return {}
    out: dict[str, str] = {}
    for k, v in raw.items():
        key = _canonical_path_key(k)
        out[key] = _sanitize_relpath(v)
    return out


def _install_path_context(path_overrides: dict[str, str] | None) -> None:
    _tls.path_override_map = _normalize_path_overrides(path_overrides)


def _clear_path_context() -> None:
    _tls.path_override_map = {}


def _relpath_for_url_path(url_path: str) -> str:
    """Default mapping: home → ``index.html``; ``/contact`` → ``contact/index.html``; assets keep extension.

    Home and ``/index.html`` / ``/index.htm`` share root ``index.html`` so the homepage is not
    overwritten by a second file at the same path.
    """
    key = _canonical_path_key(url_path or "/")
    if key == "/":
        return "index.html"
    if key in ("/index.html", "/index.htm"):
        return "index.html"

    path = url_path or "/"
    if path != "/" and not path.startswith("/"):
        path = "/" + path
    if path.endswith("/") or path == "/":
        tail = path.strip("/")
        return os.path.join(tail, "index.html") if tail else "index.html"

    base = os.path.basename(path)
    _, ext = os.path.splitext(base)
    if ext:
        return path.lstrip("/")
    return os.path.join(path.lstrip("/"), "index.html")


def get_local_path(url: str, ctx: _CrawlContext | None = None) -> str:
    crawl = ctx or _crawl_ctx()
    parsed = urlparse(url)

    base_dir = os.path.join(output_folder, crawl.base_domain)

    key = _canonical_path_key(parsed.path or "/")
    override_map = getattr(_tls, "path_override_map", None) or {}
    if key in override_map:
        relp = override_map[key]
    else:
        relp = _relpath_for_url_path(parsed.path)

    return os.path.join(base_dir, relp)


# ---------------- ASSET NAMING ----------------
# <link rel=...> values that point at files the page needs. Others (canonical,
# alternate, preconnect, dns-prefetch, next/prev...) point at pages or bare
# hosts and must not be downloaded as assets: they would overwrite saved pages.
_ASSET_LINK_RELS = {
    "stylesheet",
    "icon",
    "shortcut",
    "apple-touch-icon",
    "apple-touch-icon-precomposed",
    "mask-icon",
    "manifest",
    "preload",
    "modulepreload",
}

# Server-side extensions say nothing about what the response is.
_DYNAMIC_EXTS = {".php", ".asp", ".aspx", ".jsp", ".cgi", ".pl", ".do", ".action"}

_CONTENT_TYPE_EXTS = {
    "text/css": ".css",
    "text/javascript": ".js",
    "application/javascript": ".js",
    "application/x-javascript": ".js",
    "application/ecmascript": ".js",
    "application/json": ".json",
    "application/manifest+json": ".webmanifest",
    "text/html": ".html",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/avif": ".avif",
    "image/svg+xml": ".svg",
    "image/x-icon": ".ico",
    "image/vnd.microsoft.icon": ".ico",
    "font/woff": ".woff",
    "font/woff2": ".woff2",
    "application/font-woff": ".woff",
    "application/font-woff2": ".woff2",
    "font/ttf": ".ttf",
    "font/otf": ".otf",
    "application/vnd.ms-fontobject": ".eot",
}

_KIND_EXTS = {"script": ".js", "style": ".css"}


def _sniff_ext(body: bytes | None) -> str | None:
    if not body:
        return None
    head = body[:64]
    if head.startswith(b"\x89PNG"):
        return ".png"
    if head.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if head.startswith(b"GIF8"):
        return ".gif"
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return ".webp"
    if head[4:12] in (b"ftypavif", b"ftypavis"):
        return ".avif"
    if head.startswith(b"wOF2"):
        return ".woff2"
    if head.startswith(b"wOFF"):
        return ".woff"
    if head.startswith(b"\x00\x00\x01\x00"):
        return ".ico"
    if head.startswith(b"%PDF"):
        return ".pdf"
    text = body[:512].lstrip().lower()
    if text.startswith(b"<svg") or (text.startswith(b"<?xml") and b"<svg" in body[:2048].lower()):
        return ".svg"
    return None


def _guess_asset_ext(
    content_type: str | None, body: bytes | None, kind: str | None
) -> str:
    ct = (content_type or "").split(";", 1)[0].strip().lower()
    ext = _CONTENT_TYPE_EXTS.get(ct)
    if ext and ext != ".html":
        return ext
    # Header missing, generic or wrong (HTML for an <img>): trust the bytes, then the tag.
    return _sniff_ext(body) or _KIND_EXTS.get(kind or "") or ext or ".bin"


def _safe_segment(seg: str) -> str:
    import re

    seg = re.sub(r"[^\w.\-~@+=,]", "_", seg)[:150]
    return seg or "_"


def _asset_local_path(
    url: str,
    ctx: _CrawlContext,
    *,
    content_type: str | None = None,
    body: bytes | None = None,
    kind: str | None = None,
) -> str:
    """Local file for a downloaded asset.

    Unlike pages, assets keep a real file extension (so the preview serves the
    right MIME type) and off-site assets live under ``_external/<host>/`` so a
    CDN file can never overwrite one of the site's own pages.
    """
    import hashlib

    parsed = urlparse(url)
    host = site_key(parsed.netloc)
    base_dir = os.path.join(output_folder, ctx.base_domain)
    if host and host != ctx.base_domain:
        base_dir = os.path.join(base_dir, "_external", _safe_segment(host))

    raw = parsed.path or "/"
    segs = [_safe_segment(x) for x in raw.split("/") if x and x not in (".", "..")]
    if raw.endswith("/") or not segs:
        segs.append("index")

    stem, ext = os.path.splitext(segs[-1])
    if not ext or ext.lower() in _DYNAMIC_EXTS:
        stem = segs[-1]
        ext = _guess_asset_ext(content_type, body, kind)
    if parsed.query:
        stem = f"{stem}.{hashlib.sha1(parsed.query.encode()).hexdigest()[:8]}"
    segs[-1] = f"{stem}{ext}"
    return os.path.join(base_dir, *segs)


def _asset_kind(tag: str, el) -> str | None:
    if tag == "script":
        return "script"
    if tag == "img":
        return "image"
    rels = el.get("rel") or []
    if isinstance(rels, str):
        rels = rels.split()
    rels = {r.lower() for r in rels}
    if "stylesheet" in rels:
        return "style"
    if "modulepreload" in rels:
        return "script"
    if "preload" in rels:
        as_ = (el.get("as") or "").lower()
        return {"script": "script", "style": "style", "image": "image"}.get(as_, as_ or None)
    return "image" if rels & {"icon", "apple-touch-icon", "mask-icon"} else None


def _collect_asset_jobs(soup, page_url: str) -> list[tuple[object, str, str, str | None]]:
    """(element, attribute, absolute URL, kind) for every asset the page loads."""
    jobs: list[tuple[object, str, str, str | None]] = []
    for tag, attr in [("img", "src"), ("script", "src"), ("link", "href")]:
        for el in soup.find_all(tag):
            src = (el.get(attr) or "").strip()
            if not src or src.startswith(("data:", "blob:", "javascript:", "#")):
                continue
            if tag == "link":
                rels = el.get("rel") or []
                if isinstance(rels, str):
                    rels = rels.split()
                if not {r.lower() for r in rels} & _ASSET_LINK_RELS:
                    continue
            full = clean_url(urljoin(page_url, src))
            if urlparse(full).scheme not in ("http", "https"):
                continue
            jobs.append((el, attr, full, _asset_kind(tag, el)))
    return jobs


def _strip_integrity(el) -> None:
    """Local copies are rewritten (CSS) or re-served, so SRI hashes / CORS
    attributes would make the browser refuse them."""
    for attr in ("integrity", "crossorigin"):
        if attr in el.attrs:
            del el[attr]


def _rewrite_css_urls(text: str, css_url: str, css_local: str, resolve) -> str:
    """Rewrite ``url(...)`` references; ``resolve(abs_url) -> local path | None``."""
    import re

    for u in set(re.findall(r'url\(\s*["\']?(.*?)["\']?\s*\)', text)):
        if not u or u.startswith(("data:", "#", "blob:")):
            continue
        local = resolve(clean_url(urljoin(css_url, u)))
        if local:
            rel = os.path.relpath(local, os.path.dirname(css_local)).replace(os.sep, "/")
            text = text.replace(u, rel)
    return text


_TEXT_ASSET_TYPES = {
    "style": "text/css",
    "script": "application/javascript",
}


def _fetch_protected_asset(
    url: str, crawl: _CrawlContext, kind: str | None
) -> tuple[bytes | None, str | None]:
    """Same-site asset Cloudflare challenged for plain ``requests``.

    1. curl_cffi with Chrome TLS + the session's clearance cookies.
    2. CSS/JS only: fetch through the live FlareSolverr browser session.
    """
    res = fetch_with_browser_tls(url, crawl.http_session, ASSET_REQUEST_TIMEOUT)
    if res is not None:
        return res.content, res.headers.get("Content-Type")

    if kind is None:
        path = urlparse(url).path.lower()
        if path.endswith(".css"):
            kind = "style"
        elif path.endswith((".js", ".mjs")):
            kind = "script"
    fs = crawl.flaresolverr
    if fs is not None and kind in _TEXT_ASSET_TYPES:
        text = fs.fetch_text_asset(url)
        if text is not None:
            logger.info("Fetched CF-protected %s via FlareSolverr: %s", kind, url)
            return text.encode("utf-8"), _TEXT_ASSET_TYPES[kind]

    logger.info("Cloudflare blocked asset, skipped: %s", url)
    return None, None


def download_file(
    url: str, ctx: _CrawlContext | None = None, kind: str | None = None
) -> str | None:
    crawl = ctx or _crawl_ctx()
    url = clean_url(url)

    with crawl.dl_lock:
        if url in crawl.downloaded_files:
            return crawl.asset_paths.get(url)

    try:
        res = crawl.http_session.get(
            url,
            timeout=ASSET_REQUEST_TIMEOUT,
        )
        content_type = res.headers.get("Content-Type")
        body = res.content if res.status_code == 200 else None

        if body is not None and is_cloudflare_challenge(res):
            body = None
        if body is None and res.status_code in (200, 403, 503) and _same_site(
            url, crawl.base_domain
        ):
            body, content_type = _fetch_protected_asset(url, crawl, kind)
        if body is None:
            # Skip protected/missing assets — do not fail the whole clone.
            return None

        local_path = _asset_local_path(
            url,
            crawl,
            content_type=content_type,
            body=body,
            kind=kind,
        )
        save_file(local_path, body)

        with crawl.dl_lock:
            crawl.downloaded_files.add(url)
            crawl.asset_paths[url] = local_path
            if crawl.in_page and crawl.current_page_assets_total > 0:
                crawl.current_page_assets_done = min(
                    crawl.current_page_assets_done + 1,
                    crawl.current_page_assets_total,
                )
        _emit_progress(crawl, force=True)
        return local_path
    except Exception:
        return None


def fix_css(css_content: bytes, css_url: str, css_local: str, ctx: _CrawlContext) -> bytes:
    text = css_content.decode(errors="ignore")
    return _rewrite_css_urls(
        text, css_url, css_local, lambda full: download_file(full, ctx)
    ).encode()


# ---------------- CORE CRAWLER ----------------
def _download_page_assets(soup, page_url: str, ctx: _CrawlContext) -> None:
    """Download img/script/link assets for one page in parallel."""
    jobs = _collect_asset_jobs(soup, page_url)

    if not jobs:
        ctx.current_page_assets_total = 0
        ctx.current_page_assets_done = 0
        _emit_progress(ctx)
        return

    ctx.current_page_assets_total = len(jobs)
    ctx.current_page_assets_done = 0
    _emit_progress(ctx)

    def fetch(job):
        _set_crawl_ctx(ctx)
        el, attr, full_url, kind = job
        return el, attr, full_url, download_file(full_url, ctx, kind)

    with ThreadPoolExecutor(max_workers=ASSET_DOWNLOAD_WORKERS) as pool:
        results = list(pool.map(fetch, jobs))

    page_dir = os.path.dirname(get_local_path(page_url, ctx))
    for el, attr, full_url, local_path in results:
        if not local_path:
            continue
        el[attr] = os.path.relpath(local_path, page_dir).replace(os.sep, "/")
        _strip_integrity(el)
        if local_path.endswith(".css"):
            try:
                with open(local_path, "rb") as f:
                    fixed = fix_css(f.read(), full_url, local_path, ctx)
                save_file(local_path, fixed)
            except Exception:
                pass


def _count_files_in_dir(path: str) -> int:
    if not path or not os.path.isdir(path):
        return 0
    total = 0
    for _root, _dirs, files in os.walk(path):
        total += len(files)
    return total


def _same_site(url_or_netloc: str, base_domain: str) -> bool:
    netloc = url_or_netloc
    if "://" in (url_or_netloc or ""):
        netloc = urlparse(url_or_netloc).netloc
    return site_key(netloc) == base_domain and bool(base_domain)


def _resolve_redirect_url(requested: str, final: str | None) -> str:
    """Prefer the final URL after HTTP redirects."""
    requested = clean_url(requested)
    if not final:
        return requested
    final = clean_url(final)
    return final or requested


def _redirect_map_path(requested_hostname: str) -> str:
    key = site_key(requested_hostname) or requested_hostname
    safe = key.replace("/", "_").replace("\\", "_").replace("..", "_")
    return os.path.join(output_folder, f".redirect-{safe}")


def _write_redirect_map(requested_hostname: str, final_hostname: str) -> None:
    """Remember seed re-homes so download can resolve the original hostname."""
    requested_key = site_key(requested_hostname) or requested_hostname
    final_key = site_key(final_hostname) or final_hostname
    if not requested_key or not final_key or requested_key == final_key:
        return
    try:
        os.makedirs(output_folder, exist_ok=True)
        with open(_redirect_map_path(requested_key), "w", encoding="utf-8") as fh:
            fh.write(final_key)
    except OSError as exc:
        logger.debug("Could not write redirect map for %s: %s", requested_key, exc)


def _read_redirect_map(requested_hostname: str) -> str | None:
    requested_key = site_key(requested_hostname) or requested_hostname
    if not requested_key:
        return None
    path = _redirect_map_path(requested_key)
    try:
        with open(path, encoding="utf-8") as fh:
            final = site_key(fh.read().strip())
        return final or None
    except OSError:
        return None


def _apply_seed_redirect(ctx: _CrawlContext, requested: str, final: str) -> str:
    """Update crawl home when the first/seed URL redirects (same or new host).

    Same-site redirects (www/apex, http/https, path) normalize the start URL.
    Cross-host redirects (shortener → real site) re-home ``base_domain`` so
    pages/assets save under the final hostname.

    Always rewrites the crawl queue to start at ``final`` — otherwise the
    pre-redirect URL can sit in ``visited_pages`` while still being the only
    queued item, and the crawl exits with nothing saved.
    """
    final_url = _resolve_redirect_url(requested, final)
    requested_clean = clean_url(requested)
    if final_url == requested_clean:
        return final_url

    final_key = site_key(urlparse(final_url).netloc)
    if not final_key:
        return final_url

    if final_key != ctx.base_domain:
        logger.info(
            "Seed redirect re-home: %s (%s) → %s (%s)",
            requested,
            ctx.base_domain,
            final_url,
            final_key,
        )
        ctx.base_domain = final_key
        ctx.seeds = [final_url]
        if ctx.progress is not None:
            ctx.progress.set_description(f"Cloning {final_key}")
    else:
        logger.info("Same-site redirect: %s → %s", requested, final_url)
        if ctx.seeds and clean_url(ctx.seeds[0]) == requested_clean:
            ctx.seeds[0] = final_url

    # Keep any other same-site seeds; drop the pre-redirect URL.
    extras = [
        u
        for u in ctx.queue
        if clean_url(u) not in (requested_clean, final_url)
        and _same_site(u, ctx.base_domain)
    ]
    ctx.visited_pages.add(requested_clean)
    ctx.queue.clear()
    ctx.queue.append(final_url)
    for u in extras:
        ctx.queue.append(u)

    return final_url


def _extract_meta_refresh_url(html: str, base_url: str) -> str | None:
    """Follow a single HTML meta-refresh target when present."""
    if not html or "http-equiv" not in html.lower():
        return None
    try:
        soup = _make_soup(html)
    except Exception:
        return None
    for meta in soup.find_all("meta"):
        equiv = (meta.get("http-equiv") or "").strip().lower()
        if equiv != "refresh":
            continue
        content = (meta.get("content") or "").strip()
        if not content:
            continue
        # Formats: "0;url=https://..." or "0; URL=/path"
        parts = content.split(";", 1)
        if len(parts) < 2:
            continue
        target = parts[1].strip()
        if target.lower().startswith("url="):
            target = target[4:].strip().strip("'\"")
        if not target:
            continue
        absolute = clean_url(urljoin(base_url, target))
        if absolute and absolute != clean_url(base_url):
            return absolute
    return None


def _follow_document_redirects(
    session: requests.Session,
    url: str,
    *,
    html: str | None = None,
    final_url: str | None = None,
    max_hops: int = 3,
) -> tuple[str, str | None, requests.Response | None]:
    """Resolve HTTP + meta-refresh redirects for a seed URL.

    Returns ``(final_url, html_or_none, last_response_or_none)``.
    """
    current = clean_url(url)
    last_res: requests.Response | None = None
    body = html

    if final_url:
        current = _resolve_redirect_url(url, final_url)

    for _ in range(max_hops):
        if body is None:
            try:
                last_res = session.get(
                    current, timeout=PAGE_REQUEST_TIMEOUT, allow_redirects=True
                )
            except Exception:
                break
            current = _resolve_redirect_url(current, last_res.url)
            if last_res.status_code != 200:
                return current, None, last_res
            body = last_res.text

        nxt = _extract_meta_refresh_url(body, current)
        if not nxt:
            return current, body, last_res
        logger.info("Meta-refresh redirect: %s → %s", current, nxt)
        current = nxt
        body = None
        last_res = None

    return current, body, last_res


def _cf_retry_window_seconds() -> float:
    """No new clearance retry starts after this long (env: CLONE_CF_RETRY_WINDOW_SECONDS)."""
    return max(0.0, float(os.getenv("CLONE_CF_RETRY_WINDOW_SECONDS", "240")))


def _container_memory_limit_mb() -> int | None:
    """Memory limit of this container in MB, or None when unlimited/unknown."""
    for path in (
        "/sys/fs/cgroup/memory.max",
        "/sys/fs/cgroup/memory/memory.limit_in_bytes",
    ):
        try:
            with open(path) as fh:
                raw = fh.read().strip()
        except OSError:
            continue
        if raw.isdigit() and int(raw) < 1 << 50:  # cgroup v1 "unlimited" is ~2**63
            return int(raw) // (1024 * 1024)
        return None
    return None


def _enough_memory_for_browser() -> bool:
    """A browser in a small container gets the whole API killed, so don't start one."""
    limit = _container_memory_limit_mb()
    needed = int(os.getenv("CLONE_BROWSER_MIN_MEMORY_MB", "1500"))
    return limit is None or limit >= needed


def _cf_first_page_retries() -> int:
    """Retries only used on confirmed Cloudflare challenge sites."""
    return max(1, int(os.getenv("CLONE_CF_FIRST_PAGE_RETRIES", "6")))


def crawl(url: str, ctx: _CrawlContext) -> None:
    url = clean_url(url)

    if url in ctx.visited_pages:
        return

    ctx.in_page = True
    ctx.current_page_assets_total = 0
    ctx.current_page_assets_done = 0
    _emit_progress(ctx, force=True)

    try:
        res = ctx.http_session.get(
            url,
            timeout=PAGE_REQUEST_TIMEOUT,
            allow_redirects=True,
        )

        final_url = _resolve_redirect_url(url, res.url)
        html = res.text if res.status_code == 200 else None

        # First page: also follow HTML meta-refresh hops (common soft redirects).
        if ctx.pages_finished == 0 and res.status_code == 200 and html:
            followed, html, follow_res = _follow_document_redirects(
                ctx.http_session,
                url,
                html=html,
                final_url=final_url,
            )
            if follow_res is not None:
                res = follow_res
            final_url = followed

        # First page / seed: re-home crawl if redirect landed on another host.
        if ctx.pages_finished == 0 and final_url != url:
            final_url = _apply_seed_redirect(ctx, url, final_url)

        # Later pages: if redirect left the site, skip (do not follow off-site).
        if ctx.pages_finished > 0 and not _same_site(final_url, ctx.base_domain):
            logger.info("Skipping off-site redirect: %s → %s", url, final_url)
            ctx.visited_pages.add(url)
            ctx.in_page = False
            return

        needs_browser = is_cloudflare_challenge(res)

        if needs_browser:
            # Outer runner waits/queues for clearance (CF retries only).
            ctx.blocked_reason = "cloudflare_challenge"
            ctx.in_page = False
            return
        if res.status_code != 200:
            if ctx.blocked_reason is None:
                ctx.blocked_reason = f"http_{res.status_code}"
            ctx.in_page = False
            return

        if html is None:
            html = res.text
        if _is_challenge_html(html):
            ctx.blocked_reason = "cloudflare_challenge"
            ctx.in_page = False
            return

        content_type = res.headers.get("Content-Type")
        soup = _make_soup(html, content_type)
        page_url = final_url

    except requests.Timeout:
        if ctx.blocked_reason is None:
            ctx.blocked_reason = "timeout"
        ctx.in_page = False
        return
    except Exception:
        if ctx.blocked_reason is None:
            ctx.blocked_reason = "request_failed"
        ctx.in_page = False
        return

    ctx.visited_pages.add(url)
    ctx.visited_pages.add(page_url)
    _emit_progress(ctx)
    _download_page_assets(soup, page_url, ctx)
    _emit_progress(ctx, force=True)

    for a in soup.find_all("a"):
        href = a.get("href")
        if not href:
            continue

        full = urljoin(page_url, href)
        parsed = urlparse(full)
        if parsed.scheme not in ("http", "https"):
            continue

        if site_key(parsed.netloc) == ctx.base_domain:
            if (
                full not in ctx.visited_pages
                and len(ctx.visited_pages) + len(ctx.queue) < ctx.max_pages
            ):
                ctx.queue.append(full)

            a["href"] = os.path.relpath(
                get_local_path(full, ctx),
                os.path.dirname(get_local_path(page_url, ctx)),
            )

    _save_page(page_url, soup, ctx)

    ctx.pages_finished += 1
    ctx.in_page = False
    ctx.current_page_assets_total = 0
    ctx.current_page_assets_done = 0
    _emit_progress(ctx, force=True)

    if ctx.progress:
        ctx.progress.update(1)


# ---------------- RUNNER WITH PROGRESS ----------------
def _group_seeds_by_host(seeds: list[str]) -> list[tuple[str, list[str]]]:
    """Group by ``site_key(netloc)`` so ``www.`` and apex share one crawl; order by first appearance."""
    by_key: "OrderedDict[str, list[str]]" = OrderedDict()
    for s in seeds:
        raw = urlparse(s).netloc
        key = site_key(raw)
        if not key:
            continue
        if key not in by_key:
            by_key[key] = []
        if s not in by_key[key]:
            by_key[key].append(s)
    return [(k, list(dict.fromkeys(urls))) for k, urls in by_key.items()]


def _run_http_crawl_loop(ctx: _CrawlContext, max_pages: int) -> None:
    while ctx.queue and len(ctx.visited_pages) < max_pages:
        url = ctx.queue.popleft()
        crawl(url, ctx)

        _emit_progress(ctx, force=True)

        if (
            ctx.blocked_reason == "cloudflare_challenge"
            or (
                isinstance(ctx.blocked_reason, str)
                and ctx.blocked_reason.startswith("cloudflare_challenge")
            )
        ):
            break

        if ctx.progress:
            ctx.progress.total = min(
                max_pages, len(ctx.visited_pages) + len(ctx.queue)
            )
            ctx.progress.refresh()


def _recover_cf_with_http_or_browser(
    seeds: list[str], session: requests.Session
) -> bool:
    """Last-chance recovery after Camoufox full crawl fails."""
    if try_http_cf_bypass(seeds[0], session):
        return True
    return fetch_page_with_browser(seeds[0], session) is not None


def _cf_blocked_with_no_pages(ctx: _CrawlContext) -> bool:
    return ctx.pages_finished == 0 and (
        ctx.blocked_reason == "cloudflare_challenge"
        or (
            isinstance(ctx.blocked_reason, str)
            and ctx.blocked_reason.startswith("cloudflare_challenge")
        )
    )


def _await_cf_clearance_then_http(
    ctx: _CrawlContext, seeds: list[str], max_pages: int
) -> bool:
    """CF-only: wait/retry until the first challenge page clears, then HTTP crawl.

    ``CLONE_CF_FIRST_PAGE_RETRIES`` applies here only — never on normal sites.
    Follows redirects to the final host before crawling.
    """
    import time as _time

    retries = _cf_first_page_retries()
    seed = seeds[0]
    deadline = _time.monotonic() + _cf_retry_window_seconds()

    for attempt in range(retries):
        if attempt > 0:
            pause = min(45.0, 8.0 * attempt)
            if _time.monotonic() + pause > deadline:
                logger.info(
                    "CF retry window used up for %s after %s attempts", seed, attempt
                )
                break
            logger.info(
                "CF clearance wait %s/%s for %s (sleep %.0fs)",
                attempt + 1,
                retries,
                seed,
                pause,
            )
            if ctx.on_progress:
                _emit_progress(ctx, force=True)
            _time.sleep(pause)

        if try_http_cf_bypass(seed, ctx.http_session):
            try:
                res = ctx.http_session.get(
                    seed, timeout=PAGE_REQUEST_TIMEOUT, allow_redirects=True
                )
            except Exception as exc:
                logger.info("Post-bypass GET failed for %s: %s", seed, exc)
                continue
            if res.status_code == 200 and not is_cloudflare_challenge(res):
                followed, _body, _ = _follow_document_redirects(
                    ctx.http_session,
                    seed,
                    html=res.text,
                    final_url=res.url,
                )
                final = _apply_seed_redirect(ctx, seed, followed)
                ctx.blocked_reason = None
                _reset_for_browser_retry(ctx)
                # Queue the final URL after redirect re-home.
                ctx.queue.clear()
                ctx.queue.append(final)
                for s in ctx.seeds:
                    if s != final:
                        ctx.queue.append(s)
                logger.info(
                    "CF cleared for %s → %s — starting HTTP crawl", seed, final
                )
                _run_http_crawl_loop(ctx, max_pages)
                return ctx.pages_finished > 0

        if flaresolverr_is_available():
            _reset_for_browser_retry(ctx)
            _run_flaresolverr_crawl(ctx)
            if ctx.pages_finished > 0:
                ctx.blocked_reason = None
                return True

    return False


def _run_cf_clone_path(ctx: _CrawlContext, seeds: list[str], max_pages: int) -> None:
    """Cloudflare-only path: wait for first successful download (retries + redirects)."""
    if _await_cf_clearance_then_http(ctx, seeds, max_pages):
        return

    if not _enough_memory_for_browser():
        logger.warning(
            "Skipping browser crawl: container has only %s MB of memory",
            _container_memory_limit_mb(),
        )
        ctx.blocked_reason = "cloudflare_challenge:low_memory"
        return

    # Always try Camoufox when HTTP/FlareSolverr clearance failed — previously
    # skipped whenever FlareSolverr was merely *configured*, even if it failed.
    logger.info("FlareSolverr/HTTP clearance failed — trying Camoufox browser crawl")
    _reset_for_browser_retry(ctx)
    try:
        _run_browser_crawl(ctx)
    except Exception as exc:
        logger.warning("Camoufox CF crawl failed: %s", exc)
    if ctx.pages_finished > 0:
        return

    if _recover_cf_with_http_or_browser(seeds, ctx.http_session):
        _reset_for_browser_retry(ctx)
        _run_http_crawl_loop(ctx, max_pages)

    if ctx.pages_finished == 0 and not ctx.blocked_reason:
        ctx.blocked_reason = "cloudflare_challenge:clearance_timeout"


def _run_clone_same_host(
    seeds: list[str],
    show_progress: bool,
    path_overrides: dict[str, str] | None = None,
    on_progress: Callable[[int, int, int], None] | None = None,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> dict:
    """Single-domain crawl. `seeds` must share one non-empty netloc."""
    max_pages = max(1, int(max_pages))
    _install_path_context(path_overrides)
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    try:
        if not seeds:
            raise ValueError("urls must not be empty")
        base_domain = site_key(urlparse(seeds[0]).netloc)
        if not base_domain:
            raise ValueError("Invalid URL (missing hostname)")

        ctx = _CrawlContext(
            base_domain=base_domain,
            seeds=seeds,
            max_pages=max_pages,
            http_session=session,
            on_progress=on_progress,
        )
        _set_crawl_ctx(ctx)

        if show_progress:
            ctx.progress = tqdm(total=1, desc=f"Cloning {base_domain}", unit="page")

        # Drop stale mirrors (e.g. previously saved CF "Just a moment" pages).
        _clear_site_output_dir(base_domain)

        use_browser = _probe_needs_browser_crawl(session, seeds[0])

        # Resolve seed redirects for normal sites (HTTP + meta-refresh).
        if not use_browser:
            try:
                seed0 = seeds[0]
                final, _body, probe = _follow_document_redirects(
                    session, seed0
                )
                if probe is not None and probe.status_code == 200 and final:
                    applied = _apply_seed_redirect(ctx, seed0, final)
                    base_domain = ctx.base_domain
                    if applied != clean_url(seed0):
                        logger.info(
                            "Seed resolved after redirects: %s → %s (host=%s)",
                            seed0,
                            applied,
                            base_domain,
                        )
            except Exception:
                pass

        if use_browser:
            logger.info(
                "Cloudflare challenge detected for %s — CF retries only "
                "(CLONE_CF_FIRST_PAGE_RETRIES=%s)",
                base_domain,
                _cf_first_page_retries(),
            )
            _run_cf_clone_path(ctx, seeds, max_pages)
        else:
            _run_http_crawl_loop(ctx, max_pages)

            # Mid-crawl CF on first page only (not assets): wait then retry once.
            if _cf_blocked_with_no_pages(ctx):
                logger.info("CF appeared during HTTP crawl — waiting for clearance")
                _reset_for_browser_retry(ctx)
                if ctx.progress:
                    ctx.progress.n = 0
                    ctx.progress.total = 1
                    ctx.progress.refresh()
                _run_cf_clone_path(ctx, seeds, max_pages)

        if ctx.progress:
            ctx.progress.close()
            ctx.progress = None

        _ensure_root_index(ctx)

        # Seed/CF redirects may re-home mid-crawl — always use the live host.
        base_domain = ctx.base_domain
        out = os.path.join(output_folder, base_domain)
        truncated = bool(ctx.queue) and len(ctx.visited_pages) >= max_pages
        files_on_disk = _count_files_in_dir(out)
        pages_saved = ctx.pages_finished

        # If pages were saved but the counted folder is empty, the mirror may
        # still exist under a prior host name — recover from redirect map / disk.
        if pages_saved > 0 and files_on_disk == 0:
            for candidate in (
                base_domain,
                ctx.requested_hostname,
                _read_redirect_map(ctx.requested_hostname),
            ):
                if not candidate:
                    continue
                alt = os.path.join(output_folder, site_key(candidate) or candidate)
                count = _count_files_in_dir(alt)
                if count > 0:
                    base_domain = site_key(candidate) or candidate
                    out = alt
                    files_on_disk = count
                    break

        _write_redirect_map(ctx.requested_hostname, base_domain)

        result: dict = {
            "hostname": base_domain,
            "requested_hostname": ctx.requested_hostname,
            "output_path": out if files_on_disk > 0 else "",
            "pages_visited": pages_saved,
            "files_downloaded": files_on_disk,
            "truncated": truncated,
            "max_pages": max_pages,
        }

        # Only treat CF as a hard failure when nothing was saved.
        if pages_saved == 0 and (
            ctx.blocked_reason == "cloudflare_challenge"
            or (
                isinstance(ctx.blocked_reason, str)
                and ctx.blocked_reason.startswith("cloudflare_challenge")
            )
        ):
            detail = ""
            if isinstance(ctx.blocked_reason, str) and ":" in ctx.blocked_reason:
                detail = ctx.blocked_reason.split(":", 1)[1]
            suffix = f" ({detail})" if detail else ""
            if "hard_block" in (detail or ""):
                result["error"] = (
                    "Cloudflare hard-blocked this request (IP/WAF). "
                    "Whitelist this server's IP in Cloudflare, or try again later."
                    f"{suffix}"
                )
            elif detail == "low_memory":
                result["error"] = (
                    "This site is protected by a Cloudflare challenge, and this "
                    "server has too little memory to open it in a browser "
                    "(2 GB recommended). If you own the site, allow this server "
                    "in Cloudflare."
                )
            elif "browser_closed" in (detail or ""):
                result["error"] = (
                    "The browser session crashed while waiting for Cloudflare. "
                    "Retry the clone, or check FlareSolverr logs."
                    f"{suffix}"
                )
            else:
                result["error"] = (
                    "Cloudflare is blocking automated access to this site, so it "
                    "was not cloned. If you own the site, allow this server in "
                    "Cloudflare and try again."
                    f"{suffix}"
                )
        elif pages_saved == 0 and files_on_disk == 0:
            if ctx.blocked_reason == "timeout":
                result["error"] = "Request timed out - the site did not respond in time"
            elif ctx.blocked_reason == "request_failed":
                result["error"] = (
                    "Could not reach the site - check the URL or try again later"
                )
            elif isinstance(ctx.blocked_reason, str) and ctx.blocked_reason.startswith(
                "http_"
            ):
                code = ctx.blocked_reason.removeprefix("http_")
                result["error"] = (
                    f"Site returned HTTP {code} - access may be blocked or the URL is invalid"
                )
            else:
                result["error"] = (
                    "No pages could be saved - the site may have blocked access "
                    "or returned an error"
                )
        elif files_on_disk == 0:
            result["error"] = "Mirror is empty - no files were written to disk"

        return result
    finally:
        session.close()
        _set_crawl_ctx(None)
        _clear_path_context()


def run_clone(
    start_url_param: str | list[str],
    show_progress: bool = True,
    path_overrides: dict[str, str] | None = None,
):
    """Clone into ``output_folder/<hostname>/`` per site.

    - One URL or multiple URLs **on the same host**: one crawl (multiple entry points).
    - Multiple **different** hosts: one crawl per host, in order of first appearance.
    - Optional ``path_overrides``: map URL path (e.g. ``/contact``) to a file under the site dir
      (e.g. ``contact/index.html``). Keys are normalized (case, trailing slash).
    """
    if isinstance(start_url_param, str):
        seeds = [clean_url(start_url_param)]
    else:
        if not start_url_param:
            raise ValueError("urls must not be empty")
        seeds = [clean_url(u) for u in start_url_param]
        seeds = list(dict.fromkeys(seeds))

    groups = _group_seeds_by_host(seeds)
    if not groups:
        raise ValueError("No valid URLs with a hostname")

    if len(groups) == 1:
        return _run_clone_same_host(groups[0][1], show_progress, path_overrides)

    results = []
    total_pages = 0
    total_files = 0
    for _host, host_seeds in groups:
        r = _run_clone_same_host(
            host_seeds, show_progress=False, path_overrides=path_overrides
        )
        results.append(r)
        total_pages += r["pages_visited"]
        total_files += r["files_downloaded"]

    return {
        "multi_domain": True,
        "domains": len(results),
        "results": results,
        "total_pages_visited": total_pages,
        "total_files_downloaded": total_files,
    }


def parse_urls_from_text(text: str) -> list[str]:
    """One URL per line; strip; skip empty lines and ``#`` comments."""
    out: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        out.append(line)
    return list(dict.fromkeys(out))


def _batch_grouping_payload(
    seeds: list[str], groups: list[tuple[str, list[str]]]
) -> dict:
    """Explain how URLs were merged; parallel workers only run for multiple *distinct* site groups."""
    return {
        "input_urls_after_dedupe": len(seeds),
        "distinct_site_groups": len(groups),
        "groups": [
            {"site_key": k, "url_count_in_group": len(sds), "seeds": sds}
            for k, sds in groups
        ],
        "multi_process": len(groups) > 1,
        "note": (
            "Parallel batch uses one process per distinct site (after grouping). "
            "Multiple URLs on the same site are merged into one crawl with several starting URLs. "
            "www.example.com and example.com count as one site."
        ),
    }


def _worker_clone_domain(args: tuple[list[str], dict[str, str] | None, int]) -> dict:
    """Process entry point: one hostname group per process (avoids shared globals across threads)."""
    seeds, path_overrides, max_pages = args
    try:
        return _run_clone_same_host(
            seeds,
            show_progress=False,
            path_overrides=path_overrides,
            max_pages=max_pages,
        )
    except Exception as e:
        host = site_key(urlparse(seeds[0]).netloc) if seeds else ""
        return {
            "hostname": host,
            "requested_hostname": host,
            "output_path": "",
            "pages_visited": 0,
            "files_downloaded": 0,
            "error": str(e),
        }


def _worker_clone_domain_streaming(
    args: tuple[list[str], dict[str, str] | None, object, str, int],
) -> dict:
    """Thread worker: progress events on a shared queue."""
    seeds, path_overrides, progress_queue, hostname, max_pages = args
    started = time.monotonic()

    if progress_queue is not None:
        progress_queue.put(
            {
                "type": "site_start",
                "hostname": hostname,
                "percent": 0,
            }
        )

    def on_progress(pages: int, files: int, percent: int) -> None:
        if progress_queue is not None:
            progress_queue.put(
                {
                    "type": "site_progress",
                    "hostname": hostname,
                    "pagesVisited": pages,
                    "filesDownloaded": files,
                    "percent": percent,
                }
            )

    last_counts = [-1, -1, -1]

    def on_progress_deduped(pages: int, files: int, percent: int) -> None:
        if (
            pages == last_counts[0]
            and files == last_counts[1]
            and percent == last_counts[2]
        ):
            return
        last_counts[0] = pages
        last_counts[1] = files
        last_counts[2] = percent
        on_progress(pages, files, percent)

    try:
        result = _run_clone_same_host(
            seeds,
            show_progress=False,
            path_overrides=path_overrides,
            on_progress=on_progress_deduped,
            max_pages=max_pages,
        )
    except Exception as e:
        result = {
            "hostname": hostname,
            "requested_hostname": hostname,
            "output_path": "",
            "pages_visited": 0,
            "files_downloaded": 0,
            "error": str(e),
        }
    result.setdefault("requested_hostname", hostname)
    result["elapsed_seconds"] = round(time.monotonic() - started, 1)
    return result


def _site_result_payload(result: dict) -> dict:
    files = result.get("files_downloaded", 0)
    has_error = bool(result.get("error"))

    # Raw crawl result: hostname = folder (final). Payload already shaped: may
    # already carry finalHostname with hostname = requested (stable UI id).
    if "requested_hostname" in result:
        final = result.get("hostname", "")
        requested = result.get("requested_hostname") or final
    elif result.get("finalHostname") or result.get("final_hostname"):
        requested = result.get("hostname", "")
        final = (
            result.get("final_hostname")
            or result.get("finalHostname")
            or requested
        )
    else:
        final = result.get("hostname", "")
        requested = final

    requested_key = site_key(requested) or requested
    final_key = site_key(final) or final

    payload = {
        "hostname": requested_key,
        "outputPath": result.get("output_path", ""),
        "pagesVisited": result.get("pages_visited", 0),
        "filesDownloaded": files,
        "downloadable": files > 0 and not has_error,
    }
    if final_key and final_key != requested_key:
        payload["finalHostname"] = final_key
    elapsed = result.get("elapsed_seconds")
    if elapsed is not None:
        payload["elapsedSeconds"] = elapsed
    if not has_error:
        payload["percent"] = 100
    if has_error:
        payload["error"] = result["error"]
    if result.get("truncated"):
        payload["truncated"] = True
        payload["maxPages"] = result.get("max_pages", DEFAULT_MAX_PAGES)
    return payload


def _shape_result_for_api(result: dict) -> dict:
    """Snake_case site result for CloneSiteResult / non-stream batch responses."""
    payload = _site_result_payload(result)
    shaped = {
        "hostname": payload["hostname"],
        "output_path": payload["outputPath"],
        "pages_visited": payload["pagesVisited"],
        "files_downloaded": payload["filesDownloaded"],
        "downloadable": payload.get("downloadable"),
        "truncated": payload.get("truncated", False),
    }
    if payload.get("finalHostname"):
        shaped["final_hostname"] = payload["finalHostname"]
    if payload.get("error"):
        shaped["error"] = payload["error"]
    if payload.get("percent") is not None:
        shaped["percent"] = payload["percent"]
    if payload.get("maxPages") is not None:
        shaped["max_pages"] = payload["maxPages"]
    if payload.get("elapsedSeconds") is not None:
        shaped["elapsed_seconds"] = payload["elapsedSeconds"]
    return shaped


def _batch_response_payload(
    *,
    parallel: bool,
    max_concurrent: int,
    results: list[dict],
    grouping: dict,
    total_elapsed_seconds: float | None = None,
) -> dict:
    total_pages = sum(r.get("pages_visited", 0) for r in results)
    total_files = sum(r.get("files_downloaded", 0) for r in results)
    payload = {
        "ok": True,
        "parallel": parallel,
        "maxConcurrent": max_concurrent,
        "domains": len(results),
        "results": [_site_result_payload(r) for r in results],
        "totalPagesVisited": total_pages,
        "totalFilesDownloaded": total_files,
        "grouping": {
            "inputUrlsAfterDedupe": grouping["input_urls_after_dedupe"],
            "distinctSiteGroups": grouping["distinct_site_groups"],
            "groups": [
                {
                    "siteKey": g["site_key"],
                    "urlCountInGroup": g["url_count_in_group"],
                    "seeds": g["seeds"],
                }
                for g in grouping["groups"]
            ],
            "multiProcess": grouping["multi_process"],
            "note": grouping["note"],
        },
    }
    if total_elapsed_seconds is not None:
        payload["totalElapsedSeconds"] = round(total_elapsed_seconds, 1)
    return payload


def _drain_progress_queue(
    progress_queue: stdlib_queue.Queue | object,
    *,
    completed_hosts: set[str] | None = None,
) -> Iterator[dict]:
    while True:
        try:
            event = progress_queue.get_nowait()
        except stdlib_queue.Empty:
            break
        if (
            completed_hosts is not None
            and event.get("type") == "site_progress"
            and event.get("hostname") in completed_hosts
        ):
            continue
        yield event


def _clone_single_domain_with_events(
    seeds: list[str],
    hostname: str,
    path_overrides: dict[str, str] | None,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> Iterator[dict]:
    progress_queue: stdlib_queue.Queue = stdlib_queue.Queue()
    result_box: dict[str, dict] = {}
    started = time.monotonic()

    def on_progress(pages: int, files: int, percent: int) -> None:
        progress_queue.put(
            {
                "type": "site_progress",
                "hostname": hostname,
                "pagesVisited": pages,
                "filesDownloaded": files,
                "percent": percent,
            }
        )

    def work() -> None:
        result = _run_clone_same_host(
            seeds,
            show_progress=False,
            path_overrides=path_overrides,
            on_progress=on_progress,
            max_pages=max_pages,
        )
        result["elapsed_seconds"] = round(time.monotonic() - started, 1)
        result_box["result"] = result

    yield {"type": "site_start", "hostname": hostname, "percent": 0}

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    while thread.is_alive() or not progress_queue.empty():
        yield from _drain_progress_queue(progress_queue)
        thread.join(timeout=0.2)

    yield from _drain_progress_queue(progress_queue)
    thread.join()

    result = result_box["result"]
    result.setdefault("requested_hostname", hostname)
    yield {
        "type": "site_complete",
        "hostname": hostname,
        "result": _site_result_payload(result),
    }


def run_clone_parallel_by_domain(
    urls: list[str],
    path_overrides: dict[str, str] | None = None,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> dict:
    """Group URLs by hostname and clone every domain in parallel."""
    if not urls:
        raise ValueError("urls must not be empty")
    os.makedirs(output_folder, exist_ok=True)
    seeds = [clean_url(u) for u in urls]
    seeds = list(dict.fromkeys(seeds))
    groups = _group_seeds_by_host(seeds)
    if not groups:
        raise ValueError("No valid URLs with a hostname")

    max_concurrent = len(groups)
    domain_seeds = [g[1] for g in groups]

    grouping = _batch_grouping_payload(seeds, groups)

    if len(domain_seeds) == 1:
        r = _run_clone_same_host(
            domain_seeds[0],
            show_progress=False,
            path_overrides=path_overrides,
            max_pages=max_pages,
        )
        shaped = _shape_result_for_api(r)
        total_p = shaped["pages_visited"]
        total_f = shaped["files_downloaded"]
        return {
            "parallel": False,
            "max_concurrent": 1,
            "domains": 1,
            "results": [shaped],
            "total_pages_visited": total_p,
            "total_files_downloaded": total_f,
            "grouping": grouping,
        }

    worker_args = [(seeds, path_overrides, max_pages) for seeds in domain_seeds]
    with ProcessPoolExecutor(max_workers=max_concurrent) as pool:
        results = list(pool.map(_worker_clone_domain, worker_args))

    shaped_results = [_shape_result_for_api(r) for r in results]
    total_pages = sum(r.get("pages_visited", 0) for r in shaped_results)
    total_files = sum(r.get("files_downloaded", 0) for r in shaped_results)
    return {
        "parallel": True,
        "max_concurrent": max_concurrent,
        "domains": len(shaped_results),
        "results": shaped_results,
        "total_pages_visited": total_pages,
        "total_files_downloaded": total_files,
        "grouping": grouping,
    }


def _cf_max_concurrent() -> int:
    """How many Cloudflare sites may clear/crawl at once (FlareSolverr/Camoufox)."""
    try:
        value = int(os.getenv("CLONE_CF_MAX_CONCURRENT", "2"))
    except ValueError:
        value = 2
    return max(1, min(4, value))


def _domain_needs_cf(seeds: list[str]) -> bool:
    """Quick probe — True if the first seed returns a real CF challenge."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    try:
        return _probe_needs_browser_crawl(session, seeds[0])
    finally:
        session.close()


def _run_sites_with_pool(
    sites: list[tuple[str, list[str]]],
    *,
    path_overrides: dict[str, str] | None,
    max_pages: int,
    max_workers: int,
    collect_complete,
) -> Iterator[dict]:
    """Run site clones in a thread pool and yield progress/complete events."""
    if not sites:
        return
    if len(sites) == 1:
        hostname, domain = sites[0]
        for event in _clone_single_domain_with_events(
            domain, hostname, path_overrides, max_pages
        ):
            yield event
            if event.get("type") == "site_complete":
                site = event["result"]
                folder_host = site.get("finalHostname") or site["hostname"]
                collect_complete(
                    {
                        "hostname": folder_host,
                        "requested_hostname": site["hostname"],
                        "output_path": site["outputPath"],
                        "pages_visited": site["pagesVisited"],
                        "files_downloaded": site["filesDownloaded"],
                        **({"error": site["error"]} if site.get("error") else {}),
                    }
                )
        return

    workers = max(1, min(max_workers, len(sites)))
    progress_queue: stdlib_queue.Queue = stdlib_queue.Queue()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(
                _worker_clone_domain_streaming,
                (
                    domain,
                    path_overrides,
                    progress_queue,
                    hostname,
                    max_pages,
                ),
            ): hostname
            for hostname, domain in sites
        }
        pending = set(futures.keys())
        completed_hosts: set[str] = set()

        while pending:
            yield from _drain_progress_queue(
                progress_queue, completed_hosts=completed_hosts
            )
            done, pending = wait(pending, timeout=0.1, return_when=FIRST_COMPLETED)
            for future in done:
                result = future.result()
                hostname = futures[future]
                result.setdefault("requested_hostname", hostname)
                completed_hosts.add(hostname)
                yield from _drain_progress_queue(
                    progress_queue, completed_hosts=completed_hosts
                )
                yield from _collect_site_complete_events(hostname, result, collect_complete)

        yield from _drain_progress_queue(
            progress_queue, completed_hosts=completed_hosts
        )


def _collect_site_complete_events(
    hostname: str,
    result: dict,
    collect_complete,
) -> Iterator[dict]:
    result = {
        **result,
        "requested_hostname": result.get("requested_hostname") or hostname,
    }
    collect_complete(result)
    yield {
        "type": "site_complete",
        "hostname": hostname,
        "result": _site_result_payload(result),
    }


def run_clone_parallel_by_domain_events(
    urls: list[str],
    path_overrides: dict[str, str] | None = None,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> Iterator[dict]:
    """Yield clone progress events per site, then a final batch payload.

    Normal sites run fully in parallel. Cloudflare-challenged sites run with a
    small concurrency limit (default 2) so clearance can overlap without
    overloading FlareSolverr/Camoufox.
    """
    if not urls:
        raise ValueError("urls must not be empty")
    os.makedirs(output_folder, exist_ok=True)
    seeds = [clean_url(u) for u in urls]
    seeds = list(dict.fromkeys(seeds))
    groups = _group_seeds_by_host(seeds)
    if not groups:
        raise ValueError("No valid URLs with a hostname")

    domain_seeds = [g[1] for g in groups]
    hostnames = [g[0] for g in groups]
    grouping = _batch_grouping_payload(seeds, groups)
    batch_started = time.monotonic()

    normal: list[tuple[str, list[str]]] = []
    cf_queued: list[tuple[str, list[str]]] = []
    for hostname, domain in zip(hostnames, domain_seeds):
        if _domain_needs_cf(domain):
            cf_queued.append((hostname, domain))
        else:
            normal.append((hostname, domain))

    cf_workers = _cf_max_concurrent()
    max_concurrent = max(len(normal) if normal else 0, min(cf_workers, len(cf_queued)) if cf_queued else 0, 1)

    yield {
        "type": "batch_start",
        "hostnames": hostnames,
        "total": len(hostnames),
        "maxConcurrent": max_concurrent,
        "cfQueued": [h for h, _ in cf_queued],
        "cfMaxConcurrent": cf_workers if cf_queued else 0,
    }

    results: list[dict] = []

    def collect_complete(result: dict) -> None:
        results.append(result)

    # 1) Normal sites in parallel.
    yield from _run_sites_with_pool(
        normal,
        path_overrides=path_overrides,
        max_pages=max_pages,
        max_workers=max(1, len(normal)),
        collect_complete=collect_complete,
    )

    # 2) CF sites with limited parallelism (no longer fully serial).
    if cf_queued:
        yield {
            "type": "cf_queue",
            "hostnames": [h for h, _ in cf_queued],
            "maxConcurrent": min(cf_workers, len(cf_queued)),
            "message": (
                f"Cloudflare sites: up to {min(cf_workers, len(cf_queued))} "
                "clearing/cloning at once"
            ),
        }
        yield from _run_sites_with_pool(
            cf_queued,
            path_overrides=path_overrides,
            max_pages=max_pages,
            max_workers=cf_workers,
            collect_complete=collect_complete,
        )

    yield {
        "type": "batch_complete",
        "data": _batch_response_payload(
            parallel=max_concurrent > 1,
            max_concurrent=max_concurrent,
            results=results,
            grouping=grouping,
            total_elapsed_seconds=time.monotonic() - batch_started,
        ),
    }


def run():
    result = run_clone("https://example.com/", show_progress=True)
    host = result.get("hostname", "site") if isinstance(result, dict) else "site"
    print("\nDONE ✔ Website cloned into:")
    print(f"{output_folder}/{host}")


def resolve_clone_output_dir(hostname: str) -> str:
    """Resolve a cloned site folder under ``CLONED_SITE_DIR`` (path traversal safe).

    Accepts either the final folder hostname or the original seed hostname after
    a cross-host redirect (via ``.redirect-*`` map).
    """
    key = site_key(hostname)
    if not key or ".." in key or "/" in key or "\\" in key:
        raise ValueError("Invalid hostname")

    root = os.path.realpath(output_folder)
    candidates = [key]
    redirected = _read_redirect_map(key)
    if redirected and redirected not in candidates:
        candidates.append(redirected)

    for candidate in candidates:
        if ".." in candidate or "/" in candidate or "\\" in candidate:
            continue
        target = os.path.realpath(os.path.join(output_folder, candidate))
        if not target.startswith(root + os.sep) and target != root:
            continue
        if os.path.isdir(target):
            return target

    raise FileNotFoundError(f"No clone found for {key}")


def build_clone_zip(hostnames: list[str]) -> tuple[bytes, str]:
    """Zip one or more cloned site folders. Returns (zip bytes, suggested filename)."""
    import io
    import re
    import zipfile

    if not hostnames:
        raise ValueError("hostnames must not be empty")

    dirs: list[tuple[str, str]] = []
    for hostname in hostnames:
        path = resolve_clone_output_dir(hostname)
        # Prefer the real folder name (final host after redirect).
        key = site_key(os.path.basename(path)) or site_key(hostname)
        dirs.append((key, path))

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for key, path in dirs:
            for root, _dirs, files in os.walk(path):
                for name in files:
                    full = os.path.join(root, name)
                    rel = os.path.relpath(full, path)
                    # Always nest under the hostname so AMP/site tools do not
                    # mistake asset folders (e.g. script/index.html) for sites.
                    arcname = os.path.join(key, rel)
                    archive.write(full, arcname)

    if len(dirs) == 1:
        safe = re.sub(r"[^\w.\-]", "_", dirs[0][0])
        filename = f"{safe}.zip"
    else:
        filename = "clone-batch.zip"

    return buffer.getvalue(), filename
