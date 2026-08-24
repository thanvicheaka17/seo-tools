from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import ADMIN_EMAIL, ROLE_SUPER_ADMIN, ROLE_STAFF
from app.services.roles import is_super_admin
from models import QRCode, ShortLink, User


def get_super_admin(db: Session) -> User | None:
    email = ADMIN_EMAIL.strip().lower()
    return (
        db.query(User)
        .filter(User.email == email, User.role == ROLE_SUPER_ADMIN)
        .first()
    )


def backfill_resource_owners(db: Session) -> None:
    """Assign legacy rows without an owner to the configured super admin."""
    owner = get_super_admin(db) or db.query(User).order_by(User.id).first()
    if not owner:
        return

    db.query(ShortLink).filter(ShortLink.user_id.is_(None)).update(
        {ShortLink.user_id: owner.id},
        synchronize_session=False,
    )
    db.query(QRCode).filter(QRCode.user_id.is_(None)).update(
        {QRCode.user_id: owner.id},
        synchronize_session=False,
    )
    db.commit()


def get_short_link_for_user(db: Session, short_code: str, user: User) -> ShortLink:
    query = db.query(ShortLink).filter(ShortLink.short_code == short_code)
    if not is_super_admin(user):
        query = query.filter(ShortLink.user_id == user.id)
    link = query.first()
    if not link:
        raise HTTPException(status_code=404, detail="Short link not found")
    return link


def list_short_links_for_user(db: Session, user: User) -> list[ShortLink]:
    query = db.query(ShortLink)
    if not is_super_admin(user):
        query = query.filter(ShortLink.user_id == user.id)
    return query.all()


def get_qr_for_user(db: Session, qr_id: int, user: User) -> QRCode:
    query = db.query(QRCode).filter(QRCode.id == qr_id)
    if not is_super_admin(user):
        query = query.filter(QRCode.user_id == user.id)
    qr = query.first()
    if not qr:
        raise HTTPException(status_code=404, detail="QR not found")
    return qr


def list_qr_codes_for_user(db: Session, user: User) -> list[QRCode]:
    query = db.query(QRCode)
    if not is_super_admin(user):
        query = query.filter(QRCode.user_id == user.id)
    return query.all()
