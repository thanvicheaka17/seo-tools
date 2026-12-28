import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from app.core.config import (
    ACCESS_TOKEN_COOKIE_NAME,
    COOKIE_SECURE,
    OAUTH_STATE_COOKIE_NAME,
    PUBLIC_APP_URL,
)
from app.dependencies.auth import get_optional_user
from app.dependencies.services import get_auth_service
from app.models import User
from app.schemas.auth import (
    GoogleOAuthStatus,
    LoginRequest,
    LoginResponse,
    MeResponse,
    RegisterRequest,
)
from app.services.auth.google import build_google_auth_url, is_google_oauth_configured
from app.services.auth.service import AuthService
from app.services.auth.session import attach_auth_cookie

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=LoginResponse)
def register(
    data: RegisterRequest, response: Response, service: AuthService = Depends(get_auth_service)
):
    try:
        user = service.register(data.email, data.password, data.full_name)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"success": True, **attach_auth_cookie(response, user.id)}


@router.post("/login", response_model=LoginResponse)
def login(data: LoginRequest, response: Response, service: AuthService = Depends(get_auth_service)):
    user = service.authenticate(data.email, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {"success": True, **attach_auth_cookie(response, user.id)}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
    )
    return {"message": "Logged out"}


@router.post("/refresh", response_model=LoginResponse)
def refresh_session(response: Response, user: User | None = Depends(get_optional_user)):
    """Renew the access-token cookie while the current session is still valid."""
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"success": True, **attach_auth_cookie(response, user.id)}


@router.get("/me", response_model=MeResponse)
def me(
    response: Response,
    user: User | None = Depends(get_optional_user),
    service: AuthService = Depends(get_auth_service),
):
    if not user:
        return {"user": None, "subscription": None}
    # Sliding session: extend cookie lifetime on activity
    attach_auth_cookie(response, user.id)
    return service.session_info(user)


@router.get("/google/enabled", response_model=GoogleOAuthStatus)
def google_enabled():
    return {"enabled": is_google_oauth_configured()}


@router.get("/google/login")
def google_login():
    if not is_google_oauth_configured():
        raise HTTPException(status_code=503, detail="Google login is not configured")

    state = secrets.token_urlsafe(32)
    redirect = RedirectResponse(build_google_auth_url(state), status_code=302)
    redirect.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value=state,
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )
    return redirect


@router.get("/google/callback")
def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    service: AuthService = Depends(get_auth_service),
):
    if error:
        return RedirectResponse(f"{PUBLIC_APP_URL}/login?error=google_denied")

    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth parameters")

    stored_state = request.cookies.get(OAUTH_STATE_COOKIE_NAME)
    if not stored_state or stored_state != state:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")

    try:
        user = service.login_with_google(code)
    except ValueError:
        return RedirectResponse(f"{PUBLIC_APP_URL}/login?error=email_already_linked")
    except Exception:
        return RedirectResponse(f"{PUBLIC_APP_URL}/login?error=google_failed")

    redirect = RedirectResponse(f"{PUBLIC_APP_URL}/", status_code=302)
    redirect.delete_cookie(key=OAUTH_STATE_COOKIE_NAME, path="/")
    attach_auth_cookie(redirect, user.id)
    return redirect
