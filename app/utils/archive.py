import io
import re
import zipfile
from pathlib import Path


def zip_folders(folders: list[tuple[str, Path]], *, nest: bool) -> bytes:
    """Zip (name, folder) pairs. With `nest`, each folder's files go under its name."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, folder in folders:
            for path in folder.rglob("*"):
                if path.is_file():
                    relative = path.relative_to(folder)
                    archive.write(path, Path(name) / relative if nest else relative)
    return buffer.getvalue()


def safe_filename(name: str) -> str:
    return re.sub(r"[^\w.\-]", "_", name)
