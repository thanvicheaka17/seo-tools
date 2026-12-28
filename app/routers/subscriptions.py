import logging

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.config import STRIPE_ENABLED, STRIPE_PUBLISHABLE_KEY
from app.dependencies.auth import get_current_user
from app.dependencies.services import get_stripe_service, get_subscription_service
from app.models import User
from app.schemas.subscription import (
    BillingPortalResponse,
    CheckoutRequest,
    CheckoutResponse,
    PlanResponse,
    StripeConfigResponse,
    SubscribeRequest,
    SubscriptionResponse,
)
from app.services.billing.stripe import StripeService
from app.services.billing.subscriptions import SubscriptionService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Subscriptions"])


@router.get("/plans", response_model=list[PlanResponse])
def get_plans(subscriptions: SubscriptionService = Depends(get_subscription_service)):
    return subscriptions.list_plans()


@router.get("/subscriptions/stripe/config", response_model=StripeConfigResponse)
def stripe_config():
    return {
        "enabled": STRIPE_ENABLED,
        "publishable_key": STRIPE_PUBLISHABLE_KEY,
    }


@router.get("/subscriptions/me", response_model=SubscriptionResponse)
def get_my_subscription(
    subscriptions: SubscriptionService = Depends(get_subscription_service),
    user: User = Depends(get_current_user),
):
    return subscriptions.describe(user)


@router.post("/subscriptions/checkout", response_model=CheckoutResponse)
def checkout(
    data: CheckoutRequest,
    stripe_service: StripeService = Depends(get_stripe_service),
    user: User = Depends(get_current_user),
):
    try:
        checkout_url = stripe_service.create_checkout(user, data.plan_slug)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"checkout_url": checkout_url}


@router.post("/subscriptions/portal", response_model=BillingPortalResponse)
def billing_portal(
    stripe_service: StripeService = Depends(get_stripe_service),
    user: User = Depends(get_current_user),
):
    try:
        portal_url = stripe_service.create_portal(user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"portal_url": portal_url}


@router.post("/subscriptions/subscribe", response_model=SubscriptionResponse)
def subscribe(
    data: SubscribeRequest,
    subscriptions: SubscriptionService = Depends(get_subscription_service),
    user: User = Depends(get_current_user),
):
    try:
        subscriptions.subscribe(user, data.plan_slug)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return subscriptions.describe(user)


@router.post("/subscriptions/sync", response_model=SubscriptionResponse)
def sync_subscription(
    subscriptions: SubscriptionService = Depends(get_subscription_service),
    stripe_service: StripeService = Depends(get_stripe_service),
    user: User = Depends(get_current_user),
):
    try:
        stripe_service.sync(user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return subscriptions.describe(user)


@router.post("/subscriptions/cancel", response_model=SubscriptionResponse)
def cancel(
    subscriptions: SubscriptionService = Depends(get_subscription_service),
    stripe_service: StripeService = Depends(get_stripe_service),
    user: User = Depends(get_current_user),
):
    try:
        stripe_service.cancel(user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except stripe.StripeError as exc:
        logger.exception("Stripe cancellation failed for user %s", user.id)
        raise HTTPException(
            status_code=502, detail="Could not cancel with Stripe. Please try again."
        ) from exc
    return subscriptions.describe(user)


@router.post("/webhooks/stripe", include_in_schema=False)
async def stripe_webhook(
    request: Request, stripe_service: StripeService = Depends(get_stripe_service)
):
    payload = await request.body()
    signature = request.headers.get("stripe-signature")
    try:
        stripe_service.handle_webhook(payload, signature)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid Stripe webhook") from exc
    return {"received": True}
