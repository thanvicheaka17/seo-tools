"""Convert cloned HTML sites to AMP and validate with the official amphtml-validator."""

from __future__ import annotations

import io
import os
import re
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path

from app.config import AMP_OUTPUT_DIR, CLONED_SITE_DIR
from app.services.clone_service import resolve_clone_output_dir, site_key
from app.services.amp.fixer import AMPFixer
from app.services.amp.validate import ensure_validator, validate_file

UPLOAD_SESSIONS_ROOT = AMP_OUTPUT_DIR / "_uploads"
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


def list_clone_sites() -> list[dict]:
    """Return cloned sites that have a root index.html available for AMP conversion."""
    root = CLONED_SITE_DIR
    if not root.is_dir():
        return []

    sites: list[dict] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        index = child / "index.html"
        if not index.is_file() or not is_processable_html(index):
            continue
        amp_out = AMP_OUTPUT_DIR / child.name / "index.html"
        sites.append(
            {
                "hostname": child.name,
                "has_index": True,
                "size_bytes": index.stat().st_size,
                "amp_fixed": amp_out.is_file(),
                "amp_size_bytes": amp_out.stat().st_size if amp_out.is_file() else None,
            }
        )
    return sites


def _resolve_amp_output_dir(hostname: str) -> Path:
    key = site_key(hostname)
    if not key or ".." in key or "/" in key or "\\" in key:
        raise ValueError("Invalid hostname")

    root = AMP_OUTPUT_DIR.resolve()
    target = (AMP_OUTPUT_DIR / key).resolve()
    if not str(target).startswith(str(root) + os.sep) and target != root:
        raise ValueError("Invalid hostname")
    return target


def fix_site(hostname: str) -> dict:
    """Convert a cloned site's index.html to AMP and write to AMP_OUTPUT_DIR."""
    input_dir = Path(resolve_clone_output_dir(hostname))
    output_dir = _resolve_amp_output_dir(hostname)
    return fix_site_dir(site_key(hostname) or hostname, input_dir, output_dir)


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


# CSS / stylesheet issues are ignored in reported PASS/FAIL — fixed manually.
_CSS_VALIDATION_CODES = frozenset({
    "STYLESHEET_TOO_LONG",
    "INLINE_STYLE_TOO_LONG",
    "STYLESHEET_AND_INLINE_STYLE_TOO_LONG",
    "AUTHOR_STYLESHEET_PROBLEM",
})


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


def validate_site(hostname: str) -> dict:
    """Run the official AMP validator on a site's AMP output index.html."""
    output_dir = _resolve_amp_output_dir(hostname)
    index_path = output_dir / "index.html"
    if not index_path.is_file():
        raise FileNotFoundError(
            f"No AMP output for {hostname}. Run fix first or process with fix=true."
        )
    return validate_site_path(index_path, hostname=site_key(hostname))


def validate_site_path(index_path: Path, *, hostname: str | None = None) -> dict:
    validator = ensure_validator()
    raw = validate_file(validator, index_path)
    result = _normalize_validation(raw)
    if hostname:
        result["hostname"] = hostname
    result["file_size_bytes"] = index_path.stat().st_size
    return result


def validate_html(html: str) -> dict:
    """Validate raw AMP HTML (writes to a temp file for the validator CLI)."""
    validator = ensure_validator()
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".html",
        encoding="utf-8",
        delete=False,
    ) as tmp:
        tmp.write(html)
        tmp_path = Path(tmp.name)

    try:
        raw = validate_file(validator, tmp_path)
        result = _normalize_validation(raw)
        result["file_size_bytes"] = len(html.encode("utf-8"))
        return result
    finally:
        tmp_path.unlink(missing_ok=True)


def process_sites(hostnames: list[str], *, fix: bool = True, validate: bool = True) -> dict:
    """Fix and/or validate one or more cloned sites."""
    if not hostnames:
        raise ValueError("hostnames must not be empty")
    if not fix and not validate:
        raise ValueError("At least one of fix or validate must be true")

    results: list[dict] = []
    passed = 0
    failed = 0

    for hostname in hostnames:
        entry: dict = {"hostname": site_key(hostname)}
        try:
            if fix:
                entry["fix"] = fix_site(hostname)
            if validate:
                entry["validation"] = validate_site(hostname)
                if entry["validation"]["status"] == "PASS":
                    passed += 1
                else:
                    failed += 1
            elif fix:
                passed += 1
        except Exception as exc:
            entry["error"] = str(exc)
            failed += 1
        results.append(entry)

    return {
        "ok": failed == 0,
        "total": len(hostnames),
        "passed": passed,
        "failed": failed,
        "results": results,
    }


def build_amp_zip(hostnames: list[str]) -> tuple[bytes, str]:
    """Zip AMP output folders for download."""
    if not hostnames:
        raise ValueError("hostnames must not be empty")

    dirs: list[tuple[str, Path]] = []
    for hostname in hostnames:
        path = _resolve_amp_output_dir(hostname)
        if not (path / "index.html").is_file():
            raise FileNotFoundError(f"No AMP output for {site_key(hostname)}")
        dirs.append((site_key(hostname), path))

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for key, path in dirs:
            for root, _dirs, files in os.walk(path):
                for name in files:
                    full = Path(root) / name
                    rel = full.relative_to(path)
                    arcname = Path(key) / rel if len(dirs) > 1 else rel
                    archive.write(full, str(arcname))

    if len(dirs) == 1:
        safe = re.sub(r"[^\w.\-]", "_", dirs[0][0])
        filename = f"amp-{safe}.zip"
    else:
        filename = "amp-batch.zip"

    return buffer.getvalue(), filename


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


