"""Automation & Visual Workflow Execution Engine."""

from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.models.automation import Automation, AutomationExecution, WorkflowConnection, WorkflowNode
from app.models.instagram import InstagramAccount
from app.models.messaging import AnalyticsEvent, Contact, ContactTag, Conversation, Lead, Message, Tag
from app.modules.messaging.service import MessagingService


class AutomationEngine:
    """Matches incoming Instagram triggers and executes direct or visual workflow graphs."""

    @staticmethod
    def matches_keywords(keywords: list[str], match_type: str, text: str) -> bool:
        if match_type == "any" or not keywords:
            return True
        normalized = (text or "").strip().lower()
        if not normalized:
            return False
        for kw in keywords:
            k = kw.strip().lower()
            if not k:
                continue
            if match_type == "exact" and normalized == k:
                return True
            if match_type == "starts_with" and normalized.startswith(k):
                return True
            if match_type == "contains" and k in normalized:
                return True
        return False

    @classmethod
    def matches_automation(
        cls,
        automation: Automation,
        trigger_type: str,
        text: str,
        post_id: Optional[str] = None,
    ) -> bool:
        if automation.trigger_type != trigger_type:
            return False
        if (
            trigger_type == "comment_to_dm"
            and automation.target_post_scope == "specific"
            and automation.target_post_id
            and post_id != automation.target_post_id
        ):
            return False
        return cls.matches_keywords(automation.keywords or [], automation.match_type, text)

    @classmethod
    def _upsert_contact_and_conversation(
        cls,
        db: Session,
        workspace_id: str,
        sender_ig_id: str,
        sender_username: str,
        trigger_type: str,
        inbound_text: str,
    ) -> tuple[Contact, Conversation, bool]:
        now = datetime.now(timezone.utc)
        contact = (
            db.query(Contact)
            .filter(Contact.workspace_id == workspace_id, Contact.ig_scoped_id == sender_ig_id)
            .first()
        )
        is_new_contact = False
        if not contact:
            is_new_contact = True
            contact = Contact(
                workspace_id=workspace_id,
                ig_scoped_id=sender_ig_id,
                username=sender_username.lstrip("@"),
                lead_source=trigger_type,
                first_interaction_at=now,
                last_interaction_at=now,
            )
            db.add(contact)
            db.flush()
        else:
            contact.last_interaction_at = now
            if sender_username and contact.username.startswith("ig_"):
                contact.username = sender_username.lstrip("@")

        ig_acc = (
            db.query(InstagramAccount)
            .filter(InstagramAccount.workspace_id == workspace_id, InstagramAccount.is_connected.is_(True))
            .first()
        )
        conv = (
            db.query(Conversation)
            .filter(Conversation.workspace_id == workspace_id, Conversation.contact_id == contact.id)
            .first()
        )
        is_new_conversation = False
        if not conv:
            is_new_conversation = True
            conv = Conversation(
                workspace_id=workspace_id,
                instagram_account_id=ig_acc.id if ig_acc else None,
                contact_id=contact.id,
                status="open",
                is_automated=True,
                unread_count=1,
                last_message_preview=inbound_text[:250],
                last_message_at=now,
                window_expires_at=now + timedelta(hours=24),
            )
            db.add(conv)
            db.flush()
            db.add(
                AnalyticsEvent(
                    workspace_id=workspace_id,
                    event_type="conversation_started",
                    trigger_type=trigger_type,
                    created_at=now,
                )
            )
        else:
            conv.last_message_preview = inbound_text[:250]
            conv.last_message_at = now
            conv.window_expires_at = now + timedelta(hours=24)

        if inbound_text:
            db.add(
                Message(
                    workspace_id=workspace_id,
                    conversation_id=conv.id,
                    direction="inbound",
                    sender_type="contact",
                    content=inbound_text,
                    created_at=now,
                )
            )
        db.flush()
        return contact, conv, (is_new_contact or is_new_conversation)

    @classmethod
    def _execute_workflow_graph(
        cls,
        db: Session,
        automation: Automation,
        contact: Contact,
        conv: Conversation,
        inbound_text: str,
        comment_id: Optional[str],
    ) -> list[dict]:
        """Traverse visual workflow nodes from trigger to end."""
        nodes = {n.node_key: n for n in automation.nodes}
        edges_by_source: dict[str, list[WorkflowConnection]] = {}
        for edge in automation.connections:
            edges_by_source.setdefault(edge.source_node_key, []).append(edge)

        trigger_nodes = [n for n in automation.nodes if n.node_type == "trigger"]
        if not trigger_nodes:
            return []

        steps_log: list[dict] = []
        current: Optional[WorkflowNode] = trigger_nodes[0]
        visited: set[str] = set()

        while current and current.node_key not in visited:
            visited.add(current.node_key)
            cfg = current.config or {}

            if current.node_type == "trigger":
                steps_log.append({"node": current.node_key, "type": "trigger", "status": "matched"})
                next_edges = edges_by_source.get(current.node_key, [])
                current = nodes.get(next_edges[0].target_node_key) if next_edges else None

            elif current.node_type == "condition":
                val = str(cfg.get("value", "")).lower()
                op = cfg.get("operator", "contains")
                text_lower = (inbound_text or "").lower()
                matched = (val in text_lower) if op == "contains" else (text_lower == val)
                steps_log.append({"node": current.node_key, "type": "condition", "result": matched})
                next_edges = edges_by_source.get(current.node_key, [])
                chosen = None
                for e in next_edges:
                    if matched and (e.source_handle in (None, "true", "yes")):
                        chosen = e
                        break
                    if not matched and e.source_handle in ("false", "no"):
                        chosen = e
                        break
                current = nodes.get(chosen.target_node_key) if chosen else None

            elif current.node_type in ("send_message", "send_link"):
                msg_text = cfg.get("message") or automation.dm_message or "Thanks for reaching out!"
                link_url = cfg.get("url") if current.node_type == "send_link" else None
                link_label = cfg.get("button_label") if current.node_type == "send_link" else None
                MessagingService.send_instagram_dm(
                    db=db,
                    workspace_id=automation.workspace_id,
                    conversation=conv,
                    recipient_ig_id=contact.ig_scoped_id,
                    text=msg_text,
                    link_url=link_url,
                    link_label=link_label,
                    automation_id=automation.id,
                    sender_type="automation",
                    comment_id=comment_id,
                )
                comment_id = None  # Only first reply can use comment_id private reply
                automation.dms_sent_count += 1
                steps_log.append({"node": current.node_key, "type": current.node_type, "status": "sent"})
                next_edges = edges_by_source.get(current.node_key, [])
                current = nodes.get(next_edges[0].target_node_key) if next_edges else None

            elif current.node_type == "delay":
                seconds = cfg.get("seconds", 5)
                steps_log.append({"node": current.node_key, "type": "delay", "seconds": seconds})
                next_edges = edges_by_source.get(current.node_key, [])
                current = nodes.get(next_edges[0].target_node_key) if next_edges else None

            elif current.node_type == "collect_info":
                field_name = cfg.get("field", "email")
                prompt_text = cfg.get("prompt", f"Could you share your {field_name}?")
                MessagingService.send_instagram_dm(
                    db=db,
                    workspace_id=automation.workspace_id,
                    conversation=conv,
                    recipient_ig_id=contact.ig_scoped_id,
                    text=prompt_text,
                    automation_id=automation.id,
                    sender_type="automation",
                )
                automation.dms_sent_count += 1
                steps_log.append({"node": current.node_key, "type": "collect_info", "field": field_name})
                next_edges = edges_by_source.get(current.node_key, [])
                current = nodes.get(next_edges[0].target_node_key) if next_edges else None

            elif current.node_type == "action":
                tag_name = cfg.get("tag_name")
                if cfg.get("action_type") == "add_tag" and tag_name:
                    tag = (
                        db.query(Tag)
                        .filter(Tag.workspace_id == automation.workspace_id, Tag.name == tag_name)
                        .first()
                    )
                    if not tag:
                        tag = Tag(workspace_id=automation.workspace_id, name=tag_name)
                        db.add(tag)
                        db.flush()
                    exists = (
                        db.query(ContactTag)
                        .filter(ContactTag.contact_id == contact.id, ContactTag.tag_id == tag.id)
                        .first()
                    )
                    if not exists:
                        db.add(ContactTag(contact_id=contact.id, tag_id=tag.id))
                steps_log.append({"node": current.node_key, "type": "action", "tag": tag_name})
                next_edges = edges_by_source.get(current.node_key, [])
                current = nodes.get(next_edges[0].target_node_key) if next_edges else None

            elif current.node_type == "end":
                steps_log.append({"node": current.node_key, "type": "end", "status": "completed"})
                break
            else:
                break

        return steps_log

    @classmethod
    def process_trigger(
        cls,
        db: Session,
        workspace_id: str,
        trigger_type: str,
        sender_ig_id: str,
        sender_username: str,
        text: str,
        post_id: Optional[str] = None,
        comment_id: Optional[str] = None,
        force_automation_id: Optional[str] = None,
    ) -> list[dict]:
        """Process an incoming Instagram event or simulation against active automations."""
        contact, conv, is_new_conv = cls._upsert_contact_and_conversation(
            db=db,
            workspace_id=workspace_id,
            sender_ig_id=sender_ig_id,
            sender_username=sender_username,
            trigger_type=trigger_type,
            inbound_text=text,
        )

        query = db.query(Automation).filter(Automation.workspace_id == workspace_id)
        if force_automation_id:
            automations = query.filter(Automation.id == force_automation_id).all()
        else:
            automations = query.filter(Automation.is_active.is_(True)).all()

        results: list[dict] = []
        for auto in automations:
            is_welcome = auto.trigger_type == "welcome_message" and is_new_conv
            matched = force_automation_id is not None or is_welcome or cls.matches_automation(
                auto, trigger_type, text, post_id
            )
            if not matched:
                continue

            now = datetime.now(timezone.utc)
            execution = AutomationExecution(
                workspace_id=workspace_id,
                automation_id=auto.id,
                contact_id=contact.id,
                trigger_source=trigger_type,
                trigger_payload={"username": sender_username, "text": text, "post_id": post_id},
                status="running",
                started_at=now,
            )
            db.add(execution)
            db.flush()

            try:
                if auto.nodes:
                    steps = cls._execute_workflow_graph(db, auto, contact, conv, text, comment_id)
                else:
                    MessagingService.send_instagram_dm(
                        db=db,
                        workspace_id=workspace_id,
                        conversation=conv,
                        recipient_ig_id=contact.ig_scoped_id,
                        text=auto.dm_message or "Thanks for reaching out!",
                        link_url=auto.dm_link_url,
                        link_label=auto.dm_link_label,
                        automation_id=auto.id,
                        sender_type="automation",
                        comment_id=comment_id,
                    )
                    auto.dms_sent_count += 1
                    steps = [{"step": "direct_dm", "status": "sent"}]

                auto.runs_count += 1
                auto.leads_captured_count += 1

                existing_lead = (
                    db.query(Lead)
                    .filter(Lead.workspace_id == workspace_id, Lead.contact_id == contact.id)
                    .first()
                )
                if not existing_lead:
                    db.add(
                        Lead(
                            workspace_id=workspace_id,
                            contact_id=contact.id,
                            automation_id=auto.id,
                            source=trigger_type,
                            captured_data={"username": contact.username, "trigger_text": text},
                            status="qualified",
                        )
                    )
                    db.add(
                        AnalyticsEvent(
                            workspace_id=workspace_id,
                            automation_id=auto.id,
                            event_type="lead_captured",
                            trigger_type=trigger_type,
                            created_at=now,
                        )
                    )

                execution.status = "completed"
                execution.steps_log = steps
                execution.completed_at = datetime.now(timezone.utc)
                results.append(
                    {
                        "automation_id": auto.id,
                        "automation_name": auto.name,
                        "execution_id": execution.id,
                        "conversation_id": conv.id,
                        "status": "completed",
                        "steps": steps,
                    }
                )
            except Exception as exc:
                logger.error("Automation %s failed: %s", auto.id, exc)
                execution.status = "failed"
                execution.error_message = str(exc)
                execution.completed_at = datetime.now(timezone.utc)
                results.append(
                    {
                        "automation_id": auto.id,
                        "automation_name": auto.name,
                        "execution_id": execution.id,
                        "status": "failed",
                        "error": str(exc),
                    }
                )

        db.commit()
        return results
