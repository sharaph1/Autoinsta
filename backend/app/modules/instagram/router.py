"""Official Meta Instagram OAuth & Account Connection endpoints."""

from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_access_token, decode_access_token, decrypt_secret, encrypt_secret
from app.models.instagram import InstagramAccount, OAuthToken
from app.models.user import AuditLog, User, Workspace
from app.modules.auth.deps import get_current_user, get_current_workspace

router = APIRouter(prefix="/instagram", tags=["Instagram Integration"])
settings = get_settings()

INSTAGRAM_OAUTH_SCOPES = [
    "instagram_business_basic",
    "instagram_business_manage_comments",
    "instagram_business_manage_messages",
]


class DemoConnectRequest(BaseModel):
    username: str = "studio.velvet"
    name: str = "Studio Velvet Design"
    account_type: str = "CREATOR"


def _serialize_account(acc: InstagramAccount) -> dict:
    expires_at = acc.oauth_token.expires_at.isoformat() if acc.oauth_token and acc.oauth_token.expires_at else None
    return {
        "id": acc.id,
        "ig_user_id": acc.ig_user_id,
        "username": acc.username,
        "name": acc.name,
        "account_type": acc.account_type,
        "profile_picture_url": acc.profile_picture_url,
        "followers_count": acc.followers_count,
        "is_connected": acc.is_connected,
        "is_demo": acc.is_demo,
        "connected_at": acc.connected_at.isoformat(),
        "token_expires_at": expires_at,
    }


@router.get("/status")
def get_instagram_status(
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    accounts = (
        db.query(InstagramAccount)
        .filter(InstagramAccount.workspace_id == workspace.id, InstagramAccount.is_connected.is_(True))
        .order_by(InstagramAccount.connected_at.desc())
        .all()
    )
    return {
        "meta_configured": settings.meta_configured,
        "demo_mode": workspace.demo_mode,
        "connected": len(accounts) > 0,
        "accounts": [_serialize_account(acc) for acc in accounts],
    }


@router.get("/connect-url")
def get_oauth_connect_url(
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
):
    if not settings.meta_configured:
        return {
            "configured": False,
            "url": None,
            "message": (
                "Meta App credentials (META_APP_ID and META_APP_SECRET) are not configured in .env. "
                "Use Demo Mode for testing or add your Meta App credentials to connect a live Instagram Professional account."
            ),
        }

    state_token = create_access_token(
        subject=current_user.id,
        extra_claims={"workspace_id": workspace.id, "purpose": "ig_oauth"},
        expires_delta=timedelta(minutes=15),
    )
    params = urlencode(
        {
            "client_id": settings.META_APP_ID,
            "redirect_uri": settings.META_REDIRECT_URI,
            "response_type": "code",
            "scope": ",".join(INSTAGRAM_OAUTH_SCOPES),
            "state": state_token,
        }
    )
    return {
        "configured": True,
        "url": f"https://www.instagram.com/oauth/authorize?{params}",
    }


@router.get("/callback")
def oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
):
    """Official Meta Instagram OAuth callback: exchanges code for encrypted long-lived token."""
    if not settings.meta_configured:
        raise HTTPException(status_code=400, detail="Meta App credentials are not configured.")

    claims = decode_access_token(state)
    if not claims or claims.get("purpose") != "ig_oauth" or not claims.get("workspace_id"):
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state parameter.")

    workspace_id = claims["workspace_id"]
    user_id = claims["sub"]

    with httpx.Client(timeout=15.0) as client:
        # 1. Exchange authorization code for short-lived token
        token_resp = client.post(
            "https://api.instagram.com/oauth/access_token",
            data={
                "client_id": settings.META_APP_ID,
                "client_secret": settings.META_APP_SECRET,
                "grant_type": "authorization_code",
                "redirect_uri": settings.META_REDIRECT_URI,
                "code": code,
            },
        )
        if token_resp.status_code >= 400:
            raise HTTPException(status_code=400, detail=f"Meta OAuth exchange failed: {token_resp.text}")
        short_data = token_resp.json()
        short_token = short_data.get("access_token")

        # 2. Exchange for 60-day long-lived token
        ll_resp = client.get(
            "https://graph.instagram.com/access_token",
            params={
                "grant_type": "ig_exchange_token",
                "client_secret": settings.META_APP_SECRET,
                "access_token": short_token,
            },
        )
        ll_data = ll_resp.json() if ll_resp.status_code < 400 else {}
        final_token = ll_data.get("access_token", short_token)
        expires_in = ll_data.get("expires_in", 5184000)

        # 3. Fetch Instagram Professional profile
        me_resp = client.get(
            f"https://graph.instagram.com/{settings.META_GRAPH_API_VERSION}/me",
            params={
                "fields": "user_id,username,name,account_type,profile_picture_url,followers_count",
                "access_token": final_token,
            },
        )
        if me_resp.status_code >= 400:
            raise HTTPException(status_code=400, detail=f"Failed to fetch IG profile: {me_resp.text}")
        profile = me_resp.json()

    ig_user_id = str(profile.get("user_id") or profile.get("id"))
    account = (
        db.query(InstagramAccount)
        .filter(
            InstagramAccount.workspace_id == workspace_id,
            InstagramAccount.ig_user_id == ig_user_id,
        )
        .first()
    )
    now = datetime.now(timezone.utc)
    if not account:
        account = InstagramAccount(
            workspace_id=workspace_id,
            ig_user_id=ig_user_id,
            username=profile.get("username", "instagram_user"),
            name=profile.get("name"),
            account_type=profile.get("account_type", "BUSINESS"),
            profile_picture_url=profile.get("profile_picture_url"),
            followers_count=profile.get("followers_count", 0),
            is_connected=True,
            is_demo=False,
            connected_at=now,
            last_synced_at=now,
        )
        db.add(account)
        db.flush()
    else:
        account.username = profile.get("username", account.username)
        account.name = profile.get("name", account.name)
        account.followers_count = profile.get("followers_count", account.followers_count)
        account.is_connected = True
        account.is_demo = False
        account.last_synced_at = now

    encrypted = encrypt_secret(final_token)
    expires_at = now + timedelta(seconds=int(expires_in))
    if account.oauth_token:
        account.oauth_token.encrypted_access_token = encrypted
        account.oauth_token.expires_at = expires_at
        account.oauth_token.last_refreshed_at = now
    else:
        db.add(
            OAuthToken(
                instagram_account_id=account.id,
                encrypted_access_token=encrypted,
                scopes=",".join(INSTAGRAM_OAUTH_SCOPES),
                expires_at=expires_at,
                last_refreshed_at=now,
            )
        )

    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if ws:
        ws.demo_mode = False

    db.add(
        AuditLog(
            workspace_id=workspace_id,
            user_id=user_id,
            action="instagram.connected",
            resource_type="instagram_account",
            resource_id=account.id,
            metadata_json={"username": account.username},
        )
    )
    db.commit()
    return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?ig=connected")


