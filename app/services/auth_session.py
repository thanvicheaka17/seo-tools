from fastapi import Response

from app.config import ACCESS_TOKEN_COOKIE_NAME, COOKIE_SECURE
from app.services.jwt_service import create_access_token


def attach_auth_cookie(response: Response, user_id: int) -> dict:
    access_token, expires_at, expires_in = create_access_token(user_id)
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        value=access_token,
        max_age=expires_in,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )
    return {
        "expires_in": expires_in,
        "expires_at": expires_at,
    }
