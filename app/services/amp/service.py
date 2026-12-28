"""Convert cloned HTML sites to AMP and validate with the official amphtml-validator."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable
from functools import partial
from pathlib import Path

from app.services.amp.fixer import AMPFixer
from app.services.amp.storage import AmpStorage, extract_zip
from app.services.amp.validate import ensure_validator, validate_file
from app.services.clone.storage import CloneStorage
from app.utils.site_key import site_key

HTML_EXTENSIONS = frozenset({".html", ".htm"})
ZIP_EXTENSIONS = frozenset({".zip"})


def is_processable_html(path: Path) -> bool:
    sample = path.read_text(encoding="utf-8", errors="replace")[:2000].lower()
    if "<listbucketresult" in sample:
        return False
    if sample.lstrip().startswith("<?xml") and "<html" not in sample[:500]:
        return False
    # Apache/nginx directory listings often saved as index.html under asset folders
    if "index of /" in sample:
        return False
    return "<html" in sample or "<!doctype html" in sample


# CSS / stylesheet issues are ignored in reported PASS/FAIL — fixed manually.
_CSS_VALIDATION_CODES = frozenset(
    {
        "STYLESHEET_TOO_LONG",
        "INLINE_STYLE_TOO_LONG",
        "STYLESHEET_AND_INLINE_STYLE_TOO_LONG",
        "AUTHOR_STYLESHEET_PROBLEM",
    }
)


def _is_css_validation_issue(code: str, message: str = "") -> bool:
    code = (code or "").upper()
    if not code:
        return False
    if code in _CSS_VALIDATION_CODES:
        return True
    if code.startswith("CSS_"):
        return True
    # Some builds only put the detail in the message
    msg = (message or "").lower()
    return "style amp-custom" in msg or "stylesheet" in msg and "css" in msg


def _normalize_validation(raw: dict) -> dict:
    all_issues = raw.get("errors", [])
    ignored_css = 0
    errors = []
    warnings = []

    for e in all_issues:
        code = e.get("code", "") or ""
        message = e.get("message", "") or ""
        if _is_css_validation_issue(code, message):
            ignored_css += 1
            continue

        item = {
            "line": e.get("line"),
            "col": e.get("col"),
            "code": code,
            "message": message,
            "severity": e.get("severity", "ERROR"),
        }
        if e.get("severity") == "ERROR":
            errors.append(item)
        else:
            warnings.append(item)

    # PASS when only CSS issues remain (or none); FAIL on any non-CSS error
    if errors:
        status = "FAIL"
    else:
        status = "PASS"

    message = raw.get("message")
    if ignored_css:
        note = (
            f"Ignored {ignored_css} CSS/stylesheet validation "
            f"issue{'s' if ignored_css != 1 else ''} (handle CSS manually)."
        )
        message = f"{message} {note}".strip() if message else note

    return {
        "status": status,
        "message": message,
        "errors": errors,
        "warnings": warnings,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "ignored_css_count": ignored_css,
    }


def _upload_file_type(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in HTML_EXTENSIONS:
        return "html"
    if suffix in ZIP_EXTENSIONS:
        return "zip"
    raise ValueError("Only .html, .htm, and .zip files are accepted")


def _hostname_from_filename(filename: str) -> str:
    stem = Path(filename).stem
    # Clone downloads are example.com.zip (older ones: clone-example.com.zip)
    if stem.lower().startswith("clone-"):
        stem = stem[6:]
    key = site_key(stem)
    if key and _looks_like_hostname(key):
        return key
    return key or "page"


def _looks_like_hostname(name: str) -> bool:
    """True for folder names like example.com or example.com:8080."""
    host = (name or "").strip().split(":", 1)[0]
    return "." in host and " " not in host and "/" not in host


def discover_sites_in_dir(
    root: Path, *, fallback_name: str | None = None
) -> list[tuple[str, Path]]:
    """Find processable sites such as example.com/index.html under root.

    Flat clone ZIPs often have root index.html plus asset folders like
    ``script/index.html`` (directory listings). Prefer hostname-named folders,
    then a root index.html, and only then treat other folders as sites.
    """
    sites: list[tuple[str, Path]] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        index = child / "index.html"
        if index.is_file() and is_processable_html(index):
            hostname = site_key(child.name) or child.name
            sites.append((hostname, child))

    hostname_sites = [(h, p) for h, p in sites if _looks_like_hostname(h)]
    if hostname_sites:
        return hostname_sites

    index = root / "index.html"
    if index.is_file() and is_processable_html(index):
        hostname = "page"
        if fallback_name:
            hostname = _hostname_from_filename(fallback_name)
        if hostname == "page":
            hostname = _hostname_from_filename(root.name)
        if hostname == "page" and root.parent.name not in ("", ".", "input"):
            parent_key = site_key(root.parent.name)
            if parent_key and _looks_like_hostname(parent_key):
                hostname = parent_key
        return [(hostname, root)]

    if sites:
        return sites

    dirs = [child for child in root.iterdir() if child.is_dir()]
    if len(dirs) == 1 and not index.is_file():
        return discover_sites_in_dir(dirs[0], fallback_name=fallback_name)

    return sites


def _unpack_upload(content: bytes, filename: str, folder: Path) -> tuple[str, list]:
    """Write an uploaded page or ZIP to `folder`. Returns its type and the sites in it."""
    if not filename:
        raise ValueError("Filename is required")
    if not content:
        raise ValueError("File is empty")

    file_type = _upload_file_type(filename)
    folder.mkdir(parents=True, exist_ok=True)
    if file_type == "html":
        site_dir = folder / _hostname_from_filename(filename)
        site_dir.mkdir(parents=True, exist_ok=True)
        (site_dir / "index.html").write_bytes(content)
    else:
        extract_zip(content, folder)

    sites = discover_sites_in_dir(folder, fallback_name=filename)
    if not sites:
        raise ValueError(
            "No valid HTML sites found. Expected example.com/index.html folders "
            "or a single index.html file."
        )
    return file_type, sites


def fix_site_dir(hostname: str, input_dir: Path, output_dir: Path) -> dict:
    """Convert index.html in input_dir to AMP and write to output_dir."""
    index_src = input_dir / "index.html"
    if not index_src.is_file():
        raise FileNotFoundError(f"No index.html found for {hostname}")

    if not is_processable_html(index_src):
        raise ValueError(
            f"{hostname} is not a valid HTML document "
            "(S3/XML listings and non-HTML files are skipped)."
        )

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    key = site_key(hostname)
    canonical_url = f"https://{key}/" if key and "." in key else None

    fixer = AMPFixer()
    result = fixer.fix(
        index_src.read_text(encoding="utf-8"),
        base_dir=index_src.parent,
        canonical_url=canonical_url,
    )
    (output_dir / "index.html").write_text(result.html, encoding="utf-8")

    copied = 0
    missing = 0
    for rel_path in sorted(result.assets):
        if rel_path == "index.html":
            continue
        src = input_dir / rel_path
        if not src.is_file():
            missing += 1
            continue
        dest = output_dir / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        copied += 1

    return {
        "hostname": key or hostname,
        "output_path": str(output_dir),
        "assets_copied": copied,
        "assets_missing": missing,
        "html_size_bytes": len(result.html.encode("utf-8")),
    }


def validate_site_path(index_path: Path, *, hostname: str | None = None) -> dict:
    validator = ensure_validator()
    raw = validate_file(validator, index_path)
    result = _normalize_validation(raw)
    if hostname:
        result["hostname"] = hostname
    result["file_size_bytes"] = index_path.stat().st_size
    return result


def _process_each(
    sites: list[tuple[str, Callable[[], dict] | None, Callable[[], dict] | None]],
) -> dict:
    """Run (hostname, fix, validate) for each site. One failing site doesn't stop the others."""
    results: list[dict] = []
    failed = 0
    for hostname, fix, validate in sites:
        entry: dict = {"hostname": hostname}
        ok = True
        try:
            if fix:
                entry["fix"] = fix()
            if validate:
                entry["validation"] = validate()
                ok = entry["validation"]["status"] == "PASS"
        except Exception as exc:
            entry["error"] = str(exc)
            ok = False
        failed += not ok
        results.append(entry)

    return {
        "ok": failed == 0,
        "total": len(results),
        "passed": len(results) - failed,
        "failed": failed,
        "results": results,
    }


