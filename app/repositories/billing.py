from sqlalchemy.orm import Session

from app.models import Plan, Subscription, User


class PlanRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_active(self) -> list[Plan]:
        return self.db.query(Plan).filter(Plan.is_active.is_(True)).order_by(Plan.sort_order).all()

    def get_active(self, slug: str) -> Plan | None:
        return self.db.query(Plan).filter(Plan.slug == slug, Plan.is_active.is_(True)).first()

    def upsert(self, slug: str, **values) -> None:
        plan = self.db.query(Plan).filter(Plan.slug == slug).first() or Plan(slug=slug)
        for name, value in values.items():
            setattr(plan, name, value)
        self.save(plan)

    def save(self, plan: Plan) -> Plan:
        self.db.add(plan)
        self.db.commit()
        self.db.refresh(plan)
        return plan


class SubscriptionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_for_user(self, user_id: int) -> Subscription | None:
        return self.db.query(Subscription).filter(Subscription.user_id == user_id).first()

    def create(self, user_id: int, plan_id: int) -> Subscription:
        return self.save(Subscription(user_id=user_id, plan_id=plan_id, status="active"))

    def list_users_without(self) -> list[User]:
        return self.db.query(User).filter(~User.subscription.has()).all()

    def save(self, subscription: Subscription) -> Subscription:
        self.db.add(subscription)
        self.db.commit()
        self.db.refresh(subscription)
        return subscription
