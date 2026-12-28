from fastapi import Depends, HTTPException

from app.dependencies.auth import get_current_user
from app.dependencies.services import get_subscription_service
from app.models import User
from app.services.billing.subscriptions import SubscriptionService


def require_tool_access(tool_id: str):
    def _dependency(
        user: User = Depends(get_current_user),
        subscriptions: SubscriptionService = Depends(get_subscription_service),
    ) -> User:
        if not subscriptions.can_access_tool(user, tool_id):
            raise HTTPException(
                status_code=403,
                detail="Your plan does not include access to this tool. Upgrade to Pro to unlock all tools.",
            )
        return user

    return _dependency
