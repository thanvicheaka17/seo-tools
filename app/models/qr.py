"""QR codes and their scans."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import relationship

from app.db.base import Base


class QRCode(Base):
    __tablename__ = "qr_codes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    content = Column(String, nullable=False)
    image_path = Column(String, nullable=False)
    downloads = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="qr_codes")
    analytics_events = relationship(
        "QRAnalytics",
        back_populates="qr_code",
        cascade="all, delete-orphan",
    )


class QRAnalytics(Base):
    __tablename__ = "qr_analytics"

    id = Column(Integer, primary_key=True, index=True)
    qr_id = Column(Integer, ForeignKey("qr_codes.id"), nullable=False, index=True)
    ip = Column(String, nullable=True)
    country = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    qr_code = relationship("QRCode", back_populates="analytics_events")
