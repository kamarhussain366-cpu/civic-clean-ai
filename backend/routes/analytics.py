from fastapi import APIRouter

from ..services import analytics_service as a

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/kpis")
def get_kpis():
    return a.kpis()


@router.get("/wards")
def get_wards():
    return a.ward_matrix()


@router.get("/trend")
def get_trend(days: int = 14):
    return a.trend(max(1, min(days, 90)))


@router.get("/heatmap")
def get_heatmap():
    return a.heatmap()


@router.get("/verification-feed")
def get_feed(limit: int = 10):
    return a.verification_feed(max(1, min(limit, 50)))
