from sqlalchemy.orm import Session

from app.core.config import ADMIN_EMAIL, ADMIN_PASSWORD, ROLE_STAFF, ROLE_SUPER_ADMIN
from app.core.security import verify_password
from app.models import User
from app.repositories.users import UserRepository, normalize_email
from app.services.auth.google import exchange_google_code, fetch_google_profile
from app.services.billing.subscriptions import SubscriptionService
from app.services.users import UserService, user_to_dict


class AuthService:
    """Registration and login. Raises ValueError if an account can't be created."""

    def __init__(self, db: Session):
        self.repository = UserRepository(db)
        self.user_service = UserService(db)
        self.subscription_service = SubscriptionService(db)

    def authenticate(self, email: str, password: str) -> User | None:
        user = self.repository.get_by_email(email)
        # Google accounts have no password.
        if not user or not user.is_active or not user.hashed_password:
            return None
        return user if verify_password(password, user.hashed_password) else None

    def register(self, email: str, password: str, full_name: str | None = None) -> User:
        user = self.user_service.create_user(email, password, full_name)
        self.subscription_service.ensure_subscription(user)
        return user

    def login_with_google(self, code: str) -> User:
        """Finish a Google login with the code Google sent to the callback."""
        token_data = exchange_google_code(code)
        profile = fetch_google_profile(token_data["access_token"])
        user = self._get_or_create_google_user(
            google_id=profile["sub"],
            email=profile["email"],
            full_name=profile.get("name"),
        )
        self.subscription_service.ensure_subscription(user)
        return user

    def _get_or_create_google_user(self, google_id: str, email: str, full_name: str | None) -> User:
        user = self.repository.get_by_google_id(google_id)
        if user:
            return user

        user = self.repository.get_by_email(email)
        if user:
            if user.google_id and user.google_id != google_id:
                raise ValueError("Email linked to another Google account")
            user.google_id = google_id
            user.auth_provider = "google"
            if full_name and not user.full_name:
                user.full_name = full_name
            return self.repository.save(user)

        return self.repository.save(
            User(
                email=normalize_email(email),
                google_id=google_id,
                auth_provider="google",
                full_name=full_name,
                hashed_password="",
                role=ROLE_STAFF,
                is_active=True,
            )
        )

    def session_info(self, user: User) -> dict:
        return {
            "user": user_to_dict(user),
            "subscription": self.subscription_service.describe(user),
        }

    def seed_admin(self) -> None:
        """Create the admin from the settings, or give an existing user the role."""
        user = self.repository.get_by_email(ADMIN_EMAIL)
        if not user:
            self.user_service.create_user(ADMIN_EMAIL, ADMIN_PASSWORD, role=ROLE_SUPER_ADMIN)
        elif user.role != ROLE_SUPER_ADMIN:
            user.role = ROLE_SUPER_ADMIN
            self.repository.save(user)
