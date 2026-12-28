"""Cloned sites on disk."""

import logging
import shutil
from pathlib import Path

from app.core.config import CLONED_SITE_DIR
from app.utils.archive import safe_filename, zip_folders
from app.utils.site_key import is_safe_key, site_key

logger = logging.getLogger(__name__)


class CloneStorage:
    """One folder per site under CLONED_SITE_DIR, named after its hostname."""

    root = CLONED_SITE_DIR

    def clear(self, hostname: str) -> None:
        """Remove a previous mirror folder so stale CF interstitials are not downloaded."""
        key = site_key(hostname)
        if not is_safe_key(key) or not (self.root / key).is_dir():
            return
        try:
            shutil.rmtree(self.root / key)
            logger.info("Cleared previous clone output for %s", key)
        except OSError as exc:
            logger.warning("Could not clear clone output for %s: %s", key, exc)

    def _redirect_file(self, key: str) -> Path:
        safe = key.replace("/", "_").replace("\\", "_").replace("..", "_")
        return self.root / f".redirect-{safe}"

    def save_redirect(self, requested_hostname: str, final_hostname: str) -> None:
        """Remember seed re-homes so download can resolve the original hostname."""
        requested = site_key(requested_hostname)
        final = site_key(final_hostname)
        if not requested or not final or requested == final:
            return
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            self._redirect_file(requested).write_text(final, encoding="utf-8")
        except OSError as exc:
            logger.debug("Could not write redirect map for %s: %s", requested, exc)

    def get_redirect(self, requested_hostname: str) -> str | None:
        requested = site_key(requested_hostname)
        if not requested:
            return None
        try:
            text = self._redirect_file(requested).read_text(encoding="utf-8")
        except OSError:
            return None
        return site_key(text) or None

    def find(self, hostname: str) -> Path:
        """Folder of a cloned site, by its own hostname or the one it redirected from."""
        key = site_key(hostname)
        if not is_safe_key(key):
            raise ValueError("Invalid hostname")

        root = self.root.resolve()
        for candidate in (key, self.get_redirect(key)):
            if not candidate or not is_safe_key(candidate):
                continue
            folder = (root / candidate).resolve()
            if folder.is_relative_to(root) and folder.is_dir():
                return folder
        raise FileNotFoundError(f"No clone found for {key}")

    def build_zip(self, hostnames: list[str]) -> tuple[bytes, str]:
        """Zip cloned sites. Returns the bytes and a suggested filename."""
        if not hostnames:
            raise ValueError("hostnames must not be empty")

        # Named after the real folder (the final host after a redirect).
        folders = [(folder.name, folder) for folder in map(self.find, hostnames)]
        # Always nested under the hostname, so AMP/site tools do not mistake
        # asset folders (e.g. script/index.html) for sites.
        payload = zip_folders(folders, nest=True)
        if len(folders) == 1:
            return payload, f"{safe_filename(folders[0][0])}.zip"
        return payload, "clone-batch.zip"
