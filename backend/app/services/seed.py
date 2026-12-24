"""Default personal workspace initialization (no mock data)."""

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User, Workspace, WorkspaceMember


def ensure_default_workspace(db: Session) -> None:
    """Create a clean default creator workspace if none exists yet."""
    if db.query(User).first():
        return

    user = User(
        email="creator@autodm.local",
        full_name="Creator",
        hashed_password=hash_password("ChangeMeInProd123!"),
        onboarding_completed=True,
    )
    db.add(user)
    db.flush()

    ws = Workspace(
        name="Personal Studio",
        slug="personal-studio",
        owner_id=user.id,
        demo_mode=False,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.commit()
