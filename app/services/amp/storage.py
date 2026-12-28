"""AMP output on disk: converted clones, and one folder per upload session."""

import io
import re
import shutil
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from app.core.config import AMP_OUTPUT_DIR, CLONED_SITE_DIR
from app.utils.archive import safe_filename, zip_folders
from app.utils.site_key import is_safe_key, site_key


@dataclass
class UploadSession:
    id: str
    root: Path

    @property
    def input_dir(self) -> Path:
        return self.root / "input"

    @property
    def output_dir(self) -> Path:
        return self.root / "output"


def extract_zip(content: bytes, folder: Path) -> None:
    """Unpack an uploaded ZIP, without hidden files and macOS metadata."""
    root = folder.resolve()
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            name = member.filename.replace("\\", "/")
            if name.startswith("__MACOSX/") or "/__MACOSX/" in name:
                continue
            if Path(name).name.startswith("."):
                continue
            target = (root / name).resolve()
            if not target.is_relative_to(root):  # "../" in the ZIP
                raise ValueError("The ZIP contains files outside its own folder")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))


def _zip_sites(folders: list[tuple[str, Path]]) -> tuple[bytes, str]:
    """Bytes and a suggested filename. A single site is not nested in a folder."""
    payload = zip_folders(folders, nest=len(folders) > 1)
    if len(folders) == 1:
        return payload, f"amp-{safe_filename(folders[0][0])}.zip"
    return payload, "amp-batch.zip"


class AmpStorage:
    root = AMP_OUTPUT_DIR
    uploads_root = AMP_OUTPUT_DIR / "_uploads"

    # --- Converted clones ---

    def list_cloned_sites(self) -> list[Path]:
        if not CLONED_SITE_DIR.is_dir():
            return []
        return [child for child in sorted(CLONED_SITE_DIR.iterdir()) if child.is_dir()]

    def output_dir(self, hostname: str) -> Path:
        """Where a clone's AMP version goes. It may not exist yet."""
        key = site_key(hostname)
        if not is_safe_key(key):
            raise ValueError("Invalid hostname")
        root = self.root.resolve()
        folder = (root / key).resolve()
        if not folder.is_relative_to(root):
            raise ValueError("Invalid hostname")
        return folder

    def build_zip(self, hostnames: list[str]) -> tuple[bytes, str]:
        if not hostnames:
            raise ValueError("hostnames must not be empty")

        folders = []
        for hostname in hostnames:
            folder = self.output_dir(hostname)
            if not (folder / "index.html").is_file():
                raise FileNotFoundError(f"No AMP output for {site_key(hostname)}")
            folders.append((site_key(hostname), folder))
        return _zip_sites(folders)

    # --- Uploads ---

    def new_session(self) -> UploadSession:
        session_id = str(uuid.uuid4())
        return UploadSession(session_id, self.uploads_root / session_id)

    def delete_session(self, session: UploadSession) -> None:
        shutil.rmtree(session.root, ignore_errors=True)

    def get_session(self, session_id: str) -> UploadSession:
        if not re.fullmatch(r"[0-9a-f-]{36}", session_id):
            raise ValueError("Invalid session id")
        folder = (self.uploads_root / session_id).resolve()
        if not folder.is_dir():
            raise FileNotFoundError("Upload session not found or expired")
        return UploadSession(session_id, folder)

    def _session_sites(self, session_id: str) -> list[Path]:
        output_dir = self.get_session(session_id).output_dir
        if not output_dir.is_dir():
            return []
        return [child for child in sorted(output_dir.iterdir()) if (child / "index.html").is_file()]

    def session_site_dir(self, session_id: str, hostname: str) -> Path:
        """Folder holding one site's AMP output from an upload session."""
        for folder in self._session_sites(session_id):
            if folder.name == hostname:
                return folder.resolve()
        raise FileNotFoundError(f"No AMP output for {hostname}")

    def build_session_zip(
        self, session_id: str, hostnames: list[str] | None = None
    ) -> tuple[bytes, str]:
        """Zip the given sites of an upload session, or all of them."""
        folders = self._session_sites(session_id)
        if not folders:
            raise FileNotFoundError("No AMP output for this upload session")
        if hostnames:
            wanted = {site_key(name) or name for name in hostnames}
            folders = [folder for folder in folders if folder.name in wanted]
            if not folders:
                raise FileNotFoundError("No matching AMP output for download")
        return _zip_sites([(folder.name, folder) for folder in folders])
