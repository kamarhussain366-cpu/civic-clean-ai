import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .database import init_db
from .routes.auth import router as auth_router
from .routes.reports import router as reports_router
from .routes.routing import router as routing_router
from .routes.hotspots import router as hotspots_router
from .routes.cleanup import router as cleanup_router
from .routes.reputation import router as reputation_router
from .routes.segregation import router as segregation_router
from .routes.analytics import router as analytics_router
from .routes.campaigns import router as campaigns_router

from .seed_data import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure database tables exist
    init_db()
    # Seed initial test data if empty
    try:
        seed_database()
    except Exception as e:
        print(f"Seed notice: {e}")
    yield


app = FastAPI(
    title="Civic Clean AI API",
    description="Civic Cleanliness Reporting & Management System API",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure uploads folder exists and mount static files
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Include routes
app.include_router(auth_router)
app.include_router(reports_router)
app.include_router(routing_router)
app.include_router(hotspots_router)
app.include_router(cleanup_router)
app.include_router(reputation_router)
app.include_router(segregation_router)
app.include_router(analytics_router)
app.include_router(campaigns_router)


@app.get("/")
def read_root():
    return {
        "app": "Civic Clean AI API",
        "status": "online",
        "docs_url": "/docs"
    }


@app.get("/api/health")
def health_check():
    return {"status": "ok", "database": "connected"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
