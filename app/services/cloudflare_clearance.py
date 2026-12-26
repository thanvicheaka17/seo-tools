"""Cloudflare clearance helpers for website clone."""

from __future__ import annotations

import asyncio
import logging
import os
import threading
import random
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import requests

logger = logging.getLogger(__name__)


class BrowserClosedError(Exception):
    """Raised when Camoufox/Playwright closes the page or browser mid-crawl."""


async def _safe_sleep(page, seconds: float) -> bool:
    """Sleep without page.wait_for_timeout (avoids errors on CF redirect)."""
    step = 0.5
    elapsed = 0.0
    while elapsed < seconds:
        try:
            if page.is_closed():
                return False
        except Exception:
            return False
        await asyncio.sleep(min(step, seconds - elapsed))
        elapsed += step
    try:
        return not page.is_closed()
    except Exception:
        return False


def _page_is_closed(page) -> bool:
    try:
        return page.is_closed()
    except Exception:
        return True

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
CF_BROWSER_TIMEOUT_MS = 90_000
CF_BROWSER_POLL_ATTEMPTS = 30
CF_BROWSER_PROCESS_TIMEOUT = 600


def _cf_wait_max_seconds() -> float:
    """Total seconds to wait for Cloudflare JS challenge (env: CLONE_CF_WAIT_SECONDS)."""
    return max(60.0, float(os.getenv("CLONE_CF_WAIT_SECONDS", "180")))


def _cf_settle_seconds() -> float:
    """Extra sleep after CF clears so redirects/content can finish."""
    return max(3.0, float(os.getenv("CLONE_CF_SETTLE_SECONDS", "8")))


def _sync_pause(seconds: float) -> None:
    """Blocking sleep for sync HTTP bypass paths (between retries)."""
    time.sleep(max(0.0, seconds))

CF_BROWSER_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-infobars",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
    "--disable-ipc-flooding-protection",
    "--disable-hang-monitor",
    "--disable-popup-blocking",
    "--disable-prompt-on-repost",
    "--disable-sync",
    "--metrics-recording-only",
    "--use-gl=swiftshader",
    "--window-size=1920,1080",
]

_CF_DOM_DETECT_JS = """() => {
    const title = (document.title || '').toLowerCase();
    const bodyText = document.body ? (document.body.innerText || '') : '';
    const titleIsCf =
        title.includes('just a moment') || title.includes('attention required');

    const interstitialSelectors = [
        '#challenge-form',
        'form[action*="/cdn-cgi/challenge-platform"]',
        '#cf-challenge-running',
        '#challenge-running',
        '#challenge-stage',
        '#cf-browser-verification',
        '#cf-bubbles',
        '#cf-spinner-throw',
        '.cf-wrapper'
    ];
    if (interstitialSelectors.some((selector) => document.querySelector(selector))) {
        return true;
    }

    if (titleIsCf) {
        return true;
    }

    const challengeWords =
        /checking your browser|verifying you are human|enable javascript and cookies|one more step|ddos protection by cloudflare|sorry, you have been blocked/i;
    if (!challengeWords.test(bodyText)) {
        return false;
    }

    const turnstileIframe = document.querySelector(
        'iframe[src*="challenges.cloudflare.com"]'
    );
    if (turnstileIframe) {
        return true;
    }

    const statusEl = document.querySelector('#cf-status, #challenge-status');
    if (statusEl) {
        return true;
    }

    return false;
}"""

# Only interstitial markers — NOT generic CDN strings like "challenge-platform"
# (those appear on normal Cloudflare-proxied pages and caused false positives).
_CF_STRICT_INDICATORS = (
    "cf-browser-verification",
    "cf-challenge-running",
    "__cf_chl_jschl_tk__",
    'id="challenge-form"',
    'id="challenge-running"',
    'id="cf-challenge-running"',
    "cdn-cgi/styles/challenges.css",
    "sorry, you have been blocked",
    "why have i been blocked",
)
_CF_CHALLENGE_TEXT = (
    "checking your browser",
    "verifying you are human",
    "just a moment",
    "enable javascript and cookies to continue",
)

_STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
window.chrome = window.chrome || { runtime: {} };
Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
Object.defineProperty(navigator, 'plugins', {
  get: () => [1, 2, 3, 4, 5],
});
"""


def html_looks_like_cloudflare_challenge(html: str) -> bool:
    text = (html or "")[:30000].lower()
    has_strict = any(indicator in text for indicator in _CF_STRICT_INDICATORS)
    has_text = any(phrase in text for phrase in _CF_CHALLENGE_TEXT)
    if has_strict and has_text:
        return True
    if "<title>just a moment" in text or "<title>attention required" in text:
        return True
    return False


def is_cloudflare_challenge(response: requests.Response) -> bool:
    """True only for real Cloudflare interstitials — not normal CF-CDN pages."""
    if response.headers.get("cf-mitigated", "").lower() == "challenge":
        return True

    headers_l = {k.lower(): v for k, v in response.headers.items()}
    content_type = headers_l.get("content-type", "").lower()
    text = ""
    if not content_type or "text/html" in content_type or "text/plain" in content_type:
        try:
            text = response.text[:30000]
        except Exception:
            text = ""

    if html_looks_like_cloudflare_challenge(text):
        return True

    # Hard WAF block page (403/503) with explicit Cloudflare block copy.
    server = headers_l.get("server", "").lower()
    has_cf = "cf-ray" in headers_l or "cloudflare" in server
    if has_cf and response.status_code in (403, 503):
        low = text.lower()
        if (
            "sorry, you have been blocked" in low
            or "why have i been blocked" in low
            or "attention required" in low
        ):
            return True

    return False


def apply_browser_cookies(session: requests.Session, cookies: list[dict]) -> None:
    for cookie in cookies:
        name = cookie.get("name")
        value = cookie.get("value")
        if not name:
            continue
        session.cookies.set(
            name,
            value or "",
            domain=cookie.get("domain") or None,
            path=cookie.get("path") or "/",
        )


def try_cloudscraper_bypass(url: str, session: requests.Session) -> bool:
    """Try CloudScraper (TLS/browser impersonation) before launching Camoufox."""
    try:
        import cloudscraper
    except ImportError:
        return False

    scraper = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "desktop": True},
        delay=10,
    )
    try:
        res = scraper.get(url, timeout=90, allow_redirects=True)
    except Exception as exc:
        logger.info("CloudScraper failed for %s: %s", url, exc)
        return False

    if res.status_code != 200:
        return False
    if is_cloudflare_challenge(res) or html_looks_like_cloudflare_challenge(res.text):
        return False

    for cookie in scraper.cookies:
        session.cookies.set(
            cookie.name,
            cookie.value or "",
            domain=cookie.domain or None,
            path=cookie.path or "/",
        )
    ua = scraper.headers.get("User-Agent") or USER_AGENT
    session.headers["User-Agent"] = ua
    logger.info("CloudScraper bypassed CF for %s", url)
    return True


def try_curl_cffi_bypass(url: str, session: requests.Session) -> bool:
    """Try curl_cffi Chrome TLS impersonation (often works when CloudScraper fails)."""
    try:
        from curl_cffi import requests as curl_requests
    except ImportError:
        return False

    for impersonate in ("chrome131", "chrome124", "chrome120", "firefox133"):
        if impersonate != "chrome131":
            _sync_pause(random.uniform(2, 5))
        try:
            res = curl_requests.get(
                url,
                impersonate=impersonate,
                timeout=90,
                allow_redirects=True,
            )
        except Exception as exc:
            logger.debug("curl_cffi %s failed for %s: %s", impersonate, url, exc)
            continue

        if res.status_code != 200:
            continue
        text = res.text or ""
        if is_cloudflare_challenge(res) or html_looks_like_cloudflare_challenge(text):
            continue

        session.cookies.update(res.cookies)
        session.headers["User-Agent"] = USER_AGENT
        logger.info("curl_cffi (%s) bypassed CF for %s", impersonate, url)
        return True

    return False


def fetch_with_browser_tls(url: str, session: requests.Session, timeout: float = 30):
    """Re-fetch ``url`` with a Chrome TLS fingerprint, reusing the session's
    cookies (e.g. ``cf_clearance`` from FlareSolverr) and User-Agent.

    Cloudflare ties clearance cookies to the browser fingerprint, so plain
    ``requests`` is often still challenged on assets. Returns the response
    when it is a clean 200, else None.
    """
    try:
        from curl_cffi import requests as curl_requests
    except ImportError:
        return None
    cookies = {c.name: c.value for c in session.cookies}
    headers = {"User-Agent": session.headers.get("User-Agent") or USER_AGENT}
    try:
        res = curl_requests.get(
            url,
            headers=headers,
            cookies=cookies,
            impersonate="chrome",
            timeout=timeout,
            allow_redirects=True,
        )
    except Exception as exc:
        logger.debug("curl_cffi asset fetch failed for %s: %s", url, exc)
        return None
    if res.status_code != 200 or is_cloudflare_challenge(res):
        return None
    return res


def _flaresolverr_api_url() -> str | None:
    base = (os.getenv("CLONE_FLARESOLVERR_URL") or "").strip().rstrip("/")
    if not base:
        return None
    return base if base.endswith("/v1") else f"{base}/v1"


def flaresolverr_is_available() -> bool:
    return _flaresolverr_api_url() is not None


def _flaresolverr_proxy_payload() -> dict | None:
    """FlareSolverr proxy object for sessions.create (supports auth)."""
    proxy = _proxy_settings()
    if not proxy:
        return None
    server = (proxy.get("server") or "").strip()
    if not server:
        return None
    payload: dict = {"url": server}
    user = (proxy.get("username") or "").strip()
    if user:
        payload["username"] = user
        payload["password"] = proxy.get("password") or ""
    return payload


def apply_flaresolverr_solution(
    solution: dict, session: requests.Session
) -> None:
    """Apply FlareSolverr cookies + User-Agent (must match per official docs)."""
    for cookie in solution.get("cookies") or []:
        name = cookie.get("name")
        if not name:
            continue
        session.cookies.set(
            name,
            cookie.get("value") or "",
            domain=cookie.get("domain") or None,
            path=cookie.get("path") or "/",
        )
    ua = solution.get("userAgent")
    if ua:
        session.headers["User-Agent"] = ua


class FlareSolverrClient:
    """Thin client for https://github.com/FlareSolverr/FlareSolverr API."""

    def __init__(self) -> None:
        self.api_url = _flaresolverr_api_url()
        self.session_id: str | None = None
        # One browser tab per session: serialize asset fetches from worker threads.
        self._asset_lock = threading.Lock()

    def fetch_text_asset(self, url: str) -> str | None:
        """Fetch a CSS/JS file through the cleared browser session.

        Chrome shows text files wrapped in ``<pre>``; FlareSolverr returns that
        DOM, so the file's text is pulled back out of it.
        """
        if not self.session_id:
            return None
        body = {
            "cmd": "request.get",
            "url": url,
            "session": self.session_id,
            "maxTimeout": 60000,
            "disableMedia": True,
        }
        with self._asset_lock:
            try:
                payload = self._post(body)
            except Exception as exc:
                logger.debug("FlareSolverr asset fetch failed for %s: %s", url, exc)
                return None
        if payload.get("status") != "ok":
            return None
        solution = payload.get("solution") or {}
        status = solution.get("status")
        if status and int(status) != 200:
            return None
        raw = solution.get("response") or ""
        if not raw or html_looks_like_cloudflare_challenge(raw):
            return None
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(raw, "html.parser")
        pre = soup.find("pre")
        if pre is not None and soup.body is not None and len(soup.body.find_all(True)) <= 2:
            return pre.get_text()
        # Not a browser-wrapped text file (e.g. an HTML error page).
        return None

    def available(self) -> bool:
        return bool(self.api_url)

    def _post(self, body: dict) -> dict:
        if not self.api_url:
            return {"status": "error", "message": "FlareSolverr URL not configured"}
        http_timeout = int(_cf_wait_max_seconds()) + 90
        res = requests.post(self.api_url, json=body, timeout=http_timeout)
        return res.json()

    def create_session(self, *, use_proxy: bool = True) -> bool:
        body: dict = {"cmd": "sessions.create"}
        if use_proxy:
            proxy = _flaresolverr_proxy_payload()
            if proxy:
                body["proxy"] = proxy
        payload = self._post(body)
        if payload.get("status") != "ok":
            logger.warning(
                "FlareSolverr sessions.create failed: %s",
                payload.get("message") or payload,
            )
            return False
        self.session_id = payload.get("session")
        if self.session_id:
            logger.info("FlareSolverr session created: %s", self.session_id[:8])
        return bool(self.session_id)

    def destroy_session(self) -> None:
        if not self.session_id:
            return
        try:
            self._post({"cmd": "sessions.destroy", "session": self.session_id})
        except Exception as exc:
            logger.debug("FlareSolverr sessions.destroy: %s", exc)
        self.session_id = None

    def fetch(self, url: str, *, use_proxy: bool = True) -> dict:
        """request.get — returns {ok, html, url, error, message}."""
        body: dict = {
            "cmd": "request.get",
            "url": url,
            "maxTimeout": int(_cf_wait_max_seconds() * 1000),
            "waitInSeconds": int(_cf_settle_seconds()),
            "disableMedia": os.getenv("CLONE_FLARESOLVERR_DISABLE_MEDIA", "1")
            .strip()
            .lower()
            in ("1", "true", "yes"),
        }
        if self.session_id:
            body["session"] = self.session_id
        elif use_proxy:
            proxy = _flaresolverr_proxy_payload()
            if proxy:
                body["proxy"] = proxy

        try:
            payload = self._post(body)
        except Exception as exc:
            return {"ok": False, "error": "request_failed", "message": str(exc)}

        if payload.get("status") != "ok":
            return {
                "ok": False,
                "error": "flaresolverr_error",
                "message": payload.get("message") or str(payload),
            }

        solution = payload.get("solution") or {}
        html = solution.get("response") or ""
        if not html or html_looks_like_cloudflare_challenge(html):
            return {
                "ok": False,
                "error": "challenge_uncleared",
                "message": payload.get("message") or "CF page returned",
            }

        return {
            "ok": True,
            "html": html,
            "url": solution.get("url") or url,
            "solution": solution,
        }


