from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PlanResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    slug: str
    name: str
    description: str | None = None
    price_cents: int = Field(serialization_alias="priceCents")
    billing_interval: str = Field(serialization_alias="billingInterval")
    tools: list[str]
    sort_order: int = Field(serialization_alias="sortOrder")


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    plan_slug: str = Field(serialization_alias="planSlug")
    plan_name: str = Field(serialization_alias="planName")
    status: str
    started_at: datetime | None = Field(serialization_alias="startedAt")
    expires_at: datetime | None = Field(serialization_alias="expiresAt")
    cancelled_at: datetime | None = Field(serialization_alias="cancelledAt")
    accessible_tools: list[str] = Field(serialization_alias="accessibleTools")
    stripe_managed: bool = Field(serialization_alias="stripeManaged")


class SubscribeRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    plan_slug: str = Field(alias="planSlug")


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    plan_slug: str = Field(alias="planSlug")


class CheckoutResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    checkout_url: str = Field(serialization_alias="checkoutUrl")


class BillingPortalResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    portal_url: str = Field(serialization_alias="portalUrl")


class StripeConfigResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    enabled: bool
    publishable_key: str = Field(serialization_alias="publishableKey")
