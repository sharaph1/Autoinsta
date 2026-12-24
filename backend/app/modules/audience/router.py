"""Audience & Lead Management endpoints with tagging and CSV export."""

import csv
import io
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.messaging import Contact, ContactTag, Conversation, Tag
from app.models.user import Workspace
from app.modules.auth.deps import get_current_workspace

router = APIRouter(prefix="/audience", tags=["Audience"])


class TagCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    color: str = "#4F46E5"


class AssignTagRequest(BaseModel):
    tag_name: str = Field(min_length=1, max_length=64)
    color: str = "#4F46E5"


def _serialize_contact(c: Contact) -> dict:
    latest_conv = sorted(c.conversations, key=lambda x: x.last_message_at, reverse=True)[0] if c.conversations else None
    return {
        "id": c.id,
        "ig_scoped_id": c.ig_scoped_id,
        "username": c.username,
        "full_name": c.full_name,
        "email": c.email,
        "lead_source": c.lead_source,
        "first_interaction_at": c.first_interaction_at.isoformat(),
        "last_interaction_at": c.last_interaction_at.isoformat(),
        "conversation_id": latest_conv.id if latest_conv else None,
        "conversation_status": latest_conv.status if latest_conv else "none",
        "tags": [
            {"id": ct.tag.id, "name": ct.tag.name, "color": ct.tag.color}
            for ct in c.contact_tags
        ],
    }


@router.get("/contacts")
def list_contacts(
    q: Optional[str] = Query(default=None),
    tag: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    query = db.query(Contact).filter(Contact.workspace_id == workspace.id)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            (Contact.username.ilike(like))
            | (Contact.full_name.ilike(like))
            | (Contact.email.ilike(like))
        )
    if source and source != "all":
        query = query.filter(Contact.lead_source == source)

    contacts = query.order_by(Contact.last_interaction_at.desc()).all()
    if tag and tag != "all":
        contacts = [
            c for c in contacts if any(ct.tag.name.lower() == tag.lower() for ct in c.contact_tags)
        ]
    return [_serialize_contact(c) for c in contacts]


@router.get("/tags")
def list_tags(
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    tags = db.query(Tag).filter(Tag.workspace_id == workspace.id).order_by(Tag.name.asc()).all()
    return [{"id": t.id, "name": t.name, "color": t.color} for t in tags]


@router.post("/contacts/{contact_id}/tags")
def add_tag_to_contact(
    contact_id: str,
    payload: AssignTagRequest,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    contact = (
        db.query(Contact)
        .filter(Contact.id == contact_id, Contact.workspace_id == workspace.id)
        .first()
    )
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")

    tag = (
        db.query(Tag)
        .filter(Tag.workspace_id == workspace.id, Tag.name == payload.tag_name.strip())
        .first()
    )
    if not tag:
        tag = Tag(workspace_id=workspace.id, name=payload.tag_name.strip(), color=payload.color)
        db.add(tag)
        db.flush()

    existing = (
        db.query(ContactTag)
        .filter(ContactTag.contact_id == contact.id, ContactTag.tag_id == tag.id)
        .first()
    )
    if not existing:
        db.add(ContactTag(contact_id=contact.id, tag_id=tag.id))
        db.commit()
        db.refresh(contact)

    return _serialize_contact(contact)


@router.delete("/contacts/{contact_id}/tags/{tag_id}")
def remove_tag_from_contact(
    contact_id: str,
    tag_id: str,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    contact = (
        db.query(Contact)
        .filter(Contact.id == contact_id, Contact.workspace_id == workspace.id)
        .first()
    )
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")
    db.query(ContactTag).filter(
        ContactTag.contact_id == contact.id, ContactTag.tag_id == tag_id
    ).delete()
    db.commit()
    db.refresh(contact)
    return _serialize_contact(contact)


@router.get("/export")
def export_leads_csv(
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    contacts = (
        db.query(Contact)
        .filter(Contact.workspace_id == workspace.id)
        .order_by(Contact.last_interaction_at.desc())
        .all()
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["Username", "Full Name", "Email", "Lead Source", "Tags", "First Interaction", "Last Interaction"]
    )
    for c in contacts:
        tag_names = ", ".join(ct.tag.name for ct in c.contact_tags)
        writer.writerow([
            f"@{c.username}",
            c.full_name or "",
            c.email or "",
            c.lead_source,
            tag_names,
            c.first_interaction_at.isoformat(),
            c.last_interaction_at.isoformat(),
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=instagram_leads.csv"},
    )
