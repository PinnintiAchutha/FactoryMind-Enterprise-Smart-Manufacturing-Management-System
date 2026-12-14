"""Notifications, NotificationPreferences, and MLModelRecord ORM models."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, utcnow


class Notification(Base):
    """Operational alert or notification for manufacturing users."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # low_inventory, maintenance, production_delay, quality_failure, order_deadline, system
    severity: Mapped[str] = mapped_column(
        String(24), default="warning", nullable=False, index=True
    )  # info, warning, critical
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="notifications")


class NotificationPreference(Base, TimestampMixin):
    """Per-user alert channel & category preferences."""

    __tablename__ = "notification_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    low_inventory_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    maintenance_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    production_delay_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quality_failure_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    order_deadline_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    realtime_ws_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MLModelRecord(Base, TimestampMixin):
    """Metadata, evaluation metrics, and artifact path for trained local ML models."""

    __tablename__ = "ml_model_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    model_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(100), nullable=False)
    task_type: Mapped[str] = mapped_column(String(40), nullable=False)  # classification, regression, anomaly_detection
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False)
    training_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    validation_metrics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    feature_names: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
