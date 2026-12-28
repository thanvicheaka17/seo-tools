from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.services.billing.subscriptions import user_can_access_tool


def require_tool_access(tool_id: str):
    def _dependency(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if not user_can_access_tool(db, user, tool_id):
            raise HTTPException(
                status_code=403,
                detail="Your plan does not include access to this tool. Upgrade to Pro to unlock all tools.",
            )
        return user

    return _dependency
