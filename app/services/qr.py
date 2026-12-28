import uuid
from pathlib import Path

import qrcode
from fastapi import HTTPException, Request
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import UPLOAD_DIR
from app.models import QRAnalytics, QRCode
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
    path = UPLOAD_DIR / filename
    path.write_bytes(content)
    return stored_path(filename)


def get_qr_or_404(db: Session, qr_id: int) -> QRCode:
    qr = db.query(QRCode).filter(QRCode.id == qr_id).first()
    if not qr:
        raise HTTPException(status_code=404, detail="QR not found")
    return qr


def record_qr_event(db: Session, qr: QRCode, request: Request) -> None:
    db.add(
        QRAnalytics(
            qr_id=qr.id,
            ip=get_client_ip(request),
            country=get_country_label(request),
        )
    )