def try_flaresolverr_bypass(url: str, session: requests.Session) -> bool:
    """One-shot FlareSolverr request.get (seeds cookies into requests session).

    Only returns True when the *requested* host is actually fetchable without a
    CF interstitial. Cross-host landings after clearance are not a valid HTTP
    cookie bypass for the original seed (the full FlareSolverr crawl handles
    redirect re-home instead).
    """
    if not flaresolverr_is_available():
        return False

    from urllib.parse import urlparse as _urlparse

    client = FlareSolverrClient()
    retries = max(1, int(os.getenv("CLONE_FLARESOLVERR_RETRIES", "3")))
    # Prefer proxy when enabled; always fall back to direct on failure.
    modes = (True, False) if _flaresolverr_proxy_payload() else (False,)
    requested_key = (_urlparse(url).hostname or "").lower().removeprefix("www.")

    for use_proxy in modes:
        for attempt in range(retries):
            if attempt > 0:
                pause = min(30.0, 8.0 * attempt)
                logger.info(
                    "FlareSolverr retry %s/%s for %s (proxy=%s, sleep %.0fs)",
                    attempt + 1,
                    retries,
                    url,
                    use_proxy,
                    pause,
                )
                _sync_pause(pause)

            result = client.fetch(url, use_proxy=use_proxy)
            if not result.get("ok"):
                logger.info(
                    "FlareSolverr failed for %s (proxy=%s): %s",
                    url,
                    use_proxy,
                    result.get("message") or result.get("error"),
                )
                continue

            final = result.get("url") or url
            final_key = (_urlparse(final).hostname or "").lower().removeprefix("www.")
            if requested_key and final_key and final_key != requested_key:
                logger.info(
                    "FlareSolverr cleared CF but redirected %s → %s "
                    "(not an HTTP cookie bypass for the seed)",
                    url,
                    final,
                )
                # Do not claim bypass success; full crawl will re-home.
                continue

            apply_flaresolverr_solution(result.get("solution") or {}, session)
            try:
                probe = session.get(url, timeout=30, allow_redirects=True)
            except Exception as exc:
                logger.info("Post-FlareSolverr session GET failed for %s: %s", url, exc)
                continue
            if probe.status_code != 200 or is_cloudflare_challenge(probe):
                logger.info(
                    "FlareSolverr cookies did not clear HTTP access for %s", url
                )
                continue

            logger.info("FlareSolverr bypassed CF for %s (proxy=%s)", url, use_proxy)
            return True

    return False


