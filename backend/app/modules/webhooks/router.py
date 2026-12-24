"""Official Meta Instagram Webhook verification, signature check, idempotency, and dispatch."""

import hashlib
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.logging import logger
from app.core.security import verify_meta_webhook_signature
from app.models.instagram import InstagramAccount, WebhookEvent
from app.modules.automations.engine import AutomationEngine

router = APIRouter(prefix="/webhooks", tags=["Meta Webhooks"])
settings = get_settings()


@router.get("/instagram")
def verify_instagram_webhook(
    hub_mode: Optional[str] = Query(default=None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(default=None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(default=None, alias="hub.challenge"),
):
    """Meta webhook subscription verification endpoint."""
    if hub_mode == "subscribe" and hub_verify_token == settings.META_WEBHOOK_VERIFY_TOKEN:
        return PlainTextResponse(content=hub_challenge or "", status_code=200)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid webhook verify token.")


def _process_webhook_event_bg(webhook_event_id: str) -> None:
    db = SessionLocal()
    try:
        event_row = db.query(WebhookEvent).filter(WebhookEvent.id == webhook_event_id).first()
        if not event_row or event_row.status == "processed":
            return

        payload = event_row.payload
        for entry in payload.get("entry", []):
            ig_account_id = str(entry.get("id", ""))
            account = (
                db.query(InstagramAccount)
                .filter(
                    InstagramAccount.ig_user_id == ig_account_id,
                    InstagramAccount.is_connected.is_(True),
                )
                .first()
            )
            if not account:
                continue

            # Comment webhook changes
            for change in entry.get("changes", []):
                if change.get("field") == "comments":
                    val = change.get("value", {})
                    from_user = val.get("from", {})
                    AutomationEngine.process_trigger(
                        db=db,
                        workspace_id=account.workspace_id,
                        trigger_type="comment_to_dm",
                        sender_ig_id=str(from_user.get("id", "")),
                        sender_username=from_user.get("username", "instagram_user"),
                        text=val.get("text", ""),
                        post_id=str(val.get("media", {}).get("id", "")) or None,
                        comment_id=str(val.get("id", "")) or None,
                    )

            # Direct Message / Story Reply messaging events
            for msg_event in entry.get("messaging", []):
                sender_id = str(msg_event.get("sender", {}).get("id", ""))
                if not sender_id or sender_id == ig_account_id:
                    continue
                message = msg_event.get("message", {})
                text = message.get("text", "")
                reply_to = message.get("reply_to", {})
                trigger_type = "story_reply" if reply_to.get("story") else "keyword_dm"
                AutomationEngine.process_trigger(
                    db=db,
                    workspace_id=account.workspace_id,
                    trigger_type=trigger_type,
                    sender_ig_id=sender_id,
                    sender_username=f"ig_{sender_id[-6:]}",
                    text=text,
                )

        event_row.status = "processed"
        event_row.processed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        logger.exception("Webhook processing error: %s", exc)
        event_row = db.query(WebhookEvent).filter(WebhookEvent.id == webhook_event_id).first()
        if event_row:
            event_row.status = "failed"
            event_row.error_message = str(exc)
            db.commit()
    finally:
        db.close()


@router.post("/instagram")
async def receive_instagram_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: Optional[str] = Header(default=None, alias="X-Hub-Signature-256"),
    db: Session = Depends(get_db),
):
    """Receive Meta Instagram webhook events with HMAC-SHA256 verification and idempotency."""
    raw_body = await request.body()

    if settings.META_APP_SECRET:
        if not verify_meta_webhook_signature(raw_body, x_hub_signature_256, settings.META_APP_SECRET):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid X-Hub-Signature-256 header.",
            )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.") from exc

    if payload.get("object") != "instagram":
        return {"status": "ignored", "reason": "non-instagram object"}

    event_hash = hashlib.sha256(raw_body).hexdigest()
    existing = db.query(WebhookEvent).filter(WebhookEvent.event_hash == event_hash).first()
    if existing:
        return {"status": "duplicate_ignored", "event_id": existing.id}

    entries = payload.get("entry", [])
    ig_id = str(entries[0].get("id")) if entries else None

    event_row = WebhookEvent(
        event_hash=event_hash,
        event_type="instagram_webhook",
        ig_account_id=ig_id,
        payload=payload,
        status="received",
    )
    db.add(event_row)
    db.commit()
    db.refresh(event_row)

    background_tasks.add_task(_process_webhook_event_bg, event_row.id)
    return {"status": "accepted", "event_id": event_row.id}
