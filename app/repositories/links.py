from sqlalchemy import Row
from sqlalchemy.orm import Session

from app.models import Click, ShortLink


class LinkRepository:
    """Short links and their clicks.

    `owner_id` limits a query to one user's links; None means everyone's.
    """

    def __init__(self, db: Session):
        self.db = db

    def _owned(self, owner_id: int | None):
        query = self.db.query(ShortLink)
        return query if owner_id is None else query.filter(ShortLink.user_id == owner_id)

    def list_all(self, owner_id: int | None) -> list[ShortLink]:
        return self._owned(owner_id).all()

    def get_by_code(self, short_code: str, owner_id: int | None = None) -> ShortLink | None:
        return self._owned(owner_id).filter(ShortLink.short_code == short_code).first()

    def code_exists(self, short_code: str) -> bool:
        query = self.db.query(ShortLink.id).filter(ShortLink.short_code == short_code)
        return query.first() is not None

    def assign_unowned(self, user_id: int) -> None:
        self.db.query(ShortLink).filter(ShortLink.user_id.is_(None)).update(
            {ShortLink.user_id: user_id}, synchronize_session=False
        )
        self.db.commit()

    def add_click(self, link: ShortLink, **values) -> None:
        link.clicks = ShortLink.clicks + 1  # in SQL, so simultaneous clicks all count
        self.db.add(Click(short_link_id=link.id, **values))
        self.db.commit()

    def click_rows(self, link_id: int) -> list[Row]:
        """The columns the statistics need, for every click on a link."""
        return (
            self.db.query(
                Click.ip_address,
                Click.country_code,
                Click.city,
                Click.user_agent,
                Click.referer,
                Click.utm_source,
                Click.utm_medium,
                Click.utm_campaign,
                Click.clicked_at,
            )
            .filter(Click.short_link_id == link_id)
            .all()
        )

    def list_clicks(self, link_id: int, limit: int, offset: int) -> tuple[list[Click], int]:
        """One page of clicks, newest first, and the number of clicks in total."""
        query = self.db.query(Click).filter(Click.short_link_id == link_id)
        page = query.order_by(Click.id.desc()).offset(offset).limit(limit).all()
        return page, query.count()

    def save(self, link: ShortLink) -> ShortLink:
        self.db.add(link)
        self.db.commit()
        self.db.refresh(link)
        return link

    def delete(self, link: ShortLink) -> None:
        self.db.delete(link)
        self.db.commit()