def try_http_cf_bypass(url: str, session: requests.Session) -> bool:
    """Try lightweight HTTP bypasses (curl_cffi / cloudscraper) before browser crawl.

    FlareSolverr is intentionally omitted here — the clone CF path runs a full
    FlareSolverr crawl separately so cross-host post-challenge redirects can
    re-home correctly instead of looking like a cookie bypass.
    """
    ordered = (try_curl_cffi_bypass, try_cloudscraper_bypass)

    for idx, bypass in enumerate(ordered):
        if idx > 0:
            _sync_pause(random.uniform(2, 5))
        if bypass(url, session):
            return True
    return False


def _proxy_settings() -> dict | None:
    """Only used when CLONE_USE_PROXY=1 (opt-in). Default: direct connection."""
    if os.getenv("CLONE_USE_PROXY", "").strip().lower() not in ("1", "true", "yes"):
        return None

    server = (os.getenv("CLONE_PROXY_SERVER") or "").strip()
    if not server:
        host = (os.getenv("PROXY_HOST") or "").strip()
        port = (os.getenv("PROXY_PORT") or "").strip()
        if host and port:
            server = f"http://{host}:{port}"
    if not server:
        return None

    cfg: dict = {"server": server}
    user = (
        os.getenv("CLONE_PROXY_USERNAME") or os.getenv("PROXY_USERNAME") or ""
    ).strip()
    password = (
        os.getenv("CLONE_PROXY_PASSWORD") or os.getenv("PROXY_PASSWORD") or ""
    ).strip()
    if user:
        cfg["username"] = user
    if password:
        cfg["password"] = password
    return cfg


def _classify_cf_failure(title: str, html_preview: str) -> str:
    blob = f"{title}\n{html_preview}".lower()
    if (
        "sorry, you have been blocked" in blob
        or "why have i been blocked" in blob
        or "attention required" in blob
        or "access denied" in blob
    ):
        return "hard_block"
    return "challenge_uncleared"


