import asyncio
from typing import Optional

from fastapi import APIRouter, Depends

from app.dependencies.services import get_cloaking_service
from app.dependencies.subscription import require_tool_access
from app.models import User
from app.schemas.cloaking import CloakingScanResponse
from app.services.cloaking import CloakingService

router = APIRouter(prefix="/cloaking", tags=["CloakingChecker"])


@router.get("/scan", response_model=CloakingScanResponse)
async def scan(
    url: str,
    user_agent: Optional[str] = None,
    referrer: Optional[str] = None,
    js: Optional[str] = None,
    _user: User = Depends(require_tool_access("cloaking")),
    service: CloakingService = Depends(get_cloaking_service),
):
    """Detect SEO cloaking by comparing page content across user-agents, referrers, and JS."""
    return await asyncio.to_thread(
        service.scan,
        url,
        user_agent=user_agent,
        referrer=referrer,
        js=js,
    )
