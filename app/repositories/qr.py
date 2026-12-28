from sqlalchemy.orm import Session

from app.models import QRAnalytics, QRCode


class QRRepository:
    """QR codes and their scans.

    `owner_id` limits a query to one user's codes; None means everyone's.
    """

    def __init__(self, db: Session):
        self.db = db

    def _owned(self, owner_id: int | None):
        query = self.db.query(QRCode)
        return query if owner_id is None else query.filter(QRCode.user_id == owner_id)

    def list_all(self, owner_id: int | None) -> list[QRCode]:
        return self._owned(owner_id).all()

    def get(self, qr_id: int, owner_id: int | None = None) -> QRCode | None:
        return self._owned(owner_id).filter(QRCode.id == qr_id).first()

    def assign_unowned(self, user_id: int) -> None:
        self.db.query(QRCode).filter(QRCode.user_id.is_(None)).update(
            {QRCode.user_id: user_id}, synchronize_session=False
        )
        self.db.commit()

    def add_event(self, qr: QRCode, ip: str | None, country: str | None, *, download: bool) -> None:
        self.db.add(QRAnalytics(qr_id=qr.id, ip=ip, country=country))
        if download:
            qr.downloads += 1
        self.db.commit()

    def list_events(self, qr_id: int) -> list[QRAnalytics]:
        return self.db.query(QRAnalytics).filter(QRAnalytics.qr_id == qr_id).all()

    def save(self, qr: QRCode) -> QRCode:
        self.db.add(qr)
        self.db.commit()
        self.db.refresh(qr)
        return qr

    def delete(self, qr: QRCode) -> None:
        self.db.delete(qr)
        self.db.commit()
