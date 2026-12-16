from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import SessionLocal, ensure_schema_migrations
from app.routers import (
    analytics,
    auth,
    doctors,
    documents,
    patients,
    questionnaire,
    queue,
    summaries,
    triage,
)
from app.utils.config import get_settings
from app.utils.seed import seed_demo_data

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_schema_migrations()
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="CareBridge API",
    description=(
        "CareBridge: AI-Assisted Pre-Consultation Patient History Digitization and Management System. "
        "Assistive pre-consultation tool only; does not independently diagnose or prescribe."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(questionnaire.router)
app.include_router(documents.router)
app.include_router(triage.router)
app.include_router(summaries.router)
app.include_router(queue.router)
app.include_router(doctors.router)
app.include_router(analytics.router)


@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "safety_notice": "Assistive pre-consultation system; requires clinician verification.",
    }
