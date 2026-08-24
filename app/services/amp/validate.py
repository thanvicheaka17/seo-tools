"""Thin wrapper around the amphtml-validator Node.js CLI."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.config import AMP_VALIDATOR_DIR, BASE_DIR

_CLI = AMP_VALIDATOR_DIR / "node_modules" / ".bin" / "amphtml-validator"


def ensure_validator() -> Path:
    """Return the amphtml-validator CLI path, installing deps if needed."""
    if not _CLI.is_file():
        subprocess.run(
            ["npm", "install", "--prefix", str(AMP_VALIDATOR_DIR)],
            check=True,
            cwd=str(BASE_DIR),
        )
    if not _CLI.is_file():
        raise RuntimeError(
            "amphtml-validator CLI not found. Run npm ci in .amp-validator."
        )
    return _CLI


def validate_file(validator: Path, html_path: Path) -> dict:
    """Validate an HTML file and return the raw ValidationResult dict."""
    path = Path(html_path).resolve()
    result = subprocess.run(
        [str(validator), "--format", "json", str(path)],
        capture_output=True,
        text=True,
        cwd=str(BASE_DIR),
    )

    stdout = result.stdout.strip()
    if stdout:
        data = json.loads(stdout)
        key = str(path)
        if key in data:
            return data[key]
        if len(data) == 1:
            return next(iter(data.values()))

    if result.returncode != 0:
        detail = result.stderr.strip() or stdout or "AMP validation failed"
        raise RuntimeError(detail)

    raise RuntimeError("AMP validator returned no output")
