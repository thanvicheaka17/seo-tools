from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import ROLE_SUPER_ADMIN
from app.dependencies.auth import get_current_user
from app.dependencies.roles import require_super_admin
from app.services.auth_service import user_to_dict
from app.services.subscription_service import assign_user_plan
from app.services.user_service import (
    create_user,
    deactivate_user,
    get_user,
    list_users,
    update_user,
)
from database import get_db
from models import User
from schemas.user import UserCreate, UserDetailResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


def _user_detail(user: User) -> dict:
    return {
        **user_to_dict(user),
        "is_active": user.is_active,
    }


@router.get("", response_model=list[UserDetailResponse])
@router.get("/all", response_model=list[UserDetailResponse], include_in_schema=False)  # browser address; the bare path is a page
def get_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_super_admin),
):
    return [_user_detail(user) for user in list_users(db)]


@router.get("/{user_id}", response_model=UserDetailResponse)
def get_user_by_id(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.id != user_id and current_user.role != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Access denied")

    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return _user_detail(user)


@router.post("", response_model=UserDetailResponse, status_code=201)
@router.post("/all", response_model=UserDetailResponse, status_code=201, include_in_schema=False)  # browser address; the bare path is a page
def create_user_account(
    data: UserCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_super_admin),
):
    try:
        user = create_user(
            db,
            data.email,
            data.password,
            data.full_name,
            data.role,
        )
        assign_user_plan(db, user, data.plan_slug or "free")
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return _user_detail(user)


@router.patch("/{user_id}", response_model=UserDetailResponse)
def update_user_account(
    user_id: int,
    data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    is_self = current_user.id == user_id
    is_admin = current_user.role == ROLE_SUPER_ADMIN

    if not is_self and not is_admin:
        raise HTTPException(status_code=403, detail="Access denied")

    fields_set = set(data.model_fields_set)
    if is_self and not is_admin:
        allowed = {"full_name"}
        if fields_set - allowed:
            raise HTTPException(status_code=403, detail="Staff can only update their profile name")

    try:
        user = update_user(
            db,
            user,
            full_name=data.full_name,
            role=data.role,
            is_active=data.is_active,
            password=data.password,
            fields_set=fields_set,
        )
        if "plan_slug" in fields_set and data.plan_slug and is_admin:
            assign_user_plan(db, user, data.plan_slug)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _user_detail(user)


@router.delete("/{user_id}")
def delete_user_account(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_super_admin),
):
    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    try:
        deactivate_user(db, user, admin)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"message": "User deactivated"}
