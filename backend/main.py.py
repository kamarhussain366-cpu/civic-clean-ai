from fastapi import FastAPI
from contextlib import asynccontextmanager
from database import init_db
from routes.auth import router as auth_router
from routes.reports import router as reports_router
from routes.reputation import router as reputation_router
from services.reputation_service import recompute_all

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Database Initialization
    init_db()
    # Startup Backfill: Recalculate score for all existing citizen users
    try:
        recompute_all()
        print("Initial reputation scores recalculated successfully.")
    except Exception as e:
        print(f"Failed to recalculate initial scores: {e}")
    yield

app = FastAPI(title="Civic Clean AI", lifespan=lifespan)

# Register Routers
app.include_router(auth_router)
app.include_router(reports_router)
app.include_router(reputation_router)

@app.get("/")
def read_root():
    return {"message": "Civic Clean AI Backend Running"}