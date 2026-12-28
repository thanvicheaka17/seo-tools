from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import ACCESS_TOKEN_COOKIE_NAME
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User
from app.repositories.users import UserRepository


def extract_access_token(request: Request) -> str | None:
    token = request.cookies.get(ACCESS_TOKEN_COOKIE_NAME)
    if token:
        return token

    authorization = request.headers.get("Authorization")
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()

    return None


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User | None:
    token = extract_access_token(request)
    if not token:
        return None

    user_id = decode_access_token(token)
    if user_id is None:
        return None

    return UserRepository(db).get_active(user_id)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    token = extract_access_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    user_id = decode_access_token(token)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid or expired access token")

    user = UserRepository(db).get_active(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user
