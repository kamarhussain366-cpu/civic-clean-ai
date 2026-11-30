"""
Module 9 — Campaign Scheduler Routes
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Literal

from ..services import campaign_service as cs

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])

# Ensure tables exist at import time
cs.ensure_tables()


# ── endpoints ─────────────────────────────────────────────────────────────────

@router.post("/plan")
def plan_campaigns():
    """Generate / refresh the campaign plan from current hotspots."""
    try:
        result = cs.plan_campaigns()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return result


@router.get("")
def get_campaigns():
    """List all campaigns with stop counts."""
    return cs.list_campaigns()


@router.get("/plans")
def get_campaign_plans():
    """Return all campaign_plans rows (crew, day, stop order, lat/lon)."""
    return cs.campaign_plans_detail()


@router.get("/kpis")
def get_kpis():
    """Return aggregate KPIs for the Impact Dashboard."""
    return cs.campaign_kpis()


@router.get("/notifications/{user_id}")
def get_notifications(user_id: int):
    """Fetch all nudge notifications for a citizen."""
    return cs.get_notifications(user_id)


class RespondBody(BaseModel):
    response: Literal["accepted", "declined"]


@router.post("/notifications/{notif_id}/respond")
def respond_notification(notif_id: int, body: RespondBody):
    """Citizen joins or dismisses a campaign invitation."""
    try:
        return cs.respond_notification(notif_id, body.response)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
