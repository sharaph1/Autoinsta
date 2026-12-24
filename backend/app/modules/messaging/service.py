"""Official Meta Instagram Graph API Messaging Service with Demo Mode simulation."""

from datetime import datetime, timedelta, timezone
from typing import Optional
import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.core.security import decrypt_secret
from app.models.billing import Subscription
from app.models.instagram import InstagramAccount, OAuthToken
from app.models.messaging import AnalyticsEvent, Conversation, Message

settings = get_settings()


class MessagingService:
    """Handles outbound Instagram DMs and Private Replies in compliance with Meta API policies."""

    @staticmethod
    def _get_decrypted_token(db: Session, account: InstagramAccount) -> Optional[str]:
        token_row = (
            db.query(OAuthToken)
            .filter(OAuthToken.instagram_account_id == account.id)
            .first()
        )
        if not token_row:
            return None
        return decrypt_secret(token_row.encrypted_access_token)

    @staticmethod
    def _check_and_increment_quota(db: Session, workspace_id: str) -> None:
        sub = db.query(Subscription).filter(Subscription.workspace_id == workspace_id).first()
        if sub and sub.plan:
            if sub.dms_used_current_period >= sub.plan.monthly_dm_limit:
                raise RuntimeError(
                    f"Monthly DM limit ({sub.plan.monthly_dm_limit}) reached for plan '{sub.plan.name}'."
                )
            sub.dms_used_current_period += 1

    @classmethod
    def send_instagram_dm(
        cls,
        db: Session,
        workspace_id: str,
        conversation: Conversation,
        recipient_ig_id: str,
        text: str,
        link_url: Optional[str] = None,
        link_label: Optional[str] = None,
        automation_id: Optional[str] = None,
        sender_type: str = "automation",
        comment_id: Optional[str] = None,
    ) -> Message:
        """Send an Instagram DM or Private Reply to a comment, respecting 24h window & Demo Mode."""
        now = datetime.now(timezone.utc)

        # Enforce 24-hour Meta messaging window for standard DMs (private replies exempt on trigger)
        if not comment_id and conversation.window_expires_at:
            expires = conversation.window_expires_at
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires < now:
                raise RuntimeError(
                    "Instagram 24-hour messaging window has expired for this conversation."
                )

        cls._check_and_increment_quota(db, workspace_id)

        full_text = text.strip()
        if link_url:
            label = link_label or "Open Link"
            full_text = f"{full_text}\n\n{label}: {link_url}"

        account = None
        if conversation.instagram_account_id:
            account = (
                db.query(InstagramAccount)
                .filter(InstagramAccount.id == conversation.instagram_account_id)
                .first()
            )
        if not account:
            account = (
                db.query(InstagramAccount)
                .filter(
                    InstagramAccount.workspace_id == workspace_id,
                    InstagramAccount.is_connected.is_(True),
                )
                .first()
            )

        ig_message_id = None
        delivery_status = "sent"

        if account and not account.is_demo:
            access_token = cls._get_decrypted_token(db, account)
            if not access_token:
                raise RuntimeError("No valid Instagram OAuth access token found for this account.")

            url = f"https://graph.instagram.com/{settings.META_GRAPH_API_VERSION}/{account.ig_user_id}/messages"
            recipient = {"comment_id": comment_id} if comment_id else {"id": recipient_ig_id}
            payload = {
                "recipient": recipient,
                "message": {"text": full_text},
            }

            try:
                with httpx.Client(timeout=10.0) as client:
                    resp = client.post(
                        url,
                        json=payload,
                        headers={"Authorization": f"Bearer {access_token}"},
                    )
                    if resp.status_code >= 400:
                        logger.error("Meta Graph API error (%s): %s", resp.status_code, resp.text)
                        delivery_status = "failed"
                        raise RuntimeError(f"Meta API rejected message: {resp.text}")
                    data = resp.json()
                    ig_message_id = data.get("message_id")
            except httpx.HTTPError as exc:
                logger.error("HTTP error sending Instagram DM: %s", exc)
                raise RuntimeError(f"Network error communicating with Meta Graph API: {exc}") from exc
        else:
            ig_message_id = f"demo_mid_{int(now.timestamp() * 1000)}"
            delivery_status = "delivered_demo"

        msg = Message(
            workspace_id=workspace_id,
            conversation_id=conversation.id,
            automation_id=automation_id,
            direction="outbound",
            sender_type=sender_type,
            content=text.strip(),
            link_url=link_url,
            ig_message_id=ig_message_id,
            delivery_status=delivery_status,
            created_at=now,
        )
        db.add(msg)

        conversation.last_message_preview = text.strip()[:250]
        conversation.last_message_at = now
        conversation.is_automated = sender_type == "automation"
        if not conversation.window_expires_at:
            conversation.window_expires_at = now + timedelta(hours=24)

        db.add(
            AnalyticsEvent(
                workspace_id=workspace_id,
                automation_id=automation_id,
                event_type="dm_sent",
                metadata_json={"delivery_status": delivery_status},
                created_at=now,
            )
        )
        db.flush()
        return msg
