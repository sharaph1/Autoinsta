"""Database seed utilities for subscription plans and Demo Mode workspace data."""

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.automation import Automation, AutomationExecution, WorkflowConnection, WorkflowNode
from app.models.billing import Plan, Subscription
from app.models.instagram import InstagramAccount
from app.models.messaging import AnalyticsEvent, Contact, ContactTag, Conversation, Lead, Message, Tag
from app.models.user import User, Workspace, WorkspaceMember


def seed_plans(db: Session) -> None:
    """Ensure default subscription plans exist (dynamic limits stored in DB)."""
    plans = [
        {
            "code": "free",
            "name": "Starter Free",
            "price_monthly_cents": 0,
            "monthly_dm_limit": 500,
            "max_automations": 3,
            "max_ig_accounts": 1,
            "features": [
                "500 automated DMs / month",
                "Up to 3 active automations",
                "1 Instagram professional account",
                "Comment-to-DM & Keyword triggers",
            ],
        },
        {
            "code": "pro",
            "name": "Creator Pro",
            "price_monthly_cents": 2900,
            "monthly_dm_limit": 10000,
            "max_automations": 25,
            "max_ig_accounts": 3,
            "features": [
                "10,000 automated DMs / month",
                "25 active automations & Visual Flow Builder",
                "3 Instagram professional accounts",
                "Lead capture, CSV export & priority queue",
            ],
        },
        {
            "code": "scale",
            "name": "Growth Scale",
            "price_monthly_cents": 7900,
            "monthly_dm_limit": 100000,
            "max_automations": 250,
            "max_ig_accounts": 10,
            "features": [
                "100,000 automated DMs / month",
                "Unlimited visual workflows",
                "10 Instagram accounts & team seats",
                "Dedicated webhook throughput & audit logs",
            ],
        },
    ]
    for p in plans:
        existing = db.query(Plan).filter(Plan.code == p["code"]).first()
        if not existing:
            db.add(Plan(**p))
    db.commit()


