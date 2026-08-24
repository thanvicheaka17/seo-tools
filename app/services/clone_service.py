import os
import queue as stdlib_queue
import threading
import time
import warnings
from collections import OrderedDict, deque
from collections.abc import Callable, Iterator
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, ThreadPoolExecutor, wait

import requests
from urllib.parse import urljoin, urlparse, urldefrag
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from tqdm import tqdm

from app.config import CLONED_SITE_DIR

DEFAULT_MAX_PAGES = 50
ASSET_DOWNLOAD_WORKERS = 10
PAGE_REQUEST_TIMEOUT = 12
ASSET_REQUEST_TIMEOUT = 8
USER_AGENT = "Mozilla/5.0 (compatible; SEOToolsClone/1.0)"

# ---------------- CONFIG ----------------
output_folder = str(CLONED_SITE_DIR)

# Per-crawl state (thread-local so parallel clone streams do not clobber each other).
_tls = threading.local()


class _CrawlContext:
    __slots__ = (
        "base_domain",
        "visited_pages",
        "downloaded_files",
        "queue",
        "max_pages",
        "progress",
        "dl_lock",
        "http_session",
        "on_progress",
        "pages_finished",
        "in_page",
        "current_page_assets_total",
        "current_page_assets_done",
        "_last_progress_key",
        "_last_progress_at",
        "_peak_percent",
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
        self.visited_pages: set[str] = set()
        self.downloaded_files: set[str] = set()
        self.queue: deque[str] = deque(seeds)
        self.max_pages = max_pages
        self.progress = None
        self.dl_lock = threading.Lock()
        self.http_session = http_session
        self.on_progress = on_progress
        self.pages_finished = 0
        self.in_page = False
        self.current_page_assets_total = 0
        self.current_page_assets_done = 0
        self._last_progress_key = (-1, -1, -1)
        self._last_progress_at = 0.0
        self._peak_percent = 0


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
    with open(path, "wb") as f:
        f.write(content)


def _looks_like_xml(text: str, content_type: str | None = None) -> bool:
    ct = (content_type or "").split(";")[0].strip().lower()
    if ct in ("application/xml", "text/xml", "image/svg+xml", "application/xhtml+xml"):
        return True
    head = (text or "").lstrip()[:200]
    return head.startswith("<?xml") or head.startswith("<svg")


def _make_soup(text: str, content_type: str | None = None) -> BeautifulSoup:
    if _looks_like_xml(text, content_type):
        try:
            return BeautifulSoup(text, features="xml")
        except Exception:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
                return BeautifulSoup(text, "html.parser")
    return BeautifulSoup(text, "html.parser")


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


def download_file(url: str, ctx: _CrawlContext | None = None) -> str | None:
    crawl = ctx or _crawl_ctx()
    url = clean_url(url)

    with crawl.dl_lock:
        if url in crawl.downloaded_files:
            return get_local_path(url, crawl)

    try:
        res = crawl.http_session.get(
            url,
            timeout=ASSET_REQUEST_TIMEOUT,
            headers={"User-Agent": USER_AGENT},
        )
        if res.status_code != 200:
            return None

        local_path = get_local_path(url, crawl)
        save_file(local_path, res.content)

        with crawl.dl_lock:
            crawl.downloaded_files.add(url)
            if crawl.in_page and crawl.current_page_assets_total > 0:
                crawl.current_page_assets_done = min(
                    crawl.current_page_assets_done + 1,
                    crawl.current_page_assets_total,
                )
        _emit_progress(crawl, force=True)
        return local_path
    except Exception:
        return None


def fix_css(css_content: bytes, css_url: str, ctx: _CrawlContext) -> bytes:
    import re

    text = css_content.decode(errors="ignore")
    urls = re.findall(r'url\(["\']?(.*?)["\']?\)', text)

    for u in urls:
        full = urljoin(css_url, u)
        local = download_file(full, ctx)

        if local:
            rel = os.path.relpath(local, os.path.dirname(get_local_path(css_url, ctx)))
            text = text.replace(u, rel)

    return text.encode()


# ---------------- CORE CRAWLER ----------------
def _download_page_assets(soup, page_url: str, ctx: _CrawlContext) -> None:
    """Download img/script/link assets for one page in parallel."""
    jobs: list[tuple[object, str, str]] = []
    for tag, attr in [("img", "src"), ("script", "src"), ("link", "href")]:
        for el in soup.find_all(tag):
            src = el.get(attr)
            if not src:
                continue
            jobs.append((el, attr, urljoin(page_url, src)))

    if not jobs:
        ctx.current_page_assets_total = 0
        ctx.current_page_assets_done = 0
        _emit_progress(ctx)
        return

    ctx.current_page_assets_total = len(jobs)
    ctx.current_page_assets_done = 0
    _emit_progress(ctx)

    def fetch(job: tuple[object, str, str]) -> tuple[object, str, str, str | None]:
        _set_crawl_ctx(ctx)
        el, attr, full_url = job
        return el, attr, full_url, download_file(full_url, ctx)

    with ThreadPoolExecutor(max_workers=ASSET_DOWNLOAD_WORKERS) as pool:
        results = list(pool.map(fetch, jobs))

    page_dir = os.path.dirname(get_local_path(page_url, ctx))
    for el, attr, full_url, local_path in results:
        if not local_path:
            continue
        rel = os.path.relpath(local_path, page_dir)
        el[attr] = rel
        if full_url.endswith(".css"):
            try:
                with open(local_path, "rb") as f:
                    fixed = fix_css(f.read(), full_url, ctx)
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
            headers={"User-Agent": USER_AGENT},
        )
        if res.status_code != 200:
            ctx.in_page = False
            return

        soup = _make_soup(res.text, res.headers.get("Content-Type"))

    except Exception:
        ctx.in_page = False
        return

    ctx.visited_pages.add(url)
    _emit_progress(ctx)
    _download_page_assets(soup, url, ctx)
    _emit_progress(ctx, force=True)

    for a in soup.find_all("a"):
        href = a.get("href")
        if not href:
            continue

        full = urljoin(url, href)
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
                os.path.dirname(get_local_path(url, ctx)),
            )

    save_file(get_local_path(url, ctx), soup.prettify("utf-8"))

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

        while ctx.queue and len(ctx.visited_pages) < max_pages:
            url = ctx.queue.popleft()
            crawl(url, ctx)

            _emit_progress(ctx, force=True)

            if ctx.progress:
                ctx.progress.total = min(max_pages, len(ctx.visited_pages) + len(ctx.queue))
                ctx.progress.refresh()

        if ctx.progress:
            ctx.progress.close()
            ctx.progress = None

        out = os.path.join(output_folder, base_domain)
        truncated = bool(ctx.queue) and len(ctx.visited_pages) >= max_pages
        files_on_disk = _count_files_in_dir(out)
        pages_saved = ctx.pages_finished

        result: dict = {
            "hostname": base_domain,
            "output_path": out if files_on_disk > 0 else "",
            "pages_visited": pages_saved,
            "files_downloaded": files_on_disk,
            "truncated": truncated,
            "max_pages": max_pages,
        }
        if pages_saved == 0 and files_on_disk == 0:
            result["error"] = "No pages could be saved - the site may have blocked access or returned an error"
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
        r = _run_clone_same_host(host_seeds, show_progress=False, path_overrides=path_overrides)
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


