"""Comprehensive backend integration tests for Instagram AutoDM SaaS."""

import hashlib
import hmac
import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

# Ensure backend package is importable and use an isolated test SQLite DB
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ["DATABASE_URL"] = "sqlite:///./test_autodm.db"
os.environ["META_APP_SECRET"] = "test_meta_secret_123"
os.environ["META_WEBHOOK_VERIFY_TOKEN"] = "test_verify_token"

from app.core.database import Base, engine
from app.main import app


@pytest.fixture(scope="module")
def client():
    if os.path.exists("./test_autodm.db"):
        os.remove("./test_autodm.db")
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if os.path.exists("./test_autodm.db"):
        os.remove("./test_autodm.db")


def test_health_check(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_auth_register_login_and_tenant_isolation(client: TestClient):
    reg1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice Creator",
            "password": "Password123!",
            "workspace_name": "Alice Studio",
            "load_demo_data": True,
        },
    )
    assert reg1.status_code == 201
    data1 = reg1.json()
    token1 = data1["access_token"]
    ws1_id = data1["workspace"]["id"]

    reg2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "bob@example.com",
            "full_name": "Bob Brand",
            "password": "Password123!",
            "workspace_name": "Bob Brand",
            "load_demo_data": False,
        },
    )
    assert reg2.status_code == 201
    token2 = reg2.json()["access_token"]

    # Bob cannot access Alice's workspace
    forbidden = client.get(
        "/api/v1/automations",
        headers={"Authorization": f"Bearer {token2}", "X-Workspace-Id": ws1_id},
    )
    assert forbidden.status_code == 403

    # Alice can login
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_automation_create_workflow_and_simulate(client: TestClient):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Password123!"},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Free plan has max 3 active automations (demo data seeds 3 active); verify limit is enforced
    limit_res = client.post(
        "/api/v1/automations",
        headers=headers,
        json={
            "name": "Over Limit DM",
            "trigger_type": "comment_to_dm",
            "keywords": ["TEST"],
            "dm_message": "Test",
            "is_active": True,
        },
    )
    assert limit_res.status_code == 403

    # Upgrade to Pro plan to unlock 25 active automations
    upgrade_res = client.post(
        "/api/v1/billing/subscription/change",
        headers=headers,
        json={"plan_code": "pro"},
    )
    assert upgrade_res.status_code == 200

    # Create a Comment-to-DM automation
    create_res = client.post(
        "/api/v1/automations",
        headers=headers,
        json={
            "name": "Test Checklist DM",
            "trigger_type": "comment_to_dm",
            "match_type": "contains",
            "keywords": ["CHECKLIST"],
            "dm_message": "Here is your launch checklist!",
            "dm_link_url": "https://example.com/checklist",
            "dm_link_label": "Open Checklist",
            "is_active": True,
        },
    )
    assert create_res.status_code == 201
    auto_id = create_res.json()["id"]

    # Verify visual workflow was auto-generated and can be fetched & saved
    wf_res = client.get(f"/api/v1/workflows/{auto_id}", headers=headers)
    assert wf_res.status_code == 200
    wf_data = wf_res.json()
    assert len(wf_data["nodes"]) == 3

    save_res = client.put(
        f"/api/v1/workflows/{auto_id}",
        headers=headers,
        json={
            "nodes": wf_data["nodes"],
            "connections": wf_data["connections"],
        },
    )
    assert save_res.status_code == 200
    assert save_res.json()["validation"]["valid"] is True

    # Simulate a comment trigger
    sim_res = client.post(
        "/api/v1/automations/simulate",
        headers=headers,
        json={
            "trigger_type": "comment_to_dm",
            "sender_username": "test.follower",
            "text": "Send me the CHECKLIST please!",
        },
    )
    assert sim_res.status_code == 200
    sim_data = sim_res.json()
    assert sim_data["matched_count"] >= 1
    assert sim_data["executions"][0]["status"] == "completed"

    # Verify conversation appeared in Inbox
    conv_res = client.get("/api/v1/inbox/conversations?q=test.follower", headers=headers)
    assert conv_res.status_code == 200
    assert len(conv_res.json()) == 1


def test_meta_webhook_verification_and_idempotency(client: TestClient):
    # GET challenge
    bad_verify = client.get(
        "/api/v1/webhooks/instagram?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=123"
    )
    assert bad_verify.status_code == 403

    good_verify = client.get(
        "/api/v1/webhooks/instagram?hub.mode=subscribe&hub.verify_token=test_verify_token&hub.challenge=98765"
    )
    assert good_verify.status_code == 200
    assert good_verify.text == "98765"

    # POST webhook with HMAC signature
    payload = {
        "object": "instagram",
        "entry": [
            {
                "id": "demo_ig_17841405793187218",
                "changes": [
                    {
                        "field": "comments",
                        "value": {
                            "id": "comment_999",
                            "text": "GUIDE",
                            "from": {"id": "ig_user_555", "username": "webhook.tester"},
                            "media": {"id": "media_111"},
                        },
                    }
                ],
            }
        ],
    }
    raw = json.dumps(payload).encode("utf-8")
    sig = "sha256=" + hmac.new(b"test_meta_secret_123", raw, hashlib.sha256).hexdigest()

    # Invalid signature rejected
    bad_post = client.post(
        "/api/v1/webhooks/instagram",
        content=raw,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert bad_post.status_code == 403

    # Valid signature accepted
    ok_post = client.post(
        "/api/v1/webhooks/instagram",
        content=raw,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
    )
    assert ok_post.status_code == 200
    assert ok_post.json()["status"] == "accepted"

    # Duplicate payload ignored idempotently
    dup_post = client.post(
        "/api/v1/webhooks/instagram",
        content=raw,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
    )
    assert dup_post.status_code == 200
    assert dup_post.json()["status"] == "duplicate_ignored"


def test_analytics_audience_and_billing(client: TestClient):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    analytics = client.get("/api/v1/analytics/overview?period=14d", headers=headers)
    assert analytics.status_code == 200
    assert "kpis" in analytics.json()
    assert len(analytics.json()["chart"]) == 14

    contacts = client.get("/api/v1/audience/contacts", headers=headers)
    assert contacts.status_code == 200
    assert len(contacts.json()) >= 4

    csv_res = client.get("/api/v1/audience/export", headers=headers)
    assert csv_res.status_code == 200
    assert "Username,Full Name" in csv_res.text

    sub_res = client.get("/api/v1/billing/subscription", headers=headers)
    assert sub_res.status_code == 200
    assert sub_res.json()["plan"]["code"] == "pro"
