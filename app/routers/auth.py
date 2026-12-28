import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import OAUTH_STATE_COOKIE_NAME, PUBLIC_APP_URL
from app.db.session import get_db
from app.dependencies.auth import get_optional_user
from app.schemas.auth import (
    GoogleOAuthStatus,
    LoginRequest,
    LoginResponse,
    MeResponse,
    RegisterRequest,
)
from app.services.auth.google import (
    build_google_auth_url,
    exchange_google_code,
    fetch_google_profile,
    is_google_oauth_configured,
)
from app.services.auth.service import (
    authenticate_user,
    get_or_create_google_user,
    register_user,
    user_to_dict,
)
from app.services.auth.session import attach_auth_cookie
from app.services.billing.subscriptions import ensure_user_subscription, subscription_to_dict

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=LoginResponse)
def register(data: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    try:
        user = register_user(db, data.email, data.password, data.full_name)
        ensure_user_subscription(db, user)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"success": True, **attach_auth_cookie(response, user.id)}


@router.post("/login", response_model=LoginResponse)
def login(data: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = authenticate_user(db, data.email, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {"success": True, **attach_auth_cookie(response, user.id)}


@router.post("/logout")
def logout(response: Response):
    from app.core.config import ACCESS_TOKEN_COOKIE_NAME, COOKIE_SECURE

    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
    )
    return {"message": "Logged out"}


@router.post("/refresh", response_model=LoginResponse)
def refresh_session(request: Request, response: Response, db: Session = Depends(get_db)):
    """Renew the access-token cookie while the current session is still valid."""
    user = get_optional_user(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"success": True, **attach_auth_cookie(response, user.id)}


@router.get("/me", response_model=MeResponse)
def me(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    user = get_optional_user(request, db)
    if not user:
        return {"user": None, "subscription": None}
    # Sliding session: extend cookie lifetime on activity
    attach_auth_cookie(response, user.id)
    return {
        "user": user_to_dict(user),
        "subscription": subscription_to_dict(db, user),
    }


@router.get("/google/enabled", response_model=GoogleOAuthStatus)
def google_enabled():
    return {"enabled": is_google_oauth_configured()}


@router.get("/google/login")
def google_login():
    if not is_google_oauth_configured():
        raise HTTPException(status_code=503, detail="Google login is not configured")

    from app.core.config import COOKIE_SECURE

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
    db: Session = Depends(get_db),
):
    if error:
        return RedirectResponse(f"{PUBLIC_APP_URL}/login?error=google_denied")

    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth parameters")

    stored_state = request.cookies.get(OAUTH_STATE_COOKIE_NAME)
    if not stored_state or stored_state != state:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")

    try:
        token_data = exchange_google_code(code)
        profile = fetch_google_profile(token_data["access_token"])
        user = get_or_create_google_user(
            db,
            google_id=profile["sub"],
            email=profile["email"],
            full_name=profile.get("name"),
        )
        ensure_user_subscription(db, user)
    except ValueError:
        return RedirectResponse(f"{PUBLIC_APP_URL}/login?error=email_already_linked")
    except Exception:
        return RedirectResponse(f"{PUBLIC_APP_URL}/login?error=google_failed")

    redirect = RedirectResponse(f"{PUBLIC_APP_URL}/", status_code=302)
    redirect.delete_cookie(key=OAUTH_STATE_COOKIE_NAME, path="/")
    attach_auth_cookie(redirect, user.id)
    return redirect