def seed_demo_workspace(db: Session, workspace: Workspace, user: User) -> None:
    """Populate realistic Demo Mode data so users can explore and test within seconds."""
    if db.query(Automation).filter(Automation.workspace_id == workspace.id).first():
        return

    now = datetime.now(timezone.utc)

    ig_account = InstagramAccount(
        workspace_id=workspace.id,
        ig_user_id="demo_ig_17841405793187218",
        username="studio.velvet",
        name="Studio Velvet Design",
        account_type="CREATOR",
        followers_count=48200,
        is_connected=True,
        is_demo=True,
        connected_at=now - timedelta(days=14),
        last_synced_at=now - timedelta(minutes=12),
    )
    db.add(ig_account)
    db.flush()

    # Tags
    tag_guide = Tag(workspace_id=workspace.id, name="Guide Lead", color="#4F46E5")
    tag_vip = Tag(workspace_id=workspace.id, name="High Intent", color="#059669")
    tag_pricing = Tag(workspace_id=workspace.id, name="Pricing Inquiry", color="#D97706")
    db.add_all([tag_guide, tag_vip, tag_pricing])
    db.flush()

    # Automations
    auto_guide = Automation(
        workspace_id=workspace.id,
        instagram_account_id=ig_account.id,
        name="Comment 'GUIDE' -> Notion Kit Delivery",
        description="Automatically replies to reel comments and delivers the Notion Creator Kit link.",
        trigger_type="comment_to_dm",
        match_type="contains",
        keywords=["GUIDE", "KIT", "NOTION"],
        target_post_scope="all",
        comment_reply_enabled=True,
        comment_reply_text="Sent it over to your DMs! Check your message requests.",
        dm_message="Hey! Here is the Creator Notion Kit you requested. Let me know if you want the walkthrough video too.",
        dm_link_url="https://studio-velvet.example.com/notion-kit",
        dm_link_label="Download Notion Kit",
        is_active=True,
        is_draft=False,
        runs_count=342,
        dms_sent_count=338,
        leads_captured_count=129,
    )
    auto_price = Automation(
        workspace_id=workspace.id,
        instagram_account_id=ig_account.id,
        name="Keyword 'PRICE' -> Package Breakdown",
        description="Replies to DM inquiries containing PRICE or RATE with tier pricing.",
        trigger_type="keyword_dm",
        match_type="contains",
        keywords=["PRICE", "PRICING", "COST", "RATE"],
        dm_message="Thanks for reaching out! Our 1:1 Brand Sprint starts at $1,200 and includes full Figma + Framer handoff.",
        dm_link_url="https://studio-velvet.example.com/pricing",
        dm_link_label="View Packages",
        is_active=True,
        is_draft=False,
        runs_count=186,
        dms_sent_count=184,
        leads_captured_count=74,
    )
    auto_story = Automation(
        workspace_id=workspace.id,
        instagram_account_id=ig_account.id,
        name="Story Reply -> Early Access Waitlist",
        description="Sends waitlist invite when followers reply to product teaser stories.",
        trigger_type="story_reply",
        match_type="any",
        keywords=[],
        dm_message="Appreciate you replying to the story! Here is your early-access invite link with 20% off.",
        dm_link_url="https://studio-velvet.example.com/early-access",
        dm_link_label="Claim Early Access",
        is_active=True,
        is_draft=False,
        runs_count=94,
        dms_sent_count=91,
        leads_captured_count=41,
    )
    auto_welcome = Automation(
        workspace_id=workspace.id,
        instagram_account_id=ig_account.id,
        name="New Conversation Welcome Flow",
        description="Greets first-time DM senders with quick resource links.",
        trigger_type="welcome_message",
        match_type="any",
        keywords=[],
        dm_message="Welcome to Studio Velvet! Reply GUIDE for free templates or PRICE for studio availability.",
        is_active=False,
        is_draft=True,
        runs_count=0,
        dms_sent_count=0,
        leads_captured_count=0,
    )
    db.add_all([auto_guide, auto_price, auto_story, auto_welcome])
    db.flush()

    # Build a visual workflow graph for auto_guide
    nodes = [
        WorkflowNode(
            automation_id=auto_guide.id,
            node_key="node_trigger_1",
            node_type="trigger",
            label="Comment Trigger: GUIDE",
            position_x=120,
            position_y=120,
            config={"trigger_type": "comment_to_dm", "keywords": ["GUIDE", "KIT"], "match_type": "contains"},
        ),
        WorkflowNode(
            automation_id=auto_guide.id,
            node_key="node_condition_1",
            node_type="condition",
            label="Contains 'GUIDE'?",
            position_x=400,
            position_y=120,
            config={"field": "message_text", "operator": "contains", "value": "GUIDE"},
        ),
        WorkflowNode(
            automation_id=auto_guide.id,
            node_key="node_send_link_1",
            node_type="send_link",
            label="Send Notion Kit Link",
            position_x=680,
            position_y=80,
            config={
                "message": auto_guide.dm_message,
                "url": auto_guide.dm_link_url,
                "button_label": "Download Notion Kit",
            },
        ),
        WorkflowNode(
            automation_id=auto_guide.id,
            node_key="node_action_1",
            node_type="action",
            label="Tag: Guide Lead",
            position_x=960,
            position_y=80,
            config={"action_type": "add_tag", "tag_name": "Guide Lead"},
        ),
        WorkflowNode(
            automation_id=auto_guide.id,
            node_key="node_end_1",
            node_type="end",
            label="Complete Flow",
            position_x=1220,
            position_y=80,
            config={},
        ),
    ]
    edges = [
        WorkflowConnection(
            automation_id=auto_guide.id,
            edge_key="e1",
            source_node_key="node_trigger_1",
            target_node_key="node_condition_1",
        ),
        WorkflowConnection(
            automation_id=auto_guide.id,
            edge_key="e2",
            source_node_key="node_condition_1",
            target_node_key="node_send_link_1",
            source_handle="true",
            label="Matched",
        ),
        WorkflowConnection(
            automation_id=auto_guide.id,
            edge_key="e3",
            source_node_key="node_send_link_1",
            target_node_key="node_action_1",
        ),
        WorkflowConnection(
            automation_id=auto_guide.id,
            edge_key="e4",
            source_node_key="node_action_1",
            target_node_key="node_end_1",
        ),
    ]
    db.add_all(nodes + edges)

    # Contacts, Conversations, Messages, Leads
    sample_contacts = [
        ("ig_c_101", "maya.chen", "Maya Chen", "maya@chenstudio.co", "comment_to_dm", tag_guide, "GUIDE please!"),
        ("ig_c_102", "alex.rivera", "Alex Rivera", "alex@rivera.io", "keyword_dm", tag_pricing, "Hey! What is your PRICE for a brand sprint?"),
        ("ig_c_103", "elena.rostova", "Elena Rostova", "elena@rostova.design", "story_reply", tag_vip, "Love this sneak peek, count me in!"),
        ("ig_c_104", "marcus.vance", "Marcus Vance", None, "comment_to_dm", tag_guide, "Send the NOTION kit!"),
    ]
    for idx, (ig_id, uname, fname, email, src, tag, inbound_text) in enumerate(sample_contacts):
        c = Contact(
            workspace_id=workspace.id,
            ig_scoped_id=ig_id,
            username=uname,
            full_name=fname,
            email=email,
            lead_source=src,
            first_interaction_at=now - timedelta(days=5 - idx),
            last_interaction_at=now - timedelta(hours=idx * 3 + 1),
        )
        db.add(c)
        db.flush()
        db.add(ContactTag(contact_id=c.id, tag_id=tag.id))

        conv = Conversation(
            workspace_id=workspace.id,
            instagram_account_id=ig_account.id,
            contact_id=c.id,
            status="open",
            is_automated=True,
            unread_count=1 if idx == 0 else 0,
            last_message_preview=auto_guide.dm_message[:120] if idx in (0, 3) else auto_price.dm_message[:120],
            last_message_at=now - timedelta(hours=idx * 2 + 1),
            window_expires_at=now + timedelta(hours=20),
        )
        db.add(conv)
        db.flush()

        db.add(
            Message(
                workspace_id=workspace.id,
                conversation_id=conv.id,
                direction="inbound",
                sender_type="contact",
                content=inbound_text,
                created_at=now - timedelta(hours=idx * 2 + 1, minutes=2),
            )
        )
        reply_auto = auto_guide if src == "comment_to_dm" else (auto_price if src == "keyword_dm" else auto_story)
        db.add(
            Message(
                workspace_id=workspace.id,
                conversation_id=conv.id,
                automation_id=reply_auto.id,
                direction="outbound",
                sender_type="automation",
                content=reply_auto.dm_message,
                link_url=reply_auto.dm_link_url,
                created_at=now - timedelta(hours=idx * 2 + 1),
            )
        )
        db.add(
            Lead(
                workspace_id=workspace.id,
                contact_id=c.id,
                automation_id=reply_auto.id,
                source=src,
                captured_data={"username": uname, "email": email} if email else {"username": uname},
                status="qualified",
            )
        )
        db.add(
            AutomationExecution(
                workspace_id=workspace.id,
                automation_id=reply_auto.id,
                contact_id=c.id,
                trigger_source=src,
                trigger_payload={"text": inbound_text, "username": uname},
                status="completed",
                steps_log=[{"step": "trigger_matched", "ok": True}, {"step": "dm_sent", "ok": True}],
                started_at=now - timedelta(hours=idx * 2 + 1),
                completed_at=now - timedelta(hours=idx * 2 + 1),
            )
        )

    # Seed 14 days of AnalyticsEvents for rich charts
    daily_counts = [18, 24, 21, 35, 42, 38, 51, 47, 56, 63, 58, 72, 69, 84]
    for day_offset, count in enumerate(daily_counts):
        event_time = now - timedelta(days=13 - day_offset)
        for i in range(count // 6 + 2):
            db.add(
                AnalyticsEvent(
                    workspace_id=workspace.id,
                    automation_id=auto_guide.id if i % 2 == 0 else auto_price.id,
                    event_type="dm_sent",
                    trigger_type="comment_to_dm" if i % 2 == 0 else "keyword_dm",
                    created_at=event_time,
                )
            )
            if i % 3 == 0:
                db.add(
                    AnalyticsEvent(
                        workspace_id=workspace.id,
                        automation_id=auto_guide.id,
                        event_type="lead_captured",
                        trigger_type="comment_to_dm",
                        created_at=event_time,
                    )
                )

    sub = db.query(Subscription).filter(Subscription.workspace_id == workspace.id).first()
    if sub:
        sub.dms_used_current_period = 142

    db.commit()


def ensure_demo_user(db: Session) -> None:
    """Create a default demo account for instant one-click login if DB is empty."""
    demo_email = "demo@autodm.app"
    if db.query(User).filter(User.email == demo_email).first():
        return
    user = User(
        email=demo_email,
        full_name="Avery Lin",
        hashed_password=hash_password("DemoPass123!"),
        onboarding_completed=True,
    )
    db.add(user)
    db.flush()

    ws = Workspace(
        name="Studio Velvet",
        slug="studio-velvet-demo",
        owner_id=user.id,
        demo_mode=True,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))

    free_plan = db.query(Plan).filter(Plan.code == "free").first()
    if free_plan:
        db.add(Subscription(workspace_id=ws.id, plan_id=free_plan.id, status="active"))
    db.commit()
    seed_demo_workspace(db, ws, user)
