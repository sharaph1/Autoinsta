"""FastAPI application entrypoint for Instagram AutoDM SaaS."""

from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging import logger
from app.core.rate_limit import rate_limit_dependency
from app.models import *  # noqa: F401, F403 - register all SQLAlchemy models
from app.modules.analytics.router import router as analytics_router
from app.modules.audience.router import router as audience_router
from app.modules.auth.router import router as auth_router
from app.modules.automations.router import router as automations_router
from app.modules.billing.router import router as billing_router
from app.modules.inbox.router import router as inbox_router
from app.modules.instagram.router import router as instagram_router
from app.modules.webhooks.router import router as webhooks_router
from app.modules.workflows.router import router as workflows_router
from app.modules.workspaces.router import router as workspaces_router
from app.services.seed import ensure_demo_user, seed_plans

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing SQLite/SQLAlchemy database tables...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_plans(db)
        ensure_demo_user(db)
    finally:
        db.close()
    logger.info("Instagram AutoDM backend ready.")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(rate_limit_dependency)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "meta_configured": settings.meta_configured,
    }


prefix = settings.API_V1_PREFIX
app.include_router(auth_router, prefix=prefix)
app.include_router(workspaces_router, prefix=prefix)
app.include_router(instagram_router, prefix=prefix)
app.include_router(webhooks_router, prefix=prefix)
app.include_router(automations_router, prefix=prefix)
app.include_router(workflows_router, prefix=prefix)
app.include_router(inbox_router, prefix=prefix)
app.include_router(audience_router, prefix=prefix)
app.include_router(analytics_router, prefix=prefix)
app.include_router(billing_router, prefix=prefix)
