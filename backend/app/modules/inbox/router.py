"""Conversations & Instagram DM Inbox endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.messaging import Contact, ContactTag, Conversation, Message, Tag
from app.models.user import Workspace
from app.modules.auth.deps import get_current_workspace
from app.modules.messaging.service import MessagingService

router = APIRouter(prefix="/inbox", tags=["Inbox"])


class ManualReplyRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    link_url: Optional[str] = None


class ConversationUpdateRequest(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(open|resolved|snoozed)$")
    assigned_user_id: Optional[str] = None


def _serialize_conversation(conv: Conversation, db: Session) -> dict:
    contact = conv.contact
    tags = [
        {"id": ct.tag.id, "name": ct.tag.name, "color": ct.tag.color}
        for ct in (contact.contact_tags if contact else [])
    ]
    return {
        "id": conv.id,
        "status": conv.status,
        "is_automated": conv.is_automated,
        "unread_count": conv.unread_count,
        "last_message_preview": conv.last_message_preview,
        "last_message_at": conv.last_message_at.isoformat(),
        "window_expires_at": conv.window_expires_at.isoformat() if conv.window_expires_at else None,
        "assigned_user_id": conv.assigned_user_id,
        "contact": {
            "id": contact.id,
            "username": contact.username,
            "full_name": contact.full_name,
            "email": contact.email,
            "lead_source": contact.lead_source,
            "first_interaction_at": contact.first_interaction_at.isoformat(),
            "last_interaction_at": contact.last_interaction_at.isoformat(),
            "tags": tags,
        } if contact else None,
    }


@router.get("/conversations")
def list_conversations(
    q: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Conversation)
        .join(Contact, Contact.id == Conversation.contact_id)
        .filter(Conversation.workspace_id == workspace.id)
    )
    if status_filter and status_filter != "all":
        query = query.filter(Conversation.status == status_filter)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            (Contact.username.ilike(like))
            | (Contact.full_name.ilike(like))
            | (Conversation.last_message_preview.ilike(like))
        )
    rows = query.order_by(Conversation.last_message_at.desc()).all()
    return [_serialize_conversation(c, db) for c in rows]


@router.get("/conversations/{conversation_id}")
def get_conversation_detail(
    conversation_id: str,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.workspace_id == workspace.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    if conv.unread_count > 0:
        conv.unread_count = 0
        db.commit()

    data = _serialize_conversation(conv, db)
    data["messages"] = [
        {
            "id": m.id,
            "direction": m.direction,
            "sender_type": m.sender_type,
            "content": m.content,
            "link_url": m.link_url,
            "delivery_status": m.delivery_status,
            "automation_id": m.automation_id,
            "created_at": m.created_at.isoformat(),
        }
        for m in conv.messages
    ]
    return data


@router.post("/conversations/{conversation_id}/reply")
def send_manual_reply(
    conversation_id: str,
    payload: ManualReplyRequest,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.workspace_id == workspace.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    try:
        msg = MessagingService.send_instagram_dm(
            db=db,
            workspace_id=workspace.id,
            conversation=conv,
            recipient_ig_id=conv.contact.ig_scoped_id,
            text=payload.content,
            link_url=payload.link_url,
            sender_type="agent",
        )
        db.commit()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "id": msg.id,
        "direction": msg.direction,
        "sender_type": msg.sender_type,
        "content": msg.content,
        "link_url": msg.link_url,
        "delivery_status": msg.delivery_status,
        "created_at": msg.created_at.isoformat(),
    }


@router.patch("/conversations/{conversation_id}")
def update_conversation(
    conversation_id: str,
    payload: ConversationUpdateRequest,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.workspace_id == workspace.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if payload.status is not None:
        conv.status = payload.status
    if payload.assigned_user_id is not None:
        conv.assigned_user_id = payload.assigned_user_id or None
    db.commit()
    return _serialize_conversation(conv, db)
