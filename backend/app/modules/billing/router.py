"""Subscription Plans, Usage Tracking, and Billing endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.automation import Automation
from app.models.billing import Plan, Subscription
from app.models.instagram import InstagramAccount
from app.models.user import AuditLog, User, Workspace
from app.modules.auth.deps import get_current_user, get_current_workspace

router = APIRouter(prefix="/billing", tags=["Billing"])


class ChangePlanRequest(BaseModel):
    plan_code: str


@router.get("/plans")
def list_plans(db: Session = Depends(get_db)):
    plans = db.query(Plan).filter(Plan.is_active.is_(True)).order_by(Plan.price_monthly_cents.asc()).all()
    return [
        {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "price_monthly_cents": p.price_monthly_cents,
            "monthly_dm_limit": p.monthly_dm_limit,
            "max_automations": p.max_automations,
            "max_ig_accounts": p.max_ig_accounts,
            "features": p.features,
        }
        for p in plans
    ]


@router.get("/subscription")
def get_subscription(
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    sub = db.query(Subscription).filter(Subscription.workspace_id == workspace.id).first()
    if not sub:
        free_plan = db.query(Plan).filter(Plan.code == "free").first()
        if not free_plan:
            raise HTTPException(status_code=404, detail="No subscription plans configured.")
        sub = Subscription(workspace_id=workspace.id, plan_id=free_plan.id, status="active")
        db.add(sub)
        db.commit()
        db.refresh(sub)

    active_autos = (
        db.query(Automation)
        .filter(Automation.workspace_id == workspace.id, Automation.is_active.is_(True))
        .count()
    )
    ig_accounts = (
        db.query(InstagramAccount)
        .filter(InstagramAccount.workspace_id == workspace.id, InstagramAccount.is_connected.is_(True))
        .count()
    )

    return {
        "status": sub.status,
        "plan": {
            "code": sub.plan.code,
            "name": sub.plan.name,
            "price_monthly_cents": sub.plan.price_monthly_cents,
            "monthly_dm_limit": sub.plan.monthly_dm_limit,
            "max_automations": sub.plan.max_automations,
            "max_ig_accounts": sub.plan.max_ig_accounts,
            "features": sub.plan.features,
        },
        "usage": {
            "dms_used": sub.dms_used_current_period,
            "dms_limit": sub.plan.monthly_dm_limit,
            "active_automations": active_autos,
            "max_automations": sub.plan.max_automations,
            "ig_accounts": ig_accounts,
            "max_ig_accounts": sub.plan.max_ig_accounts,
        },
    }


@router.post("/subscription/change")
def change_plan(
    payload: ChangePlanRequest,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.query(Plan).filter(Plan.code == payload.plan_code, Plan.is_active.is_(True)).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found.")

    sub = db.query(Subscription).filter(Subscription.workspace_id == workspace.id).first()
    if not sub:
        sub = Subscription(workspace_id=workspace.id, plan_id=plan.id, status="active")
        db.add(sub)
    else:
        sub.plan_id = plan.id
        sub.status = "active"

    db.add(
        AuditLog(
            workspace_id=workspace.id,
            user_id=current_user.id,
            action="billing.plan_changed",
            resource_type="subscription",
            resource_id=sub.id,
            metadata_json={"plan_code": plan.code},
        )
    )
    db.commit()
    return {"message": f"Switched to {plan.name} plan.", "plan_code": plan.code}