def _ensure_xvfb() -> subprocess.Popen | None:
    if os.environ.get("DISPLAY"):
        return None
    try:
        proc = subprocess.Popen(
            [
                "Xvfb",
                ":99",
                "-screen",
                "0",
                "1920x1080x24",
                "-ac",
                "+extension",
                "RANDR",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.environ["DISPLAY"] = ":99"
        time.sleep(0.6)
        if proc.poll() is not None:
            os.environ.pop("DISPLAY", None)
            return None
        return proc
    except Exception as exc:
        logger.info("Xvfb unavailable (%s); using headless Camoufox", exc)
        return None


async def _page_has_cloudflare_challenge(page) -> bool:
    if _page_is_closed(page):
        raise BrowserClosedError("page closed during CF detection")
    try:
        return bool(await page.evaluate(_CF_DOM_DETECT_JS))
    except BrowserClosedError:
        raise
    except Exception:
        if _page_is_closed(page):
            raise BrowserClosedError("page closed during CF detection")
        try:
            return html_looks_like_cloudflare_challenge(await page.content())
        except BrowserClosedError:
            raise
        except Exception:
            return False


async def _page_body_length(page) -> int:
    try:
        return int(
            await page.evaluate(
                "() => document.body ? (document.body.innerText || '').length : 0"
            )
        )
    except Exception:
        return 0


async def _settle_after_clearance(page, context) -> bool:
    """Wait for redirect/content after CF cookie — mirrors temp.py post-challenge delay."""
    settle = _cf_settle_seconds()
    if not await _safe_sleep(page, random.uniform(settle * 0.75, settle * 1.25)):
        return False

    title = ""
    try:
        title = (await page.title() or "").lower()
    except Exception:
        pass

    body_len = await _page_body_length(page)
    if body_len >= 200 and "just a moment" not in title:
        return True

    try:
        names = {c.get("name") for c in await context.cookies()}
    except Exception:
        names = set()

    if "cf_clearance" in names and body_len >= 100:
        if not await _safe_sleep(page, random.uniform(3, 6)):
            return False
        return await _page_looks_cleared(page, context)

    return await _page_looks_cleared(page, context)


async def _page_looks_cleared(page, context) -> bool:
    """True only when the challenge interstitial is gone and real content exists."""
    if _page_is_closed(page):
        return False
    try:
        title = (await page.title() or "").lower()
    except Exception:
        if _page_is_closed(page):
            return False
        title = ""

    # Never treat the CF interstitial itself as cleared — even with cf_clearance.
    if "just a moment" in title or "attention required" in title:
        return False

    try:
        html = await page.content()
    except Exception:
        html = ""
    if html_looks_like_cloudflare_challenge(html):
        return False

    try:
        still_challenged = await _page_has_cloudflare_challenge(page)
    except BrowserClosedError:
        return False

    if still_challenged:
        return False

    body_len = await _page_body_length(page)
    return body_len >= 100


async def _human_like_during_cf(page) -> None:
    """Mouse/scroll activity while Cloudflare JS challenge runs."""
    if _page_is_closed(page):
        return
    try:
        for _ in range(random.randint(2, 4)):
            if _page_is_closed(page):
                return
            await page.mouse.move(
                random.randint(120, 900),
                random.randint(120, 650),
            )
            await asyncio.sleep(random.uniform(0.4, 1.0))
        scroll = random.randint(250, 600)
        await page.evaluate(f"() => window.scrollBy(0, {scroll})")
        await asyncio.sleep(random.uniform(1.0, 2.0))
        await page.evaluate(f"() => window.scrollBy(0, -{scroll // 3})")
    except Exception:
        pass


async def _try_click_turnstile(page) -> None:
    try:
        box = await page.evaluate("""() => {
            const iframe = document.querySelector(
                'iframe[src*="challenges.cloudflare.com"], iframe[src*="turnstile"]'
            );
            if (!iframe) return null;
            const r = iframe.getBoundingClientRect();
            return {x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, h: r.height};
        }""")
        if box and box.get("w", 0) > 10:
            await page.mouse.click(box["x"], box["y"])
            await asyncio.sleep(random.uniform(0.8, 1.5))
            return
    except Exception:
        pass

    try:
        for frame in page.frames:
            url = frame.url or ""
            if "challenges.cloudflare.com" not in url and "turnstile" not in url:
                continue
            for sel in ("input[type=checkbox]", "[role=checkbox]", "body"):
                try:
                    loc = frame.locator(sel)
                    if await loc.count() > 0:
                        await loc.first.click(timeout=2000, force=True)
                        await asyncio.sleep(random.uniform(0.8, 1.5))
                        return
                except Exception:
                    continue
    except Exception:
        pass

    try:
        widget = page.locator(
            ".cf-turnstile, iframe[src*='challenges.cloudflare.com']"
        )
        if await widget.count() > 0:
            box = await widget.first.bounding_box()
            if box:
                await page.mouse.click(
                    box["x"] + min(30, box["width"] / 2),
                    box["y"] + box["height"] / 2,
                )
                await asyncio.sleep(random.uniform(0.8, 1.5))
    except Exception:
        pass


async def _wait_for_cloudflare_clearance(page, context) -> bool:
    """Wait until the 'Just a moment...' interstitial is gone (async sleep polling)."""
    initial = random.uniform(3, 6)
    if not await _safe_sleep(page, initial):
        raise BrowserClosedError("browser closed before CF wait")

    if await _page_looks_cleared(page, context):
        return await _settle_after_clearance(page, context)

    original_url = page.url
    navigated = {"value": False}
    deadline = time.monotonic() + _cf_wait_max_seconds()
    title_timeout_ms = int(min(120, _cf_wait_max_seconds()) * 1000)

    def _on_nav(frame) -> None:
        try:
            if frame == page.main_frame and page.url != original_url:
                navigated["value"] = True
        except Exception:
            pass

    try:
        page.on("framenavigated", _on_nav)
    except Exception:
        pass

    try:
        await page.wait_for_function(
            """() => {
                const t = (document.title || '').toLowerCase();
                return !t.includes('just a moment') && !t.includes('attention required');
            }""",
            timeout=title_timeout_ms,
        )
        if await _settle_after_clearance(page, context):
            try:
                page.remove_listener("framenavigated", _on_nav)
            except Exception:
                pass
            return True
    except BrowserClosedError:
        raise
    except Exception:
        if _page_is_closed(page):
            raise BrowserClosedError("browser closed during CF title wait")

    wait_attempt = 0
    while time.monotonic() < deadline:
        delay = random.uniform(4, 9)
        if not await _safe_sleep(page, delay):
            raise BrowserClosedError("browser closed during CF poll")

        if navigated["value"]:
            navigated["value"] = False
            if await _settle_after_clearance(page, context):
                try:
                    page.remove_listener("framenavigated", _on_nav)
                except Exception:
                    pass
                return True

        try:
            names = {c.get("name") for c in await context.cookies()}
            if "cf_clearance" in names:
                if await _settle_after_clearance(page, context):
                    try:
                        page.remove_listener("framenavigated", _on_nav)
                    except Exception:
                        pass
                    return True
        except BrowserClosedError:
            raise
        except Exception:
            pass

        if await _page_looks_cleared(page, context):
            if await _settle_after_clearance(page, context):
                try:
                    page.remove_listener("framenavigated", _on_nav)
                except Exception:
                    pass
                return True

        if wait_attempt % 2 == 0:
            await _human_like_during_cf(page)
        if wait_attempt % 3 == 1:
            await _try_click_turnstile(page)

        wait_attempt += 1

    try:
        page.remove_listener("framenavigated", _on_nav)
    except Exception:
        pass

    try:
        names = {c.get("name") for c in await context.cookies()}
        if "cf_clearance" in names:
            if await _settle_after_clearance(page, context):
                body_len = await _page_body_length(page)
                if body_len >= 150:
                    logger.info("CF soft-pass via cf_clearance cookie (body=%s)", body_len)
                    return True
    except Exception:
        pass

    return await _page_looks_cleared(page, context)


async def _finish_page_fetch(page, context, *, engine: str) -> dict:
    try:
        cleared = await _wait_for_cloudflare_clearance(page, context)
    except BrowserClosedError as exc:
        return {
            "ok": False,
            "error": "browser_closed",
            "engine": engine,
            "title": "",
            "html_preview": str(exc),
        }

    if not cleared:
        try:
            preview = (await page.content())[:800]
            title = await page.title()
        except Exception:
            preview, title = "", ""
        return {
            "ok": False,
            "error": _classify_cf_failure(title, preview),
            "engine": engine,
            "title": title,
            "html_preview": preview,
        }

    try:
        await page.wait_for_load_state("networkidle", timeout=15_000)
    except Exception:
        pass

    if not await _safe_sleep(page, _cf_settle_seconds()):
        return {
            "ok": False,
            "error": "browser_closed",
            "engine": engine,
            "title": "",
            "html_preview": "browser closed before final CF check",
        }
    if not await _page_looks_cleared(page, context):
        try:
            preview = (await page.content())[:800]
            title = await page.title()
        except Exception:
            preview, title = "", ""
        return {
            "ok": False,
            "error": _classify_cf_failure(title, preview),
            "engine": engine,
            "title": title,
            "html_preview": preview,
        }

    html = await page.content()
    if html_looks_like_cloudflare_challenge(html):
        try:
            title = await page.title()
        except Exception:
            title = ""
        return {
            "ok": False,
            "error": _classify_cf_failure(title, html[:800]),
            "engine": engine,
            "title": title,
            "html_preview": html[:800],
        }

    try:
        ua = await page.evaluate("() => navigator.userAgent") or USER_AGENT
    except Exception:
        ua = USER_AGENT

    return {
        "ok": True,
        "url": page.url,
        "html": html,
        "cookies": await context.cookies(),
        "user_agent": ua,
        "engine": engine,
    }


def _camoufox_launch_kwargs(*, user_data_dir: str | None = None) -> dict:
    """Camoufox settings tuned for Cloudflare in Docker (headed + geoip)."""
    kwargs: dict = {
        "headless": False,
        "humanize": True,
        "geoip": True,
        "window": (1920, 1080),
        "os": "windows",
        "timeout": CF_BROWSER_TIMEOUT_MS,
        "enable_cache": True,
    }
    if user_data_dir:
        kwargs["persistent_context"] = True
        kwargs["user_data_dir"] = user_data_dir
    proxy = _proxy_settings()
    if proxy:
        kwargs["proxy"] = proxy
    return kwargs


async def _fetch_with_camoufox_async(url: str) -> dict | None:
    try:
        from camoufox.async_api import AsyncCamoufox
    except Exception:
        return None

    os.environ.setdefault("MOZ_DISABLE_CONTENT_SANDBOX", "1")
    os.environ.setdefault("MOZ_DISABLE_GMP_SANDBOX", "1")
    os.environ.pop("MOZ_HEADLESS", None)

    xvfb = _ensure_xvfb()
    attempts: list[dict | None] = []

    try:
        for use_proxy in ((True, False) if _proxy_settings() else (False,)):
            try:
                cfg = _camoufox_launch_kwargs()
                if not use_proxy:
                    cfg.pop("proxy", None)
                async with AsyncCamoufox(**cfg) as browser:
                    page = await browser.new_page()
                    await page.set_extra_http_headers(
                        {"Accept-Language": "en-US,en;q=0.9"}
                    )
                    await page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=CF_BROWSER_TIMEOUT_MS,
                    )
                    await asyncio.sleep(3)
                    result = await _finish_page_fetch(
                        page, page.context, engine="camoufox"
                    )
                    if result.get("ok") or result.get("error") in (
                        "challenge_uncleared",
                        "hard_block",
                        "browser_closed",
                    ):
                        return result
                    attempts.append(result)
            except Exception as exc:
                logger.warning(
                    "Camoufox CF fetch failed (proxy=%s): %s", use_proxy, exc
                )
                attempts.append(
                    {
                        "ok": False,
                        "error": f"{type(exc).__name__}:{exc}",
                        "engine": "camoufox",
                    }
                )
                if not use_proxy or not _proxy_settings():
                    break
        return attempts[-1] if attempts else None
    finally:
        if xvfb is not None:
            try:
                xvfb.terminate()
                xvfb.wait(timeout=3)
            except Exception:
                try:
                    xvfb.kill()
                except Exception:
                    pass
            if os.environ.get("DISPLAY") == ":99":
                os.environ.pop("DISPLAY", None)


async def _fetch_with_playwright_async(url: str) -> dict:
    try:
        from playwright.async_api import async_playwright
    except Exception as exc:
        return {"ok": False, "error": f"import:{exc}", "engine": "playwright"}

    proxy = _proxy_settings()
    last: dict = {"ok": False, "error": "playwright_failed", "engine": "playwright"}

    for use_proxy in ((True, False) if proxy else (False,)):
        try:
            async with async_playwright() as p:
                launch_kwargs: dict = {"headless": True, "args": CF_BROWSER_ARGS}
                if use_proxy and proxy:
                    launch_kwargs["proxy"] = proxy
                browser = await p.chromium.launch(**launch_kwargs)
                try:
                    context = await browser.new_context(
                        user_agent=USER_AGENT,
                        locale="en-US",
                        viewport={"width": 1920, "height": 1080},
                        java_script_enabled=True,
                        ignore_https_errors=True,
                    )
                    await context.add_init_script(_STEALTH_INIT_SCRIPT)
                    page = await context.new_page()
                    await page.set_extra_http_headers(
                        {
                            "Accept-Language": "en-US,en;q=0.9",
                            "Upgrade-Insecure-Requests": "1",
                        }
                    )
                    await page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=CF_BROWSER_TIMEOUT_MS,
                    )
                    await asyncio.sleep(2)
                    result = await _finish_page_fetch(
                        page, context, engine="playwright"
                    )
                    if result.get("ok") or result.get("error") in (
                        "challenge_uncleared",
                        "hard_block",
                    ):
                        return result
                    last = result
                finally:
                    await browser.close()
        except Exception as exc:
            logger.warning("Playwright CF fetch failed (proxy=%s): %s", use_proxy, exc)
            last = {
                "ok": False,
                "error": f"{type(exc).__name__}:{exc}",
                "engine": "playwright",
            }
            if not use_proxy or not proxy:
                break
    return last


