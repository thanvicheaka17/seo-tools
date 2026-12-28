from sqlalchemy.orm import Session

from app.core.config import ROLE_SUPER_ADMIN
from app.models import User


def normalize_email(email: str) -> str:
    return email.strip().lower()


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_all(self) -> list[User]:
        """Newest first."""
        return self.db.query(User).order_by(User.created_at.desc()).all()

    def get(self, user_id: int) -> User | None:
        return self.db.query(User).filter(User.id == user_id).first()

    def get_active(self, user_id: int) -> User | None:
        return self.db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()

    def get_by_email(self, email: str) -> User | None:
        return self.db.query(User).filter(User.email == normalize_email(email)).first()

    def get_by_google_id(self, google_id: str) -> User | None:
        return self.db.query(User).filter(User.google_id == google_id).first()

    def get_by_stripe_customer(self, customer_id: str) -> User | None:
        return self.db.query(User).filter(User.stripe_customer_id == customer_id).first()

    def get_super_admin(self, email: str) -> User | None:
        return (
            self.db.query(User)
            .filter(User.email == normalize_email(email), User.role == ROLE_SUPER_ADMIN)
            .first()
        )

    def get_first(self) -> User | None:
        return self.db.query(User).order_by(User.id).first()

    def save(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user
