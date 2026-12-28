from fastapi import APIRouter, Depends, HTTPException

from app.core.config import PLAN_FREE, ROLE_SUPER_ADMIN
from app.dependencies.auth import get_current_user
from app.dependencies.roles import require_super_admin
from app.dependencies.services import get_user_service
from app.models import User
from app.schemas.user import UserCreate, UserDetailResponse, UserUpdate
from app.services.users import UserService, user_to_dict

router = APIRouter(prefix="/users", tags=["Users"])


def _user_or_404(user_id: int, service: UserService) -> User:
    user = service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get(
    "", response_model=list[UserDetailResponse], include_in_schema=False
)  # a page in the browser
@router.get("/all", response_model=list[UserDetailResponse])
def get_users(
    service: UserService = Depends(get_user_service),
    _admin: User = Depends(require_super_admin),
):
    return [user_to_dict(user) for user in service.list_users()]


@router.get("/{user_id}", response_model=UserDetailResponse)
def get_user_by_id(
    user_id: int,
    service: UserService = Depends(get_user_service),
    current_user: User = Depends(get_current_user),
):
    if current_user.id != user_id and current_user.role != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Access denied")

    user = _user_or_404(user_id, service)

    return user_to_dict(user)


@router.post(
    "", response_model=UserDetailResponse, status_code=201, include_in_schema=False
)  # a page in the browser
@router.post("/all", response_model=UserDetailResponse, status_code=201)
def create_user_account(
    data: UserCreate,
    service: UserService = Depends(get_user_service),
    _admin: User = Depends(require_super_admin),
):
    try:
        user = service.create_user(
            data.email,
            data.password,
            data.full_name,
            data.role,
            data.plan_slug or PLAN_FREE,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return user_to_dict(user)


@router.patch("/{user_id}", response_model=UserDetailResponse)
def update_user_account(
    user_id: int,
    data: UserUpdate,
    service: UserService = Depends(get_user_service),
    current_user: User = Depends(get_current_user),
):
    user = _user_or_404(user_id, service)

    is_self = current_user.id == user_id
    is_admin = current_user.role == ROLE_SUPER_ADMIN

    if not is_self and not is_admin:
        raise HTTPException(status_code=403, detail="Access denied")

    changes = data.model_dump(exclude_unset=True)
    if not is_admin and set(changes) - {"full_name"}:
        raise HTTPException(status_code=403, detail="Staff can only update their profile name")

    try:
        user = service.update_user(user, changes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return user_to_dict(user)


@router.delete("/{user_id}")
def delete_user_account(
    user_id: int,
    service: UserService = Depends(get_user_service),
    admin: User = Depends(require_super_admin),
):
    user = _user_or_404(user_id, service)

    try:
        service.deactivate_user(user, admin)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"message": "User deactivated"}