async def _browser_fetch_async(url: str) -> dict:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return {"ok": False, "error": "invalid_url"}

    camoufox_result = await _fetch_with_camoufox_async(url)
    if camoufox_result and camoufox_result.get("ok"):
        return camoufox_result

    playwright_result = await _fetch_with_playwright_async(url)
    if playwright_result.get("ok"):
        return playwright_result

    for result in (camoufox_result, playwright_result):
        if result and result.get("error") in ("challenge_uncleared", "hard_block"):
            return result

    return playwright_result or camoufox_result or {
        "ok": False,
        "error": "browser_unavailable",
    }


def browser_fetch_worker(url: str) -> dict:
    """Run async browser engines in an isolated event loop (thread-safe)."""
    return asyncio.run(_browser_fetch_async(url))


async def _open_camoufox():
    """Shared Camoufox launch (headed Xvfb + geoip fingerprint matching)."""
    from camoufox.async_api import AsyncCamoufox

    os.environ.setdefault("MOZ_DISABLE_CONTENT_SANDBOX", "1")
    os.environ.setdefault("MOZ_DISABLE_GMP_SANDBOX", "1")
    os.environ.pop("MOZ_HEADLESS", None)

    xvfb = _ensure_xvfb()
    user_data_dir = tempfile.mkdtemp(prefix="camoufox-clone-")
    display = os.environ.get("DISPLAY")
    if display:
        logger.info("Camoufox headed mode on DISPLAY=%s, geoip=True", display)
    else:
        logger.warning("Camoufox has no DISPLAY — Cloudflare may block headless")

    cm = AsyncCamoufox(**_camoufox_launch_kwargs(user_data_dir=user_data_dir))
    handle = await cm.__aenter__()
    context = handle
    page = await context.new_page()
    await page.set_extra_http_headers({"Accept-Language": "en-US,en;q=0.9"})
    return xvfb, cm, context, page, user_data_dir


