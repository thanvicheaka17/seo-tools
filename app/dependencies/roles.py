from fastapi import Depends, HTTPException

from app.dependencies.auth import get_current_user
from app.services.roles import is_super_admin
from models import User


def require_super_admin(user: User = Depends(get_current_user)) -> User:
    if not is_super_admin(user):
        raise HTTPException(status_code=403, detail="Super admin access required")
    return user
