"""SQLAlchemy tables for MySQL and local SQLite."""

from datetime import UTC, datetime
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String, Text
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now():
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(12), default="user")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))


class TrafficSign(Base):
    __tablename__ = "traffic_signs"
    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    code: Mapped[str] = mapped_column(String(32), index=True)
    yolo_name: Mapped[str] = mapped_column(String(48), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    meaning: Mapped[str] = mapped_column(Text)
    class_id: Mapped[int | None] = mapped_column(Integer, unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    category: Mapped[Category] = relationship(lazy="joined")
    image: Mapped["TrafficSignImage | None"] = relationship(
        lazy="joined", cascade="all, delete-orphan", passive_deletes=True,
    )


class TrafficSignImage(Base):
    __tablename__ = "traffic_sign_images"
    sign_id: Mapped[int] = mapped_column(ForeignKey("traffic_signs.id", ondelete="CASCADE"), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary().with_variant(MEDIUMBLOB(), "mysql", "mariadb"), deferred=True)


class DetectionSession(Base):
    __tablename__ = "detections"
    __table_args__ = (Index("ix_detections_owner_date", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(12))
    filename: Mapped[str] = mapped_column(String(255))
    mode: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    details: Mapped[list["DetectionDetail"]] = relationship(cascade="all, delete-orphan", passive_deletes=True, lazy="selectin")


class DetectionDetail(Base):
    __tablename__ = "detection_details"
    id: Mapped[int] = mapped_column(primary_key=True)
    detection_id: Mapped[int] = mapped_column(ForeignKey("detections.id", ondelete="CASCADE"), index=True)
    sign_id: Mapped[int | None] = mapped_column(ForeignKey("traffic_signs.id", ondelete="SET NULL"))
    code: Mapped[str] = mapped_column(String(48))
    name: Mapped[str] = mapped_column(String(160))
    score: Mapped[float] = mapped_column(Float)
    box: Mapped[list[int]] = mapped_column(JSON)
