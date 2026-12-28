import logging

import stripe
from sqlalchemy.orm import Session

from app.core.config import ADMIN_EMAIL
from app.repositories.links import LinkRepository
from app.repositories.qr import QRRepository
from app.repositories.users import UserRepository
from app.services.auth.service import AuthService
from app.services.billing.stripe import StripeService
from app.services.billing.subscriptions import SubscriptionService

logger = logging.getLogger(__name__)


def prepare_data(db: Session) -> None:
    """Fill in what the app expects to find in its tables. Runs on every start."""
    AuthService(db).seed_admin()
    SubscriptionService(db).seed_plans()
    try:
        StripeService(db).sync_prices()
    except stripe.StripeError:
        logger.exception("Could not check the Pro price in Stripe; keeping the saved one")
    SubscriptionService(db).backfill()
    _assign_unowned_items(db)


def _assign_unowned_items(db: Session) -> None:
    """Give links and QR codes from before user accounts to the admin."""
    users = UserRepository(db)
    owner = users.get_super_admin(ADMIN_EMAIL) or users.get_first()
    if owner:
        LinkRepository(db).assign_unowned(owner.id)
        QRRepository(db).assign_unowned(owner.id)
