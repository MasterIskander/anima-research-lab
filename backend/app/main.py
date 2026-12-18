from fastapi import FastAPI

from app.api.routes.agents import router as agents_router
from app.api.routes.claims import claims_router, evidence_router
from app.api.routes.events import router as events_router
from app.api.routes.health import router as health_router
from app.api.routes.model_profiles import router as model_profiles_router
from app.api.routes.registry import (
    hypotheses_router,
    programmes_router,
    projects_router,
    questions_router,
)
from app.api.routes.runs import router as runs_router
from app.core.config import settings
from app.core.logging import configure_logging


configure_logging(settings.log_level)

app = FastAPI(
    title="ANIMA API",
    description="Open AI Research Laboratory",
    version="0.1.0",
)

app.include_router(health_router)
app.include_router(programmes_router)
app.include_router(projects_router)
app.include_router(questions_router)
app.include_router(hypotheses_router)
app.include_router(claims_router)
app.include_router(evidence_router)
app.include_router(events_router)
app.include_router(runs_router)
app.include_router(agents_router)
app.include_router(model_profiles_router)