async def _close_camoufox(xvfb, cm, user_data_dir: str | None = None) -> None:
    try:
        await cm.__aexit__(None, None, None)
    except Exception:
        pass
    if user_data_dir:
        shutil.rmtree(user_data_dir, ignore_errors=True)
    if xvfb is not None:
        try:
            xvfb.terminate()
            xvfb.wait(timeout=3)
        except Exception:
            try:
                xvfb.kill()
            except Exception:
                pass
        if os.environ.get("DISPLAY") == ":99":
            os.environ.pop("DISPLAY", None)


async def browser_load_page(page, context, url: str) -> dict:
    """Navigate and wait for Cloudflare clearance; return HTML or error dict."""
    try:
        await page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=CF_BROWSER_TIMEOUT_MS,
        )
        await asyncio.sleep(random.uniform(5, 8))
    except Exception as exc:
        return {
            "ok": False,
            "error": f"{type(exc).__name__}:{exc}",
            "engine": "camoufox",
        }

    try:
        cleared = await _wait_for_cloudflare_clearance(page, context)
    except BrowserClosedError as exc:
        return {
            "ok": False,
            "error": "browser_closed",
            "detail": f"camoufox:browser_closed:{exc}",
            "engine": "camoufox",
        }

    if not cleared:
        try:
            preview = (await page.content())[:800]
            title = await page.title()
        except Exception:
            preview, title = "", ""
        err = _classify_cf_failure(title, preview)
        detail = f"camoufox:{err}"
        if title:
            detail = f"{detail}:{title[:60]}"
        return {
            "ok": False,
            "error": err,
            "detail": detail,
            "title": title,
            "engine": "camoufox",
        }

    try:
        await page.wait_for_load_state("networkidle", timeout=15_000)
    except Exception:
        pass

    return {
        "ok": True,
        "url": page.url,
        "html": await page.content(),
        "engine": "camoufox",
    }