@router.post("/demo/connect")
def connect_demo_account(
    payload: DemoConnectRequest,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explicitly connect a Demo Mode Instagram account (clearly marked is_demo=True)."""
    now = datetime.now(timezone.utc)
    existing = (
        db.query(InstagramAccount)
        .filter(InstagramAccount.workspace_id == workspace.id, InstagramAccount.is_demo.is_(True))
        .first()
    )
    if existing:
        existing.is_connected = True
        existing.username = payload.username.lstrip("@")
        existing.name = payload.name
        existing.last_synced_at = now
        account = existing
    else:
        account = InstagramAccount(
            workspace_id=workspace.id,
            ig_user_id=f"demo_ig_{workspace.id[:8]}",
            username=payload.username.lstrip("@"),
            name=payload.name,
            account_type=payload.account_type,
            followers_count=14800,
            is_connected=True,
            is_demo=True,
            connected_at=now,
            last_synced_at=now,
        )
        db.add(account)

    workspace.demo_mode = True
    db.add(
        AuditLog(
            workspace_id=workspace.id,
            user_id=current_user.id,
            action="instagram.demo_connected",
            resource_type="instagram_account",
            resource_id=account.id,
        )
    )
    db.commit()
    db.refresh(account)
    return _serialize_account(account)


@router.post("/{account_id}/refresh")
def refresh_instagram_token(
    account_id: str,
    workspace: Workspace = Depends(get_current_workspace),
    db: Session = Depends(get_db),
):
    account = (
        db.query(InstagramAccount)
        .filter(InstagramAccount.id == account_id, InstagramAccount.workspace_id == workspace.id)
        .first()
    )
    if not account:
        raise HTTPException(status_code=404, detail="Instagram account not found.")
    if account.is_demo:
        return {"message": "Demo account does not require Meta token refresh.", "is_demo": True}
    if not account.oauth_token:
        raise HTTPException(status_code=400, detail="No OAuth token stored for this account.")

    current_token = decrypt_secret(account.oauth_token.encrypted_access_token)
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(
            "https://graph.instagram.com/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": current_token},
        )
        if resp.status_code >= 400:
            raise HTTPException(status_code=400, detail=f"Token refresh failed: {resp.text}")
        data = resp.json()

    now = datetime.now(timezone.utc)
    account.oauth_token.encrypted_access_token = encrypt_secret(data["access_token"])
    account.oauth_token.expires_at = now + timedelta(seconds=int(data.get("expires_in", 5184000)))
    account.oauth_token.last_refreshed_at = now
    db.commit()
    return {"message": "Token refreshed successfully.", "expires_at": account.oauth_token.expires_at.isoformat()}


@router.post("/{account_id}/disconnect")
def disconnect_instagram_account(
    account_id: str,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    account = (
        db.query(InstagramAccount)
        .filter(InstagramAccount.id == account_id, InstagramAccount.workspace_id == workspace.id)
        .first()
    )
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instagram account not found.")

    account.is_connected = False
    if account.oauth_token:
        db.delete(account.oauth_token)

    db.add(
        AuditLog(
            workspace_id=workspace.id,
            user_id=current_user.id,
            action="instagram.disconnected",
            resource_type="instagram_account",
            resource_id=account.id,
        )
    )
    db.commit()
    return {"disconnected": True, "id": account.id}
