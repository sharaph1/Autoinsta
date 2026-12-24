"""Export all SQLAlchemy models so metadata.create_all discovers every table."""

from app.models.user import User, Workspace, WorkspaceMember, PasswordResetToken, AuditLog
from app.models.instagram import InstagramAccount, OAuthToken, WebhookEvent
from app.models.automation import Automation, WorkflowNode, WorkflowConnection, AutomationExecution
from app.models.messaging import Contact, Tag, ContactTag, Conversation, Message, Lead, AnalyticsEvent
from app.models.billing import Plan, Subscription

__all__ = [
    "User",
    "Workspace",
    "WorkspaceMember",
    "PasswordResetToken",
    "AuditLog",
    "InstagramAccount",
    "OAuthToken",
    "WebhookEvent",
    "Automation",
    "WorkflowNode",
    "WorkflowConnection",
    "AutomationExecution",
    "Contact",
    "Tag",
    "ContactTag",
    "Conversation",
    "Message",
    "Lead",
    "AnalyticsEvent",
    "Plan",
    "Subscription",
]
