import logging

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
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
from app.services.billing.stripe import (
    create_billing_portal_session,
    create_checkout_session,
    handle_stripe_webhook,
    is_stripe_configured,
    stripe_publishable_key,
    sync_subscription_from_stripe,
)
from app.services.billing.subscriptions import (
    cancel_subscription,
    list_active_plans,
    plan_to_dict,
    subscribe_user,
    subscription_to_dict,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Subscriptions"])


@router.get("/plans", response_model=list[PlanResponse])
def get_plans(db: Session = Depends(get_db)):
    return [plan_to_dict(plan) for plan in list_active_plans(db)]


@router.get("/subscriptions/stripe/config", response_model=StripeConfigResponse)
def stripe_config():
    return {
        "enabled": is_stripe_configured(),
        "publishable_key": stripe_publishable_key(),
    }


@router.get("/subscriptions/me", response_model=SubscriptionResponse)
def get_my_subscription(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return subscription_to_dict(db, user)


@router.post("/subscriptions/checkout", response_model=CheckoutResponse)
def checkout(
    data: CheckoutRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        checkout_url = create_checkout_session(db, user, data.plan_slug)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"checkout_url": checkout_url}


@router.post("/subscriptions/portal", response_model=BillingPortalResponse)
def billing_portal(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        portal_url = create_billing_portal_session(db, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"portal_url": portal_url}


@router.post("/subscriptions/subscribe", response_model=SubscriptionResponse)
def subscribe(
    data: SubscribeRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        subscribe_user(db, user, data.plan_slug)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return subscription_to_dict(db, user)


@router.post("/subscriptions/sync", response_model=SubscriptionResponse)
def sync_subscription(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        sync_subscription_from_stripe(db, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return subscription_to_dict(db, user)


@router.post("/subscriptions/cancel", response_model=SubscriptionResponse)
def cancel(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        cancel_subscription(db, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except stripe.StripeError as exc:
        logger.exception("Stripe cancellation failed for user %s", user.id)
        raise HTTPException(
            status_code=502, detail="Could not cancel with Stripe. Please try again."
        ) from exc
    return subscription_to_dict(db, user)


@router.post("/webhooks/stripe", include_in_schema=False)
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    signature = request.headers.get("stripe-signature")
    try:
        handle_stripe_webhook(db, payload, signature)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid Stripe webhook") from exc
    return {"received": True}
