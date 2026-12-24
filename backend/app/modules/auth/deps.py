"""Personal workspace resolution dependencies (no login gate required)."""

from typing import Optional
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User, Workspace, WorkspaceMember
from app.services.seed import ensure_default_workspace

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials and credentials.credentials:
        payload = decode_access_token(credentials.credentials)
        if payload and "sub" in payload:
            user = db.query(User).filter(User.id == payload["sub"], User.is_active.is_(True)).first()
            if user:
                return user

    user = db.query(User).filter(User.is_active.is_(True)).order_by(User.created_at.asc()).first()
    if not user:
        ensure_default_workspace(db)
        user = db.query(User).filter(User.is_active.is_(True)).order_by(User.created_at.asc()).first()
    return user


def get_current_workspace(
    x_workspace_id: Optional[str] = Header(default=None, alias="X-Workspace-Id"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Workspace:
    query = (
        db.query(Workspace)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .filter(WorkspaceMember.user_id == current_user.id)
    )
    if x_workspace_id:
        workspace = query.filter(Workspace.id == x_workspace_id).first()
        if workspace:
            return workspace

    workspace = query.order_by(Workspace.created_at.asc()).first()
    if not workspace:
        ensure_default_workspace(db)
        workspace = db.query(Workspace).order_by(Workspace.created_at.asc()).first()
    return workspace
