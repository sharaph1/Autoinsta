"""Instagram Account, encrypted OAuth Tokens, and Webhook Idempotency models."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.models.user import Workspace


class InstagramAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "instagram_accounts"
    __table_args__ = (
        Index("ix_ig_workspace_active", "workspace_id", "is_connected"),
    )

    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ig_user_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    account_type: Mapped[str] = mapped_column(String(32), default="BUSINESS", nullable=False)
    profile_picture_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    followers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_connected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    workspace: Mapped["Workspace"] = relationship(back_populates="instagram_accounts")
    oauth_token: Mapped[Optional["OAuthToken"]] = relationship(
        back_populates="instagram_account", uselist=False, cascade="all, delete-orphan"
    )


class OAuthToken(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Stores encrypted Instagram OAuth tokens. Never serialized to frontend responses."""

    __tablename__ = "oauth_tokens"

    instagram_account_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instagram_accounts.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    token_type: Mapped[str] = mapped_column(String(32), default="bearer", nullable=False)
    scopes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_refreshed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    instagram_account: Mapped["InstagramAccount"] = relationship(back_populates="oauth_token")


class WebhookEvent(Base, UUIDPrimaryKeyMixin):
    """Idempotency ledger for incoming Meta Instagram webhook deliveries."""

    __tablename__ = "webhook_events"
    __table_args__ = (
        Index("ix_webhook_event_dedup", "event_hash", unique=True),
    )

    event_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    ig_account_id: Mapped[Optional[str]] = mapped_column(String(128), index=True, nullable=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="received", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
