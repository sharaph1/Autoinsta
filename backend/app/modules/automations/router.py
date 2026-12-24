"""Automations CRUD and Live Trigger Simulation endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.automation import Automation, AutomationExecution, WorkflowConnection, WorkflowNode
from app.models.billing import Subscription
from app.models.user import AuditLog, User, Workspace
from app.modules.auth.deps import get_current_user, get_current_workspace
from app.modules.automations.engine import AutomationEngine

router = APIRouter(prefix="/automations", tags=["Automations"])


class AutomationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = None
    trigger_type: str = Field(pattern="^(comment_to_dm|story_reply|keyword_dm|welcome_message|link_delivery)$")
    match_type: str = Field(default="contains", pattern="^(exact|contains|starts_with|any)$")
    keywords: list[str] = Field(default_factory=list)
    target_post_scope: str = Field(default="all", pattern="^(all|specific)$")
    target_post_id: Optional[str] = None
    comment_reply_enabled: bool = False
    comment_reply_text: Optional[str] = None
    dm_message: str = Field(default="", max_length=2000)
    dm_link_url: Optional[str] = None
    dm_link_label: Optional[str] = None
    is_active: bool = False


class AutomationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = None
    trigger_type: Optional[str] = None
    match_type: Optional[str] = None
    keywords: Optional[list[str]] = None
    target_post_scope: Optional[str] = None
    target_post_id: Optional[str] = None
    comment_reply_enabled: Optional[bool] = None
    comment_reply_text: Optional[str] = None
    dm_message: Optional[str] = None
    dm_link_url: Optional[str] = None
    dm_link_label: Optional[str] = None
    is_active: Optional[bool] = None
    is_draft: Optional[bool] = None


class SimulateTriggerRequest(BaseModel):
    automation_id: Optional[str] = None
    trigger_type: str = "comment_to_dm"
    sender_username: str = "alex.creator"
    text: str = "GUIDE"
    post_id: Optional[str] = None


def _serialize_automation(a: Automation) -> dict:
    return {
        "id": a.id,
        "name": a.name,
        "description": a.description,
        "trigger_type": a.trigger_type,
        "match_type": a.match_type,
        "keywords": a.keywords or [],
        "target_post_scope": a.target_post_scope,
        "target_post_id": a.target_post_id,
        "comment_reply_enabled": a.comment_reply_enabled,
        "comment_reply_text": a.comment_reply_text,
        "dm_message": a.dm_message,
        "dm_link_url": a.dm_link_url,
        "dm_link_label": a.dm_link_label,
        "is_active": a.is_active,
        "is_draft": a.is_draft,
        "runs_count": a.runs_count,
        "dms_sent_count": a.dms_sent_count,
        "leads_captured_count": a.leads_captured_count,
        "has_workflow": len(a.nodes) > 0,
        "created_at": a.created_at.isoformat(),
        "updated_at": a.updated_at.isoformat(),
    }


def _create_default_workflow(db: Session, auto: Automation) -> None:
    """Create starter visual workflow nodes for 2-minute Flow Builder experience."""
    n1 = WorkflowNode(
        automation_id=auto.id,
        node_key="node_trigger_1",
        node_type="trigger",
        label=f"Trigger: {auto.trigger_type.replace('_', ' ').title()}",
        position_x=100,
        position_y=140,
        config={
            "trigger_type": auto.trigger_type,
            "keywords": auto.keywords,
            "match_type": auto.match_type,
        },
    )
    node_type = "send_link" if auto.dm_link_url else "send_message"
    n2 = WorkflowNode(
        automation_id=auto.id,
        node_key="node_send_1",
        node_type=node_type,
        label="Send Link DM" if auto.dm_link_url else "Send Automated DM",
        position_x=420,
        position_y=140,
        config={
            "message": auto.dm_message or "Thanks for reaching out!",
            "url": auto.dm_link_url or "",
            "button_label": auto.dm_link_label or "Open Link",
        },
    )
    n3 = WorkflowNode(
        automation_id=auto.id,
        node_key="node_end_1",
        node_type="end",
        label="End Flow",
        position_x=740,
        position_y=140,
        config={},
    )
    db.add_all([n1, n2, n3])
    db.add_all([
        WorkflowConnection(
            automation_id=auto.id,
            edge_key="e_1_2",
            source_node_key="node_trigger_1",
            target_node_key="node_send_1",
        ),
        WorkflowConnection(
            automation_id=auto.id,
            edge_key="e_2_3",
            source_node_key="node_send_1",
            target_node_key="node_end_1",
        ),
    ])


@router.get("")
def list_automations(
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Automation)
        .filter(Automation.workspace_id == workspace.id)
        .order_by(Automation.created_at.desc())
        .all()
    )
    return [_serialize_automation(a) for a in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_automation(
    payload: AutomationCreate,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.is_active:
        sub = db.query(Subscription).filter(Subscription.workspace_id == workspace.id).first()
        if sub and sub.plan:
            active_count = (
                db.query(Automation)
                .filter(Automation.workspace_id == workspace.id, Automation.is_active.is_(True))
                .count()
            )
            if active_count >= sub.plan.max_automations:
                raise HTTPException(
                    status_code=403,
                    detail=f"Active automation limit ({sub.plan.max_automations}) reached for your plan.",
                )

    auto = Automation(
        workspace_id=workspace.id,
        name=payload.name.strip(),
        description=payload.description,
        trigger_type=payload.trigger_type,
        match_type=payload.match_type,
        keywords=[k.strip() for k in payload.keywords if k.strip()],
        target_post_scope=payload.target_post_scope,
        target_post_id=payload.target_post_id,
        comment_reply_enabled=payload.comment_reply_enabled,
        comment_reply_text=payload.comment_reply_text,
        dm_message=payload.dm_message,
        dm_link_url=payload.dm_link_url,
        dm_link_label=payload.dm_link_label,
        is_active=payload.is_active,
        is_draft=not payload.is_active,
    )
    db.add(auto)
    db.flush()
    _create_default_workflow(db, auto)

    db.add(
        AuditLog(
            workspace_id=workspace.id,
            user_id=current_user.id,
            action="automation.created",
            resource_type="automation",
            resource_id=auto.id,
            metadata_json={"name": auto.name, "trigger_type": auto.trigger_type},
        )
    )
    db.commit()
    db.refresh(auto)
    return _serialize_automation(auto)


@router.get("/{automation_id}")
def get_automation(
    automation_id: str,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    auto = (
        db.query(Automation)
        .filter(Automation.id == automation_id, Automation.workspace_id == workspace.id)
        .first()
    )
    if not auto:
        raise HTTPException(status_code=404, detail="Automation not found.")
    return _serialize_automation(auto)


@router.patch("/{automation_id}")
def update_automation(
    automation_id: str,
    payload: AutomationUpdate,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    auto = (
        db.query(Automation)
        .filter(Automation.id == automation_id, Automation.workspace_id == workspace.id)
        .first()
    )
    if not auto:
        raise HTTPException(status_code=404, detail="Automation not found.")

    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(auto, field, value)
    if payload.is_active is True:
        auto.is_draft = False

    db.commit()
    db.refresh(auto)
    return _serialize_automation(auto)


@router.post("/{automation_id}/toggle")
def toggle_automation(
    automation_id: str,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    auto = (
        db.query(Automation)
        .filter(Automation.id == automation_id, Automation.workspace_id == workspace.id)
        .first()
    )
    if not auto:
        raise HTTPException(status_code=404, detail="Automation not found.")

    if not auto.is_active:
        sub = db.query(Subscription).filter(Subscription.workspace_id == workspace.id).first()
        if sub and sub.plan:
            active_count = (
                db.query(Automation)
                .filter(Automation.workspace_id == workspace.id, Automation.is_active.is_(True))
                .count()
            )
            if active_count >= sub.plan.max_automations:
                raise HTTPException(
                    status_code=403,
                    detail=f"Active automation limit ({sub.plan.max_automations}) reached.",
                )

    auto.is_active = not auto.is_active
    if auto.is_active:
        auto.is_draft = False
    db.commit()
    db.refresh(auto)
    return _serialize_automation(auto)


@router.delete("/{automation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_automation(
    automation_id: str,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    auto = (
        db.query(Automation)
        .filter(Automation.id == automation_id, Automation.workspace_id == workspace.id)
        .first()
    )
    if not auto:
        raise HTTPException(status_code=404, detail="Automation not found.")
    db.delete(auto)
    db.commit()


@router.post("/simulate")
def simulate_trigger(
    payload: SimulateTriggerRequest,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    """Test an Instagram trigger (Comment, Story Reply, Keyword DM) in Demo/Sandbox mode."""
    clean_user = payload.sender_username.lstrip("@").strip() or "demo.follower"
    results = AutomationEngine.process_trigger(
        db=db,
        workspace_id=workspace.id,
        trigger_type=payload.trigger_type,
        sender_ig_id=f"sim_{clean_user}",
        sender_username=clean_user,
        text=payload.text,
        post_id=payload.post_id,
        comment_id="sim_comment_001" if payload.trigger_type == "comment_to_dm" else None,
        force_automation_id=payload.automation_id,
    )
    return {
        "matched_count": len(results),
        "executions": results,
    }


@router.get("/{automation_id}/executions")
def list_executions(
    automation_id: str,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AutomationExecution)
        .filter(
            AutomationExecution.workspace_id == workspace.id,
            AutomationExecution.automation_id == automation_id,
        )
        .order_by(AutomationExecution.started_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": ex.id,
            "trigger_source": ex.trigger_source,
            "trigger_payload": ex.trigger_payload,
            "status": ex.status,
            "steps_log": ex.steps_log,
            "error_message": ex.error_message,
            "started_at": ex.started_at.isoformat(),
        }
        for ex in rows
    ]
