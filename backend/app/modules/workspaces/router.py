"""Workspace management and audit log endpoints."""

import re
import secrets
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.billing import Plan, Subscription
from app.models.user import AuditLog, User, Workspace, WorkspaceMember
from app.modules.auth.deps import get_current_user, get_current_workspace

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    demo_mode: Optional[bool] = None
    timezone: Optional[str] = Field(default=None, max_length=64)


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    demo_mode: bool = False


@router.get("")
def list_workspaces(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    workspaces = (
        db.query(Workspace)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .filter(WorkspaceMember.user_id == current_user.id)
        .order_by(Workspace.created_at.asc())
        .all()
    )
    return [
        {
            "id": ws.id,
            "name": ws.name,
            "slug": ws.slug,
            "demo_mode": ws.demo_mode,
            "timezone": ws.timezone,
        }
        for ws in workspaces
    ]


@router.post("", status_code=201)
def create_workspace(
    payload: WorkspaceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    base = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-") or "workspace"
    ws = Workspace(
        name=payload.name.strip(),
        slug=f"{base}-{secrets.token_hex(3)}",
        owner_id=current_user.id,
        demo_mode=payload.demo_mode,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=current_user.id, role="owner"))

    free_plan = db.query(Plan).filter(Plan.code == "free").first()
    if free_plan:
        db.add(Subscription(workspace_id=ws.id, plan_id=free_plan.id, status="active"))

    db.commit()
    db.refresh(ws)
    return {
        "id": ws.id,
        "name": ws.name,
        "slug": ws.slug,
        "demo_mode": ws.demo_mode,
        "timezone": ws.timezone,
    }


@router.patch("/current")
def update_current_workspace(
    payload: WorkspaceUpdate,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        workspace.name = payload.name.strip()
    if payload.demo_mode is not None:
        workspace.demo_mode = payload.demo_mode
    if payload.timezone is not None:
        workspace.timezone = payload.timezone

    db.add(
        AuditLog(
            workspace_id=workspace.id,
            user_id=current_user.id,
            action="workspace.updated",
            resource_type="workspace",
            resource_id=workspace.id,
            metadata_json=payload.model_dump(exclude_none=True),
        )
    )
    db.commit()
    db.refresh(workspace)
    return {
        "id": workspace.id,
        "name": workspace.name,
        "slug": workspace.slug,
        "demo_mode": workspace.demo_mode,
        "timezone": workspace.timezone,
    }


@router.get("/current/audit-logs")
def get_audit_logs(
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.workspace_id == workspace.id)
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": log.id,
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "metadata": log.metadata_json,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
