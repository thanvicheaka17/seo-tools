import asyncio
from typing import Optional

from fastapi import APIRouter, Depends

from app.dependencies.subscription import require_tool_access
from app.services.cloaking_service import scan_url
from models import User
from schemas.cloaking import CloakingScanResponse

router = APIRouter(prefix="/cloaking", tags=["CloakingChecker"])


@router.get("/scan", response_model=CloakingScanResponse)
async def scan(
    url: str,
    user_agent: Optional[str] = None,
    referrer: Optional[str] = None,
    js: Optional[str] = None,
    _user: User = Depends(require_tool_access("cloaking")),
):
    """Detect SEO cloaking by comparing page content across user-agents, referrers, and JS."""
    return await asyncio.to_thread(
        scan_url,
        url,
        user_agent=user_agent,
        referrer=referrer,
        js=js,
    )