def _require_action(fix: bool, validate: bool) -> None:
    if not fix and not validate:
        raise ValueError("At least one of fix or validate must be true")


class AmpService:
    def __init__(self):
        self.storage = AmpStorage()
        self.clone_storage = CloneStorage()

    def list_sites(self) -> list[dict]:
        """Cloned sites that have a root index.html available for AMP conversion."""
        sites: list[dict] = []
        for folder in self.storage.list_cloned_sites():
            index = folder / "index.html"
            if not index.is_file() or not is_processable_html(index):
                continue
            amp_index = self.storage.root / folder.name / "index.html"
            fixed = amp_index.is_file()
            sites.append(
                {
                    "hostname": folder.name,
                    "has_index": True,
                    "size_bytes": index.stat().st_size,
                    "amp_fixed": fixed,
                    "amp_size_bytes": amp_index.stat().st_size if fixed else None,
                }
            )
        return sites

    def _fix_clone(self, hostname: str) -> dict:
        input_dir = self.clone_storage.find(hostname)
        return fix_site_dir(site_key(hostname), input_dir, self.storage.output_dir(hostname))

    def _validate_clone(self, hostname: str) -> dict:
        index_path = self.storage.output_dir(hostname) / "index.html"
        if not index_path.is_file():
            raise FileNotFoundError(
                f"No AMP output for {hostname}. Run fix first or process with fix=true."
            )
        return validate_site_path(index_path, hostname=site_key(hostname))

    def process_sites(
        self, hostnames: list[str], *, fix: bool = True, validate: bool = True
    ) -> dict:
        """Fix and/or validate one or more cloned sites."""
        if not hostnames:
            raise ValueError("hostnames must not be empty")
        _require_action(fix, validate)
        return _process_each(
            [
                (
                    site_key(hostname),
                    partial(self._fix_clone, hostname) if fix else None,
                    partial(self._validate_clone, hostname) if validate else None,
                )
                for hostname in hostnames
            ]
        )

    def inspect_upload(self, content: bytes, filename: str) -> dict:
        """List the sites in an upload without keeping it."""
        with tempfile.TemporaryDirectory(prefix="amp-inspect-") as tmp:
            file_type, sites = _unpack_upload(content, filename, Path(tmp) / "input")
        return {
            "filename": Path(filename).name,
            "file_type": file_type,
            "sites": [hostname for hostname, _ in sites],
            "total_bytes": len(content),
        }

    def process_upload(
        self, content: bytes, filename: str, *, fix: bool = True, validate: bool = True
    ) -> dict:
        """Fix and/or validate the sites in an upload, and keep them for download."""
        _require_action(fix, validate)
        session = self.storage.new_session()
        try:
            file_type, sites = _unpack_upload(content, filename, session.input_dir)
            steps = []
            for hostname, input_dir in sites:
                output_dir = session.output_dir / hostname
                index_path = (output_dir if fix else input_dir) / "index.html"
                steps.append(
                    (
                        hostname,
                        partial(fix_site_dir, hostname, input_dir, output_dir) if fix else None,
                        partial(validate_site_path, index_path, hostname=hostname)
                        if validate
                        else None,
                    )
                )
            return {
                "session_id": session.id,
                **_process_each(steps),
                "file_type": file_type,
                "filename": Path(filename).name,
            }
        except Exception:
            self.storage.delete_session(session)
            raise

    def validate_html(self, html: str) -> dict:
        """Validate raw AMP HTML. Raises RuntimeError if the validator can't run."""
        # The validator CLI only reads files.
        with tempfile.TemporaryDirectory(prefix="amp-validate-") as tmp:
            path = Path(tmp) / "page.html"
            path.write_text(html, encoding="utf-8")
            return validate_site_path(path)

    def build_zip(self, hostnames: list[str]) -> tuple[bytes, str]:
        return self.storage.build_zip(hostnames)

    def build_upload_zip(
        self, session_id: str, hostnames: list[str] | None = None
    ) -> tuple[bytes, str]:
        return self.storage.build_session_zip(session_id, hostnames)

    def upload_site_dir(self, session_id: str, hostname: str) -> Path:
        return self.storage.session_site_dir(session_id, hostname)
