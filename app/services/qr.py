import uuid
from pathlib import Path

import qrcode
from fastapi import HTTPException, Request
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import UPLOAD_DIR
from app.models import QRAnalytics, QRCode, User
from app.repositories.qr import QRRepository
from app.services.links import LinkService
from app.services.roles import owner_filter
from app.utils.geo import get_client_ip, get_country_label


def ensure_upload_dir() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def stored_path(filename: str) -> str:
    return f"uploads/{filename}"


def resolve_image_path(image_path: str) -> str:
    filename = Path(image_path).name if "/" in image_path else image_path
    return str(UPLOAD_DIR / filename)


def normalize_color(color: str) -> str:
    color = color.strip()
    if color.startswith("#"):
        return color
    if len(color) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in color):
        return f"#{color}"
    return color


def normalize_url(url: str) -> str:
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        return f"https://{url}"
    return url


def generate_qr(
    content: str,
    fill_color: str = "black",
    back_color: str = "white",
    logo_path: str | None = None,
) -> str:
    ensure_upload_dir()

    fill_color = normalize_color(fill_color)
    back_color = normalize_color(back_color)
    filename = f"{uuid.uuid4()}.png"
    path = UPLOAD_DIR / filename

    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data(content)
    qr.make(fit=True)

    img = qr.make_image(fill_color=fill_color, back_color=back_color).convert("RGB")

    if logo_path:
        logo = Image.open(resolve_image_path(logo_path))
        base_width = 80
        logo = logo.resize((base_width, base_width))
        pos = (
            (img.size[0] - logo.size[0]) // 2,
            (img.size[1] - logo.size[1]) // 2,
        )
        img.paste(logo, pos)

    img.save(path)
    return stored_path(filename)


def save_logo(filename: str, content: bytes) -> str:
    ensure_upload_dir()
    filename = Path(filename).name  # sent by the browser: could contain "../"
    path = UPLOAD_DIR / filename
    path.write_bytes(content)
    return stored_path(filename)


class QRService:
    """QR codes. Users manage their own, admins everyone's."""

    def __init__(self, db: Session):
        self.repository = QRRepository(db)
        self.link_service = LinkService(db)

    def list_codes(self, user: User) -> list[QRCode]:
        return self.repository.list_all(owner_filter(user))

    def get_code(self, qr_id: int, user: User) -> QRCode:
        return self._found(self.repository.get(qr_id, owner_filter(user)))

    def get_public_code(self, qr_id: int) -> QRCode:
        """For people scanning the code, who don't log in."""
        return self._found(self.repository.get(qr_id))

    def _found(self, qr: QRCode | None) -> QRCode:
        if not qr:
            raise HTTPException(status_code=404, detail="QR not found")
        return qr

    def create_code(
        self,
        user: User,
        content: str,
        request: Request,
        *,
        fill_color: str,
        back_color: str,
        logo: tuple[str, bytes] | None = None,
    ) -> QRCode:
        """`logo` is a filename and the image. Raises ValueError for unknown colors."""
        logo_path = save_logo(*logo) if logo else None
        destination = normalize_url(content)
        image_path = generate_qr(
            self.link_service.tag_qr_destination(destination, request),
            fill_color,
            back_color,
            logo_path,
        )
        return self.repository.save(
            QRCode(user_id=user.id, content=destination, image_path=image_path)
        )

    def delete_code(self, qr_id: int, user: User) -> None:
        self.repository.delete(self.get_code(qr_id, user))

    def record_event(self, qr: QRCode, request: Request, *, download: bool = False) -> None:
        """Log a scan or a download; only downloads raise the download counter."""
        self.repository.add_event(
            qr, get_client_ip(request), get_country_label(request), download=download
        )

    def list_events(self, qr_id: int, user: User) -> list[QRAnalytics]:
        return self.repository.list_events(self.get_code(qr_id, user).id)
