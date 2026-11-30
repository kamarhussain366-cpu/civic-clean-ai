"""
Module 8 - Municipal Impact Dashboard analytics (read-only, computed live from `reports`).
No new tables. Every number comes from the DB; nothing is hard-coded.
Wards: nearest centroid from config/analytics_config.json (SYNTHETIC wards - replace with real
MCD ward boundaries later). Resolution time = updated_at - created_at for Cleaned reports
(approximation: updated_at changes on any edit).
Incidents = unique reports: fraud_decision != REJECT and not merged into another report.
"""
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ..database import get_db
from .routing_service import haversine_distance

_CFG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "analytics_config.json")
with open(_CFG_PATH, "r", encoding="utf-8") as _f:
    CFG = json.load(_f)

BASE = ("(r.fraud_decision IS NULL OR r.fraud_decision != 'REJECT') "
        "AND r.merged_into_report_id IS NULL AND r.is_verified = 1")


def _dt(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "").split("+")[0])
    except Exception:
        return None


def ward_of(lat: float, lon: float) -> str:
    return min(CFG["wards"], key=lambda w: haversine_distance(lat, lon, w["lat"], w["lon"]))["name"]


def _incidents(conn) -> List[Dict[str, Any]]:
    rows = conn.execute(
        f"SELECT r.id, r.latitude, r.longitude, r.severity, r.status, r.created_at, r.updated_at, "
        f"r.after_photo_path, COALESCE(r.reporter_count,1) AS reporter_count "
        f"FROM reports r WHERE {BASE};"
    ).fetchall()
    now = datetime.utcnow()
    out = []
    for r in rows:
        sev = r["severity"] if r["severity"] in CFG["sla_hours"] else "medium"
        created, updated = _dt(r["created_at"]), _dt(r["updated_at"])
        sla_h = CFG["sla_hours"][sev]
        cleaned = r["status"] == "Cleaned"
        res_h = None
        if cleaned and created and updated:
            res_h = max((updated - created).total_seconds() / 3600.0, 0.0)
        end = updated if (cleaned and updated) else now
        elapsed_h = (end - created).total_seconds() / 3600.0 if created else 0.0
        out.append({
            "id": r["id"], "lat": r["latitude"], "lon": r["longitude"], "severity": sev,
            "status": r["status"], "ward": ward_of(r["latitude"], r["longitude"]),
            "created": created, "cleaned": cleaned, "res_h": res_h, "sla_h": sla_h,
            "breached": elapsed_h > sla_h, "after": r["after_photo_path"], "reporters": r["reporter_count"],
        })
    return out


def kpis() -> Dict[str, Any]:
    with get_db() as conn:
        inc = _incidents(conn)
    total = len(inc)
    cleaned = [i for i in inc if i["cleaned"]]
    open_ = [i for i in inc if not i["cleaned"]]
    res = [i["res_h"] for i in cleaned if i["res_h"] is not None]
    within = [i for i in cleaned if not i["breached"]]
    sev_counts = defaultdict(int)
    for i in open_:
        sev_counts[CFG["severity_labels"][i["severity"]]] += 1
    return {
        "total_incidents": total, "open": len(open_), "cleaned": len(cleaned),
        "in_progress": sum(1 for i in inc if i["status"] == "In Progress"),
        "avg_resolution_hours": round(sum(res) / len(res), 1) if res else None,
        "sla_compliance_pct": round(100 * len(within) / len(cleaned), 1) if cleaned else None,
        "open_breached": sum(1 for i in open_ if i["breached"]),
        "open_by_severity": {"Critical": sev_counts["Critical"], "Major": sev_counts["Major"], "Minor": sev_counts["Minor"]},
    }


def ward_matrix() -> List[Dict[str, Any]]:
    with get_db() as conn:
        inc = _incidents(conn)
    g = defaultdict(list)
    for i in inc:
        g[i["ward"]].append(i)
    rows = []
    for w in CFG["wards"]:
        items = g.get(w["name"], [])
        cleaned = [i for i in items if i["cleaned"]]
        res = [i["res_h"] for i in cleaned if i["res_h"] is not None]
        ok = [i for i in cleaned if not i["breached"]]
        rows.append({
            "ward": w["name"], "total": len(items), "open": len(items) - len(cleaned), "cleaned": len(cleaned),
            "open_breached": sum(1 for i in items if not i["cleaned"] and i["breached"]),
            "avg_resolution_hours": round(sum(res) / len(res), 1) if res else None,
            "sla_pct": round(100 * len(ok) / len(cleaned), 1) if cleaned else None,
        })
    return sorted(rows, key=lambda r: (-(r["open_breached"]), -r["open"]))


def trend(days: int = 14) -> List[Dict[str, Any]]:
    with get_db() as conn:
        inc = _incidents(conn)
    today = datetime.utcnow().date()
    buckets = {(today - timedelta(days=d)).isoformat(): {"reported": 0, "cleaned": 0} for d in range(days - 1, -1, -1)}
    for i in inc:
        if i["created"] and i["created"].date().isoformat() in buckets:
            buckets[i["created"].date().isoformat()]["reported"] += 1
    with get_db() as conn:
        rows = conn.execute(f"SELECT r.updated_at FROM reports r WHERE {BASE} AND r.status='Cleaned';").fetchall()
    for r in rows:
        d = _dt(r["updated_at"])
        if d and d.date().isoformat() in buckets:
            buckets[d.date().isoformat()]["cleaned"] += 1
    return [{"date": k, **v} for k, v in buckets.items()]


def heatmap() -> Dict[str, Any]:
    """GeoJSON FeatureCollection of OPEN incidents; weight = severity weight x reporter count (capped)."""
    with get_db() as conn:
        inc = _incidents(conn)
    feats = []
    for i in inc:
        if i["cleaned"]:
            continue
        feats.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [i["lon"], i["lat"]]},
            "properties": {"id": i["id"], "severity": i["severity"], "ward": i["ward"],
                           "breached": i["breached"], "weight": CFG["severity_weight"][i["severity"]] * min(i["reporters"], 5)},
        })
    return {"type": "FeatureCollection", "features": feats}


def verification_feed(limit: int = 10) -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, status, severity, photo_path, after_photo_path, updated_at FROM reports "
            "WHERE after_photo_path IS NOT NULL ORDER BY updated_at DESC LIMIT ?;", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]
