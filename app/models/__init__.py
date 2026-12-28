"""Importing this package registers every table on ``Base.metadata``."""

from app.models.billing import Plan, Subscription
from app.models.link import Click, ShortLink
from app.models.qr import QRAnalytics, QRCode
from app.models.user import User

__all__ = ["Click", "Plan", "QRAnalytics", "QRCode", "ShortLink", "Subscription", "User"]
