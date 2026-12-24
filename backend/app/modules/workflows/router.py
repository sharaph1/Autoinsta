"""Visual Flow Builder persistence and validation endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.automation import Automation, WorkflowConnection, WorkflowNode
from app.models.user import Workspace
from app.modules.auth.deps import get_current_workspace

router = APIRouter(prefix="/workflows", tags=["Visual Flow Builder"])


class NodeInput(BaseModel):
    node_key: str
    node_type: str = Field(
        pattern="^(trigger|condition|send_message|send_link|delay|collect_info|action|end)$"
    )
    label: str
    position_x: float = 0.0
    position_y: float = 0.0
    config: dict = Field(default_factory=dict)


class EdgeInput(BaseModel):
    edge_key: str
    source_node_key: str
    target_node_key: str
    source_handle: Optional[str] = None
    label: Optional[str] = None


class WorkflowSaveRequest(BaseModel):
    nodes: list[NodeInput]
    connections: list[EdgeInput]


def validate_workflow_graph(nodes: list[NodeInput], connections: list[EdgeInput]) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    triggers = [n for n in nodes if n.node_type == "trigger"]
    if len(triggers) == 0:
        errors.append("Workflow must include at least one Trigger node.")
    elif len(triggers) > 1:
        warnings.append("Multiple Trigger nodes detected; only the primary trigger will start the flow.")

    connected_keys = set()
    for c in connections:
        connected_keys.add(c.source_node_key)
        connected_keys.add(c.target_node_key)

    for n in nodes:
        if len(nodes) > 1 and n.node_key not in connected_keys:
            warnings.append(f"Node '{n.label}' is disconnected from the flow.")
        if n.node_type == "send_message" and not (n.config or {}).get("message", "").strip():
            errors.append(f"Send Message node '{n.label}' is missing message text.")
        if n.node_type == "send_link":
            if not (n.config or {}).get("url", "").strip():
                errors.append(f"Send Link node '{n.label}' is missing a destination URL.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


@router.get("/{automation_id}")
def get_workflow(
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

    return {
        "automation": {
            "id": auto.id,
            "name": auto.name,
            "trigger_type": auto.trigger_type,
            "is_active": auto.is_active,
            "is_draft": auto.is_draft,
        },
        "nodes": [
            {
                "node_key": n.node_key,
                "node_type": n.node_type,
                "label": n.label,
                "position_x": n.position_x,
                "position_y": n.position_y,
                "config": n.config or {},
            }
            for n in auto.nodes
        ],
        "connections": [
            {
                "edge_key": e.edge_key,
                "source_node_key": e.source_node_key,
                "target_node_key": e.target_node_key,
                "source_handle": e.source_handle,
                "label": e.label,
            }
            for e in auto.connections
        ],
    }


@router.put("/{automation_id}")
def save_workflow(
    automation_id: str,
    payload: WorkflowSaveRequest,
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

    validation = validate_workflow_graph(payload.nodes, payload.connections)

    db.query(WorkflowNode).filter(WorkflowNode.automation_id == auto.id).delete()
    db.query(WorkflowConnection).filter(WorkflowConnection.automation_id == auto.id).delete()

    for n in payload.nodes:
        db.add(
            WorkflowNode(
                automation_id=auto.id,
                node_key=n.node_key,
                node_type=n.node_type,
                label=n.label,
                position_x=n.position_x,
                position_y=n.position_y,
                config=n.config,
            )
        )
        if n.node_type == "trigger" and n.config:
            if "keywords" in n.config and isinstance(n.config["keywords"], list):
                auto.keywords = n.config["keywords"]
            if "match_type" in n.config:
                auto.match_type = n.config["match_type"]
        if n.node_type in ("send_message", "send_link") and n.config:
            if n.config.get("message"):
                auto.dm_message = n.config["message"]
            if n.config.get("url"):
                auto.dm_link_url = n.config["url"]

    for e in payload.connections:
        db.add(
            WorkflowConnection(
                automation_id=auto.id,
                edge_key=e.edge_key,
                source_node_key=e.source_node_key,
                target_node_key=e.target_node_key,
                source_handle=e.source_handle,
                label=e.label,
            )
        )

    db.commit()
    return {
        "saved": True,
        "validation": validation,
    }
