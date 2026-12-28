from app.core.config import ROLE_SUPER_ADMIN


def is_super_admin(user) -> bool:
    return user.role == ROLE_SUPER_ADMIN
