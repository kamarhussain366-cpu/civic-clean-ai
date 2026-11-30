import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Query, HTTPException
from ..database import get_db
from ..models.report import ReportResponse
from ..services.routing_service import compute_optimal_routes, haversine_distance

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/routes", tags=["routes"])


@router.get("/optimize")
def optimize_truck_routes(
    depot_lat: float = Query(..., description="Depot / Headquarters Latitude (required)"),
    depot_lon: float = Query(..., description="Depot / Headquarters Longitude (required)"),
    num_trucks: int = Query(2, ge=1, le=10, description="Number of garbage pickup trucks (default 2)")
):
    """
    Optimizes municipal truck routes to collect pending and in-progress garbage reports.
    Uses Google OR-Tools to solve the Vehicle Routing Problem (VRP).
    """
    # 1. Fetch only unresolved reports ('Pending' and 'In Progress')
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT r.*, u.name as user_name, u.email as user_email
            FROM reports r
            JOIN users u ON r.user_id = u.id
            WHERE r.status IN ('Pending', 'In Progress')
              AND (r.is_synthetic IS NULL OR r.is_synthetic = 0)
              AND (r.fraud_decision IS NULL OR r.fraud_decision != 'REJECT')
              AND (r.merged_into_report_id IS NULL)
            ORDER BY r.created_at DESC;
            """
        )
        rows = cursor.fetchall()

    unresolved_reports = [ReportResponse.from_row(row) for row in rows]
    total_unresolved = len(unresolved_reports)

    depot_tuple = (depot_lat, depot_lon)
    report_locations = [(r.latitude, r.longitude) for r in unresolved_reports]

    # 2. Run OR-Tools VRP Optimization
    optimal_indices = compute_optimal_routes(
        report_locations=report_locations,
        depot_location=depot_tuple,
        num_trucks=num_trucks
    )

    # 3. Map indices back to actual report records with route metrics
    formatted_routes: Dict[str, Any] = {}
    total_fleet_distance_km = 0.0

    for truck_key, stop_indices in optimal_indices.items():
        stops: List[Dict[str, Any]] = []
        truck_distance_km = 0.0
        prev_coords = depot_tuple

        for stop_num, idx in enumerate(stop_indices, start=1):
            report = unresolved_reports[idx]
            cur_coords = (report.latitude, report.longitude)
            leg_distance = haversine_distance(
                prev_coords[0], prev_coords[1],
                cur_coords[0], cur_coords[1]
            )
            truck_distance_km += leg_distance

            stops.append({
                "stop_number": stop_num,
                "report_id": report.id,
                "latitude": report.latitude,
                "longitude": report.longitude,
                "description": report.description or "Civic garbage report",
                "severity": report.severity or "Medium",
                "status": report.status,
                "is_verified": report.is_verified,
                "confidence": report.confidence,
                "photo_path": report.photo_path,
                "user_name": report.user_name,
                "leg_distance_km": round(leg_distance, 2)
            })

            prev_coords = cur_coords

        # Add return trip to depot if there were stops
        if stops:
            return_leg = haversine_distance(
                prev_coords[0], prev_coords[1],
                depot_tuple[0], depot_tuple[1]
            )
            truck_distance_km += return_leg

        truck_distance_km = round(truck_distance_km, 2)
        total_fleet_distance_km += truck_distance_km

        formatted_routes[truck_key] = {
            "stops": stops,
            "stop_count": len(stops),
            "estimated_distance_km": truck_distance_km
        }

    return {
        "depot": {
            "latitude": depot_lat,
            "longitude": depot_lon,
            "label": "MCD Sanitation Command Depot"
        },
        "num_trucks": num_trucks,
        "total_unresolved_reports": total_unresolved,
        "total_fleet_distance_km": round(total_fleet_distance_km, 2),
        "routes": formatted_routes
    }
