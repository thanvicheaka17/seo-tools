from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_user
from app.services.subscription_service import user_can_access_tool
from database import get_db
from models import User


def require_tool_access(tool_id: str):
    def _dependency(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if not user_can_access_tool(db, user, tool_id):
            raise HTTPException(
                status_code=403,
                detail=f"Your plan does not include access to this tool. Upgrade to Pro to unlock all tools.",
            )
        return user

    return _dependency