def _batch_grouping_payload(seeds: list[str], groups: list[tuple[str, list[str]]]) -> dict:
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
        host = urlparse(seeds[0]).netloc if seeds else ""
        return {
            "hostname": host,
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
            "output_path": "",
            "pages_visited": 0,
            "files_downloaded": 0,
            "error": str(e),
        }
    result["elapsed_seconds"] = round(time.monotonic() - started, 1)
    return result


def _site_result_payload(result: dict) -> dict:
    files = result.get("files_downloaded", 0)
    has_error = bool(result.get("error"))
    payload = {
        "hostname": result.get("hostname", ""),
        "outputPath": result.get("output_path", ""),
        "pagesVisited": result.get("pages_visited", 0),
        "filesDownloaded": files,
        "downloadable": files > 0 and not has_error,
    }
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
    yield {
        "type": "site_complete",
        "hostname": result["hostname"],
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
        total_p = r["pages_visited"]
        total_f = r["files_downloaded"]
        return {
            "parallel": False,
            "max_concurrent": 1,
            "domains": 1,
            "results": [r],
            "total_pages_visited": total_p,
            "total_files_downloaded": total_f,
            "grouping": grouping,
        }

    worker_args = [(seeds, path_overrides, max_pages) for seeds in domain_seeds]
    with ProcessPoolExecutor(max_workers=max_concurrent) as pool:
        results = list(pool.map(_worker_clone_domain, worker_args))

    total_pages = sum(r.get("pages_visited", 0) for r in results)
    total_files = sum(r.get("files_downloaded", 0) for r in results)
    return {
        "parallel": True,
        "max_concurrent": max_concurrent,
        "domains": len(results),
        "results": results,
        "total_pages_visited": total_pages,
        "total_files_downloaded": total_files,
        "grouping": grouping,
    }


def run_clone_parallel_by_domain_events(
    urls: list[str],
    path_overrides: dict[str, str] | None = None,
    max_pages: int = DEFAULT_MAX_PAGES,
) -> Iterator[dict]:
    """Yield clone progress events per site, then a final batch payload."""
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
    hostnames = [g[0] for g in groups]
    grouping = _batch_grouping_payload(seeds, groups)
    batch_started = time.monotonic()

    yield {
        "type": "batch_start",
        "hostnames": hostnames,
        "total": len(hostnames),
        "maxConcurrent": max_concurrent,
    }

    results: list[dict] = []

    if len(domain_seeds) == 1:
        for event in _clone_single_domain_with_events(
            domain_seeds[0],
            hostnames[0],
            path_overrides,
            max_pages,
        ):
            yield event
            if event.get("type") == "site_complete":
                site = event["result"]
                results.append(
                    {
                        "hostname": site["hostname"],
                        "output_path": site["outputPath"],
                        "pages_visited": site["pagesVisited"],
                        "files_downloaded": site["filesDownloaded"],
                        **({"error": site["error"]} if site.get("error") else {}),
                    }
                )
    else:
        progress_queue: stdlib_queue.Queue = stdlib_queue.Queue()

        with ThreadPoolExecutor(max_workers=max_concurrent) as pool:
            futures = {
                pool.submit(
                    _worker_clone_domain_streaming,
                    (domain_seeds[i], path_overrides, progress_queue, hostnames[i], max_pages),
                ): hostnames[i]
                for i in range(len(domain_seeds))
            }
            pending = set(futures.keys())
            completed_hosts: set[str] = set()

            while pending:
                yield from _drain_progress_queue(
                    progress_queue,
                    completed_hosts=completed_hosts,
                )

                done, pending = wait(pending, timeout=0.1, return_when=FIRST_COMPLETED)
                for future in done:
                    result = future.result()
                    hostname = result.get("hostname") or futures[future]
                    results.append(result)
                    completed_hosts.add(hostname)
                    yield from _drain_progress_queue(
                        progress_queue,
                        completed_hosts=completed_hosts,
                    )
                    yield {
                        "type": "site_complete",
                        "hostname": hostname,
                        "result": _site_result_payload(result),
                    }

        yield from _drain_progress_queue(progress_queue, completed_hosts=completed_hosts)

    yield {
        "type": "batch_complete",
        "data": _batch_response_payload(
            parallel=len(domain_seeds) > 1,
            max_concurrent=max_concurrent if len(domain_seeds) > 1 else 1,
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
    """Resolve a cloned site folder under ``CLONED_SITE_DIR`` (path traversal safe)."""
    key = site_key(hostname)
    if not key or ".." in key or "/" in key or "\\" in key:
        raise ValueError("Invalid hostname")

    root = os.path.realpath(output_folder)
    target = os.path.realpath(os.path.join(output_folder, key))
    if not target.startswith(root + os.sep) and target != root:
        raise ValueError("Invalid hostname")
    if not os.path.isdir(target):
        raise FileNotFoundError(f"No clone found for {key}")
    return target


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
        key = site_key(hostname)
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
        filename = f"clone-{safe}.zip"
    else:
        filename = "clone-batch.zip"

    return buffer.getvalue(), filename