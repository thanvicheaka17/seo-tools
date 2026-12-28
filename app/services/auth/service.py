from sqlalchemy.orm import Session

from app.core.config import ADMIN_EMAIL, ADMIN_PASSWORD, ROLE_STAFF, ROLE_SUPER_ADMIN
from app.core.security import hash_password, verify_password
from app.models import User


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not user or not user.is_active:
        return None
    if not user.hashed_password:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def register_user(db: Session, email: str, password: str, full_name: str | None = None) -> User:
    normalized = email.strip().lower()
    existing = db.query(User).filter(User.email == normalized).first()
    if existing:
        raise ValueError("Email already registered")

    user = User(
        email=normalized,
        hashed_password=hash_password(password),
        auth_provider="local",
        full_name=full_name,
        role=ROLE_STAFF,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_or_create_google_user(
    db: Session,
    google_id: str,
    email: str,
    full_name: str | None = None,
) -> User:
    user = db.query(User).filter(User.google_id == google_id).first()
    if user:
        return user

    normalized = email.strip().lower()
    existing = db.query(User).filter(User.email == normalized).first()
    if existing:
        if existing.google_id and existing.google_id != google_id:
            raise ValueError("Email linked to another Google account")
        existing.google_id = google_id
        existing.auth_provider = "google"
        if full_name and not existing.full_name:
            existing.full_name = full_name
        db.commit()
        db.refresh(existing)
        return existing

    user = User(
        email=normalized,
        google_id=google_id,
        auth_provider="google",
        full_name=full_name,
        hashed_password="",
        role=ROLE_STAFF,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()


def seed_admin_user(db: Session) -> None:
    email = ADMIN_EMAIL.strip().lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        if existing.role != ROLE_SUPER_ADMIN:
            existing.role = ROLE_SUPER_ADMIN
            db.commit()
        return

    user = User(
        email=email,
        hashed_password=hash_password(ADMIN_PASSWORD),
        auth_provider="local",
        role=ROLE_SUPER_ADMIN,
        is_active=True,
    )
    db.add(user)
    db.commit()


def user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "auth_provider": user.auth_provider,
        "role": user.role,
        "created_at": user.created_at,
    }
