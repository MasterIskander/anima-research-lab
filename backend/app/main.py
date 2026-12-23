from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.application.runtime import recover_interrupted_runs
from app.infrastructure.database import SessionLocal

from app.api.routes.agents import router as agents_router
from app.api.routes.claims import claims_router, evidence_router
from app.api.routes.demonstration import router as demonstration_router
from app.api.routes.events import router as events_router
from app.api.routes.health import router as health_router
from app.api.routes.model_profiles import router as model_profiles_router
from app.api.routes.provenance import router as provenance_router
from app.api.routes.registry import (
    hypotheses_router,
    programmes_router,
    projects_router,
    questions_router,
)
from app.api.routes.runs import router as runs_router
from app.api.routes.steps import router as steps_router
from app.api.routes.stream import router as stream_router
from app.core.config import settings
from app.core.logging import configure_logging


configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Fail runs left in progress by the previous process of this single backend."""

    session = SessionLocal()
    try:
        recover_interrupted_runs(session)
    finally:
        session.close()
    yield


app = FastAPI(
    title="ANIMA API",
    description="Open AI Research Laboratory",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router)
app.include_router(programmes_router)
app.include_router(projects_router)
app.include_router(questions_router)
app.include_router(hypotheses_router)
app.include_router(claims_router)
app.include_router(evidence_router)
app.include_router(events_router)
app.include_router(demonstration_router)
app.include_router(runs_router)
app.include_router(steps_router)
app.include_router(stream_router)
app.include_router(provenance_router)
app.include_router(agents_router)
app.include_router(model_profiles_router)