def _resolve_upload_session(session_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f-]{36}", session_id):
        raise ValueError("Invalid session id")
    root = UPLOAD_SESSIONS_ROOT.resolve()
    session = (UPLOAD_SESSIONS_ROOT / session_id).resolve()
    if not str(session).startswith(str(root) + os.sep):
        raise ValueError("Invalid session id")
    if not session.is_dir():
        raise FileNotFoundError("Upload session not found or expired")
    return session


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


def _materialize_upload(content: bytes, filename: str, dest_root: Path) -> str:
    file_type = _upload_file_type(filename)
    dest_root.mkdir(parents=True, exist_ok=True)

    if file_type == "html":
        hostname = _hostname_from_filename(filename)
        site_dir = dest_root / hostname
        site_dir.mkdir(parents=True, exist_ok=True)
        (site_dir / "index.html").write_bytes(content)
        return file_type

    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            name = member.filename.replace("\\", "/")
            if name.startswith("__MACOSX/") or "/__MACOSX/" in name:
                continue
            if Path(name).name.startswith("."):
                continue
            target = dest_root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))

    return file_type


def inspect_upload(content: bytes, filename: str) -> dict:
    if not filename:
        raise ValueError("Filename is required")
    if not content:
        raise ValueError("File is empty")

    with tempfile.TemporaryDirectory(prefix="amp-inspect-") as tmp:
        root = Path(tmp) / "input"
        file_type = _materialize_upload(content, filename, root)
        sites = discover_sites_in_dir(root, fallback_name=filename)
        if not sites:
            raise ValueError(
                "No valid HTML sites found. Expected example.com/index.html folders "
                "or a single index.html file."
            )

        return {
            "filename": Path(filename).name,
            "file_type": file_type,
            "sites": [hostname for hostname, _ in sites],
            "total_bytes": len(content),
        }


def process_upload(
    content: bytes,
    filename: str,
    *,
    fix: bool = True,
    validate: bool = True,
) -> dict:
    if not filename:
        raise ValueError("Filename is required")
    if not content:
        raise ValueError("File is empty")
    if not fix and not validate:
        raise ValueError("At least one of fix or validate must be true")

    session_id = str(uuid.uuid4())
    session_root = UPLOAD_SESSIONS_ROOT / session_id
    input_root = session_root / "input"
    output_root = session_root / "output"

    try:
        file_type = _materialize_upload(content, filename, input_root)
        sites = discover_sites_in_dir(input_root, fallback_name=filename)
        if not sites:
            raise ValueError(
                "No valid HTML sites found. Expected example.com/index.html folders "
                "or a single index.html file."
            )

        results: list[dict] = []
        passed = 0
        failed = 0

        for hostname, input_dir in sites:
            entry: dict = {"hostname": hostname}
            output_dir = output_root / hostname
            try:
                if fix:
                    entry["fix"] = fix_site_dir(hostname, input_dir, output_dir)
                if validate:
                    validate_path = (
                        output_dir / "index.html"
                        if fix
                        else input_dir / "index.html"
                    )
                    if not validate_path.is_file():
                        raise FileNotFoundError(f"No HTML found for {hostname}")
                    entry["validation"] = validate_site_path(
                        validate_path,
                        hostname=hostname,
                    )
                    if entry["validation"]["status"] == "PASS":
                        passed += 1
                    else:
                        failed += 1
                elif fix:
                    passed += 1
            except Exception as exc:
                entry["error"] = str(exc)
                failed += 1
            results.append(entry)

        return {
            "session_id": session_id,
            "ok": failed == 0,
            "total": len(sites),
            "passed": passed,
            "failed": failed,
            "results": results,
            "file_type": file_type,
            "filename": Path(filename).name,
        }
    except Exception:
        shutil.rmtree(session_root, ignore_errors=True)
        raise


def resolve_upload_output_dir(session_id: str, hostname: str) -> Path:
    """Folder holding one site's AMP output from an upload session."""
    output_root = _resolve_upload_session(session_id) / "output"
    for child in output_root.iterdir() if output_root.is_dir() else ():
        if child.name == hostname and (child / "index.html").is_file():
            return child.resolve()
    raise FileNotFoundError(f"No AMP output for {hostname}")


def build_upload_zip(session_id: str, hostnames: list[str] | None = None) -> tuple[bytes, str]:
    session_root = _resolve_upload_session(session_id)
    output_root = session_root / "output"
    if not output_root.is_dir():
        raise FileNotFoundError("No AMP output for this upload session")

    available = [
        child
        for child in sorted(output_root.iterdir())
        if child.is_dir() and (child / "index.html").is_file()
    ]
    if not available:
        raise FileNotFoundError("No AMP output for this upload session")

    if hostnames:
        wanted = {site_key(name) or name for name in hostnames}
        dirs = [path for path in available if path.name in wanted]
        if not dirs:
            raise FileNotFoundError("No matching AMP output for download")
    else:
        dirs = available

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in dirs:
            for root, _subdirs, files in os.walk(path):
                for name in files:
                    full = Path(root) / name
                    rel = full.relative_to(path)
                    arcname = Path(path.name) / rel if len(dirs) > 1 else rel
                    archive.write(full, str(arcname))

    if len(dirs) == 1:
        safe = re.sub(r"[^\w.\-]", "_", dirs[0].name)
        filename = f"amp-{safe}.zip"
    else:
        filename = "amp-batch.zip"

    return buffer.getvalue(), filename
