from sqlalchemy.orm import Session

from app.core.config import ADMIN_EMAIL, ROLE_STAFF, ROLE_SUPER_ADMIN
from app.core.security import hash_password
from app.models import User

ALLOWED_ROLES = {ROLE_SUPER_ADMIN, ROLE_STAFF}


def list_users(db: Session) -> list[User]:
    return db.query(User).order_by(User.created_at.desc()).all()


def get_user(db: Session, user_id: int) -> User | None:
    return db.query(User).filter(User.id == user_id).first()


def create_user(
    db: Session,
    email: str,
    password: str,
    full_name: str | None = None,
    role: str = ROLE_STAFF,
) -> User:
    if role not in ALLOWED_ROLES:
        raise ValueError("Invalid role")

    normalized = email.strip().lower()
    existing = db.query(User).filter(User.email == normalized).first()
    if existing:
        raise ValueError("Email already registered")

    user = User(
        email=normalized,
        hashed_password=hash_password(password),
        auth_provider="local",
        full_name=full_name,
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def is_protected_admin(user: User) -> bool:
    return user.email == ADMIN_EMAIL.strip().lower()


def update_user(
    db: Session,
    user: User,
    *,
    full_name: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    password: str | None = None,
    fields_set: set[str],
) -> User:
    protected = is_protected_admin(user)

    if "full_name" in fields_set:
        user.full_name = full_name

    if "role" in fields_set and role is not None:
        if role not in ALLOWED_ROLES:
            raise ValueError("Invalid role")
        if protected and role != ROLE_SUPER_ADMIN:
            raise ValueError("Cannot change role of the default admin")
        user.role = role

    if "is_active" in fields_set and is_active is not None:
        if protected and not is_active:
            raise ValueError("Cannot deactivate the default admin")
        user.is_active = is_active

    if "password" in fields_set and password:
        user.hashed_password = hash_password(password)

    db.commit()
    db.refresh(user)
    return user


def deactivate_user(db: Session, user: User, actor: User) -> None:
    if user.id == actor.id:
        raise ValueError("Cannot deactivate your own account")
    if is_protected_admin(user):
        raise ValueError("Cannot deactivate the default admin")

    user.is_active = False
    db.commit()
