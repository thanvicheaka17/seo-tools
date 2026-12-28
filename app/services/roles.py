from app.core.config import ROLE_SUPER_ADMIN
from app.models import User


def is_super_admin(user: User) -> bool:
    return user.role == ROLE_SUPER_ADMIN


def owner_filter(user: User) -> int | None:
    """`owner_id` for repository queries: admins see everyone's items."""
    return None if is_super_admin(user) else user.id
