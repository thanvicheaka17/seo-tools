from sqlalchemy.orm import Session

from app.core.config import ADMIN_EMAIL, ROLE_STAFF, ROLE_SUPER_ADMIN
from app.core.security import hash_password
from app.models import User
from app.repositories.users import UserRepository, normalize_email
from app.services.billing.subscriptions import SubscriptionService

ALLOWED_ROLES = {ROLE_SUPER_ADMIN, ROLE_STAFF}


def is_protected_admin(user: User) -> bool:
    return user.email == normalize_email(ADMIN_EMAIL)


def user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "auth_provider": user.auth_provider,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at,
    }


class UserService:
    """User accounts, as managed by admins. Raises ValueError for refused changes."""

    def __init__(self, db: Session):
        self.repository = UserRepository(db)
        self.subscription_service = SubscriptionService(db)

    def list_users(self) -> list[User]:
        return self.repository.list_all()

    def get_user(self, user_id: int) -> User | None:
        return self.repository.get(user_id)

    def create_user(
        self,
        email: str,
        password: str,
        full_name: str | None = None,
        role: str = ROLE_STAFF,
        plan_slug: str | None = None,
    ) -> User:
        """Without `plan_slug` the user has no subscription yet."""
        if role not in ALLOWED_ROLES:
            raise ValueError("Invalid role")
        if self.repository.get_by_email(email):
            raise ValueError("Email already registered")

        user = self.repository.save(
            User(
                email=normalize_email(email),
                hashed_password=hash_password(password),
                auth_provider="local",
                full_name=full_name,
                role=role,
                is_active=True,
            )
        )
        if plan_slug:
            self.subscription_service.assign_plan(user, plan_slug)
        return user

    def update_user(self, user: User, changes: dict) -> User:
        """`changes` holds only the fields to change."""
        protected = is_protected_admin(user)

        if "full_name" in changes:
            user.full_name = changes["full_name"]

        role = changes.get("role")
        if role is not None:
            if role not in ALLOWED_ROLES:
                raise ValueError("Invalid role")
            if protected and role != ROLE_SUPER_ADMIN:
                raise ValueError("Cannot change role of the default admin")
            user.role = role

        is_active = changes.get("is_active")
        if is_active is not None:
            if protected and not is_active:
                raise ValueError("Cannot deactivate the default admin")
            user.is_active = is_active

        if changes.get("password"):
            user.hashed_password = hash_password(changes["password"])

        self.repository.save(user)
        if changes.get("plan_slug"):
            self.subscription_service.assign_plan(user, changes["plan_slug"])
        return user

    def deactivate_user(self, user: User, actor: User) -> None:
        if user.id == actor.id:
            raise ValueError("Cannot deactivate your own account")
        if is_protected_admin(user):
            raise ValueError("Cannot deactivate the default admin")

        user.is_active = False
        self.repository.save(user)
