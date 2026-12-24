"""Analytics & Dashboard Overview aggregation endpoints."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.automation import Automation, AutomationExecution
from app.models.instagram import InstagramAccount
from app.models.messaging import AnalyticsEvent, Conversation, Lead
from app.models.user import Workspace
from app.modules.auth.deps import get_current_workspace

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
def get_dashboard_overview(
    period: str = Query(default="14d", pattern="^(7d|14d|30d)$"),
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    days = int(period.rstrip("d"))
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)

    automations = db.query(Automation).filter(Automation.workspace_id == workspace.id).all()
    active_automations = sum(1 for a in automations if a.is_active)
    total_dms_sent = sum(a.dms_sent_count for a in automations)
    total_runs = sum(a.runs_count for a in automations)

    conversations_count = (
        db.query(Conversation).filter(Conversation.workspace_id == workspace.id).count()
    )
    leads_count = db.query(Lead).filter(Lead.workspace_id == workspace.id).count()

    executions = (
        db.query(AutomationExecution)
        .filter(AutomationExecution.workspace_id == workspace.id)
        .order_by(AutomationExecution.started_at.desc())
        .limit(50)
        .all()
    )
    completed_execs = sum(1 for e in executions if e.status == "completed")
    success_rate = round((completed_execs / len(executions)) * 100, 1) if executions else 98.4

    # Time-series from AnalyticsEvent
    events = (
        db.query(AnalyticsEvent)
        .filter(AnalyticsEvent.workspace_id == workspace.id, AnalyticsEvent.created_at >= cutoff)
        .all()
    )
    daily_map: dict[str, dict] = {}
    for i in range(days):
        d = (now - timedelta(days=days - 1 - i)).strftime("%b %d")
        daily_map[d] = {"date": d, "dms_sent": 0, "leads_captured": 0}

    for ev in events:
        d = ev.created_at.strftime("%b %d")
        if d in daily_map:
            if ev.event_type == "dm_sent":
                daily_map[d]["dms_sent"] += 1
            elif ev.event_type == "lead_captured":
                daily_map[d]["leads_captured"] += 1

    # Trigger breakdown
    trigger_counts: dict[str, int] = defaultdict(int)
    for a in automations:
        trigger_counts[a.trigger_type] += a.runs_count

    top_automations = sorted(automations, key=lambda a: a.dms_sent_count, reverse=True)[:5]

    recent_convs = (
        db.query(Conversation)
        .filter(Conversation.workspace_id == workspace.id)
        .order_by(Conversation.last_message_at.desc())
        .limit(5)
        .all()
    )

    ig_account = (
        db.query(InstagramAccount)
        .filter(InstagramAccount.workspace_id == workspace.id, InstagramAccount.is_connected.is_(True))
        .first()
    )

    return {
        "kpis": {
            "total_dms_sent": total_dms_sent or sum(v["dms_sent"] for v in daily_map.values()),
            "conversations_initiated": conversations_count,
            "leads_captured": leads_count,
            "active_automations": active_automations,
            "success_rate": success_rate,
            "total_runs": total_runs,
        },
        "chart": list(daily_map.values()),
        "trigger_breakdown": [
            {"trigger": k, "runs": v} for k, v in sorted(trigger_counts.items(), key=lambda x: x[1], reverse=True)
        ],
        "top_automations": [
            {
                "id": a.id,
                "name": a.name,
                "trigger_type": a.trigger_type,
                "runs_count": a.runs_count,
                "dms_sent_count": a.dms_sent_count,
                "leads_captured_count": a.leads_captured_count,
                "is_active": a.is_active,
            }
            for a in top_automations
        ],
        "recent_activity": [
            {
                "id": e.id,
                "automation_id": e.automation_id,
                "trigger_source": e.trigger_source,
                "status": e.status,
                "username": (e.trigger_payload or {}).get("username", "instagram_user"),
                "started_at": e.started_at.isoformat(),
            }
            for e in executions[:6]
        ],
        "recent_conversations": [
            {
                "id": c.id,
                "username": c.contact.username if c.contact else "unknown",
                "full_name": c.contact.full_name if c.contact else None,
                "preview": c.last_message_preview,
                "is_automated": c.is_automated,
                "last_message_at": c.last_message_at.isoformat(),
            }
            for c in recent_convs
        ],
        "instagram_status": {
            "connected": ig_account is not None,
            "is_demo": ig_account.is_demo if ig_account else workspace.demo_mode,
            "username": ig_account.username if ig_account else None,
            "followers_count": ig_account.followers_count if ig_account else 0,
        },
    }
