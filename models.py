from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import relationship
from database import Base


class Url(Base):
    __tablename__ = "urls"

    id = Column(Integer, primary_key=True, index=True)
    original_url = Column(String, nullable=False)
    short_code = Column(String, unique=True, index=True, nullable=False)
    clicks = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
    expires_at = Column(DateTime(timezone=True), nullable=True, default=None)
    is_active = Column(Boolean, default=True, nullable=False)

    click_events = relationship(
        "Click",
        back_populates="url",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Url {self.original_url}>"


class Click(Base):
    __tablename__ = "clicks"

    id = Column(Integer, primary_key=True, index=True)
    url_id = Column(Integer, ForeignKey("urls.id"), nullable=False, index=True)
    country_code = Column(String, nullable=True)
    region = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)
    referer = Column(String, nullable=True)
    clicked_at = Column(DateTime(timezone=True), server_default=func.now())

    url = relationship("Url", back_populates="click_events")


class QRCode(Base):
    __tablename__ = "qr_codes"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(String, nullable=False)
    image_path = Column(String, nullable=False)
    downloads = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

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