async def browser_fetch_bytes(context, url: str, timeout_ms: int = 8000) -> bytes | None:
    """Download asset bytes using the browser session (same cookies/fingerprint)."""
    try:
        resp = await context.request.get(url, timeout=timeout_ms)
        if resp.ok:
            return await resp.body()
    except Exception:
        pass
    return None


def fetch_page_with_browser(
    url: str, session: requests.Session
) -> tuple[str, str] | None:
    """Load URL in a real browser, clear CF when possible, sync cookies to session.

    Always runs in a fresh thread + ``asyncio.run`` so FastAPI's event loop
    never conflicts with Playwright/Camoufox.
    """
    result: dict | None = None
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            result = pool.submit(browser_fetch_worker, url).result(
                timeout=CF_BROWSER_PROCESS_TIMEOUT
            )
    except Exception as exc:
        logger.warning("CF browser thread failed: %s", exc)
        setattr(session, "_cf_last_error", f"process:{type(exc).__name__}")
        return None

    if not result or not result.get("ok"):
        err = (result or {}).get("error") or "unknown"
        engine = (result or {}).get("engine") or "?"
        title = (result or {}).get("title") or ""
        detail = f"{engine}:{err}"
        if title:
            detail = f"{detail}:{title[:60]}"
        setattr(session, "_cf_last_error", detail)
        return None

    apply_browser_cookies(session, result.get("cookies") or [])
    ua = result.get("user_agent") or USER_AGENT
    session.headers["User-Agent"] = ua
    setattr(session, "_cf_last_error", None)
    return result["url"], result["html"]
