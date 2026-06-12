from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import ADMIN_EMAIL, ROLE_SUPER_ADMIN, ROLE_STAFF
from app.services.roles import is_super_admin
from models import QRCode, Url, User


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

    db.query(Url).filter(Url.user_id.is_(None)).update(
        {Url.user_id: owner.id},
        synchronize_session=False,
    )
    db.query(QRCode).filter(QRCode.user_id.is_(None)).update(
        {QRCode.user_id: owner.id},
        synchronize_session=False,
    )
    db.commit()


def get_url_for_user(db: Session, short_code: str, user: User) -> Url:
    query = db.query(Url).filter(Url.short_code == short_code)
    if not is_super_admin(user):
        query = query.filter(Url.user_id == user.id)
    url = query.first()
    if not url:
        raise HTTPException(status_code=404, detail="URL not found")
    return url


def list_urls_for_user(db: Session, user: User) -> list[Url]:
    query = db.query(Url)
    if not is_super_admin(user):
        query = query.filter(Url.user_id == user.id)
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
