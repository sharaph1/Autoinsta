"""Automation, WorkflowNode, WorkflowConnection, and AutomationExecution models."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin, utcnow

if TYPE_CHECKING:
    from app.models.user import Workspace


class Automation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "automations"
    __table_args__ = (
        Index("ix_auto_workspace_status", "workspace_id", "is_active"),
    )

    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    instagram_account_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("instagram_accounts.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # trigger_type: comment_to_dm | story_reply | keyword_dm | welcome_message | link_delivery
    trigger_type: Mapped[str] = mapped_column(String(48), nullable=False)
    # match_type: exact | contains | starts_with | any
    match_type: Mapped[str] = mapped_column(String(32), default="contains", nullable=False)
    keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    # target_post_scope: all | specific
    target_post_scope: Mapped[str] = mapped_column(String(32), default="all", nullable=False)
    target_post_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    comment_reply_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    comment_reply_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dm_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    dm_link_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    dm_link_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_draft: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    runs_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    dms_sent_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    leads_captured_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    workspace: Mapped["Workspace"] = relationship(back_populates="automations")
    nodes: Mapped[list["WorkflowNode"]] = relationship(
        back_populates="automation", cascade="all, delete-orphan"
    )
    connections: Mapped[list["WorkflowConnection"]] = relationship(
        back_populates="automation", cascade="all, delete-orphan"
    )
    executions: Mapped[list["AutomationExecution"]] = relationship(
        back_populates="automation", cascade="all, delete-orphan"
    )


class WorkflowNode(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "workflow_nodes"

    automation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("automations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    node_key: Mapped[str] = mapped_column(String(64), nullable=False)
    # trigger | condition | send_message | send_link | delay | collect_info | action | end
    node_type: Mapped[str] = mapped_column(String(48), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    position_x: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    position_y: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    automation: Mapped["Automation"] = relationship(back_populates="nodes")


class WorkflowConnection(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "workflow_connections"

    automation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("automations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    edge_key: Mapped[str] = mapped_column(String(128), nullable=False)
    source_node_key: Mapped[str] = mapped_column(String(64), nullable=False)
    target_node_key: Mapped[str] = mapped_column(String(64), nullable=False)
    source_handle: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    label: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    automation: Mapped["Automation"] = relationship(back_populates="connections")


class AutomationExecution(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "automation_executions"
    __table_args__ = (
        Index("ix_exec_workspace_started", "workspace_id", "started_at"),
    )

    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False
    )
    automation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("automations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    contact_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True
    )
    trigger_source: Mapped[str] = mapped_column(String(48), nullable=False)
    trigger_payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # status: running | completed | failed | skipped
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    steps_log: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    automation: Mapped["Automation"] = relationship(back_populates="executions")
