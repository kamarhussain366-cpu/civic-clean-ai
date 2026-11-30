import time
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Query
from ..services.hotspot_service import get_hotspot_predictions

router = APIRouter(prefix="/api/hotspots", tags=["hotspots"])

# In-memory cache for 1 hour (3600 seconds)
_CACHE = {
    "timestamp": None,
    "data": None
}
CACHE_TTL_SECONDS = 3600


@router.get("/predict")
def predict_hotspots(force_refresh: bool = Query(False, description="Bypass in-memory cache and recompute")):
    """
    Predictive Garbage Hotspot Detection & Risk Forecasting Endpoint.
    Uses DBSCAN geospatial density clustering and Exponential Smoothing forecasting.
    Results are cached in memory for 1 hour (3600s).
    """
    global _CACHE
    now = time.time()

    # Check if cached data is still valid
    if (
        not force_refresh
        and _CACHE["data"] is not None
        and _CACHE["timestamp"] is not None
        and (now - _CACHE["timestamp"]) < CACHE_TTL_SECONDS
    ):
        age_seconds = int(now - _CACHE["timestamp"])
        return {
            "status": "success",
            "cached": True,
            "cache_age_seconds": age_seconds,
            "cache_ttl_seconds": CACHE_TTL_SECONDS,
            "total_hotspots": len(_CACHE["data"]),
            "hotspots": _CACHE["data"]
        }

    # Recompute predictions
    predictions = get_hotspot_predictions()

    # Update cache
    _CACHE["timestamp"] = now
    _CACHE["data"] = predictions

    return {
        "status": "success",
        "cached": False,
        "cache_age_seconds": 0,
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
        "total_hotspots": len(predictions),
        "hotspots": predictions
    }
