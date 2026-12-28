"""Creates the service a route asks for: `service: LinkService = Depends(get_link_service)`."""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.amp.service import AmpService
from app.services.auth.service import AuthService
from app.services.billing.stripe import StripeService
from app.services.billing.subscriptions import SubscriptionService
from app.services.cloaking import CloakingService
from app.services.clone.service import CloneService
from app.services.ip_checker import IPCheckerService
from app.services.links import LinkService
from app.services.qr import QRService
from app.services.users import UserService


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(db)


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    return UserService(db)


def get_subscription_service(db: Session = Depends(get_db)) -> SubscriptionService:
    return SubscriptionService(db)


def get_stripe_service(db: Session = Depends(get_db)) -> StripeService:
    return StripeService(db)


def get_link_service(db: Session = Depends(get_db)) -> LinkService:
    return LinkService(db)


def get_qr_service(db: Session = Depends(get_db)) -> QRService:
    return QRService(db)


# These keep their data in files or memory, or have none, so they need no database.


def get_clone_service() -> CloneService:
    return CloneService()


def get_amp_service() -> AmpService:
    return AmpService()


def get_cloaking_service() -> CloakingService:
    return CloakingService()


def get_ip_checker_service() -> IPCheckerService:
    return IPCheckerService()
