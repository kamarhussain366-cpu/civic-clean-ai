"""
Module 9 — AI-Recommended Cleanup Campaign Scheduler
=====================================================
Greedy capacity-constrained scheduler that turns Module-3 hotspots into a
3-day campaign plan, assigns crews, sends in-app nudges to nearby reputable
citizens, and tracks RSVPs.

No MILP / PuLP / Pyomo.  P_rsvp = smoothed past join rate (no XGBoost).
Notifications = rows in the `notifications` table (no Firebase).
"""

import json
import math
import logging
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ── config ────────────────────────────────────────────────────────────────────
_CONFIG_PATH = Path(__file__).parent.parent / "config" / "campaign_config.json"
try:
    with open(_CONFIG_PATH) as _f:
        CFG: Dict[str, Any] = json.load(_f)
except Exception:
    CFG = {
        "depot": {"lat": 28.6139, "lon": 77.2090, "name": "MCD Central Depot"},
        "num_crews": 2,
        "horizon_days": 3,
        "max_sites_per_crew_per_day": 5,
        "nudge": {"max_per_campaign": 30, "radius_km": 3.0, "min_reputation": 30},
        "priority_weights": {"risk_score": 0.6, "report_count": 0.4},
    }

# ── DB helpers ────────────────────────────────────────────────────────────────
_DB_PATH = Path(__file__).parent.parent / "civic_clean.db"


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(_DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def ensure_tables() -> None:
    """Create campaign_plans and notifications tables if they don't exist."""
    with _get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS campaign_plans (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                campaign_id   INTEGER NOT NULL,
                crew          INTEGER NOT NULL,
                day_offset    INTEGER NOT NULL,
                stop_order    INTEGER NOT NULL,
                lat           REAL    NOT NULL,
                lon           REAL    NOT NULL,
                location_name TEXT,
                risk_label    TEXT,
                created_at    TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER NOT NULL,
                campaign_id   INTEGER NOT NULL,
                message       TEXT    NOT NULL,
                utility       REAL    DEFAULT 0.0,
                response      TEXT    NOT NULL DEFAULT 'pending',
                created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
            )
        """)
        conn.commit()


# ── utilities ─────────────────────────────────────────────────────────────────
def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return distance in kilometres."""
    from .routing_service import haversine_distance
    return haversine_distance(lat1, lon1, lat2, lon2)


def _nearest_neighbour(sites: List[Dict], depot: Dict) -> List[Dict]:
    """Return sites sorted by nearest-neighbour from the depot."""
    if not sites:
        return []
    remaining = list(sites)
    ordered: List[Dict] = []
    cur_lat, cur_lon = depot["lat"], depot["lon"]
    while remaining:
        best_idx = min(
            range(len(remaining)),
            key=lambda i: _haversine(cur_lat, cur_lon, remaining[i]["lat"], remaining[i]["lon"]),
        )
        chosen = remaining.pop(best_idx)
        ordered.append(chosen)
        cur_lat, cur_lon = chosen["lat"], chosen["lon"]
    return ordered


def _smoothed_join_rate(conn: sqlite3.Connection) -> float:
    """Past join rate: accepted / (accepted + declined).  Default 0.3 if no data."""
    row = conn.execute(
        "SELECT COUNT(*) as total, SUM(CASE WHEN response='accepted' THEN 1 ELSE 0 END) as acc "
        "FROM notifications WHERE response IN ('accepted','declined')"
    ).fetchone()
    if row and row["total"] and row["total"] > 0:
        return max(0.05, row["acc"] / row["total"])
    return 0.3


def _parse_lat_lon(location: Optional[str]):
    """Parse 'lat,lon' string or return None, None."""
    if not location:
        return None, None
    try:
        parts = str(location).split(",")
        return float(parts[0]), float(parts[1])
    except Exception:
        return None, None


# ── core planner ──────────────────────────────────────────────────────────────
def plan_campaigns() -> Dict[str, Any]:
    """
    1. Fetch High/Medium hotspots from Module 3.
    2. Score and sort by priority.
    3. Distribute to crews over horizon_days (greedy round-robin).
    4. For each slot, reuse or create a `campaigns` row.
    5. Delete old campaign_plans for those campaigns (idempotency).
    6. Insert new campaign_plans rows.
    7. Send nudge notifications to nearby reputable citizens.
    Return summary dict.
    """
    from .hotspot_service import get_hotspot_predictions  # lazy import

    ensure_tables()

    depot = CFG["depot"]
    num_crews: int = CFG["num_crews"]
    horizon: int = CFG["horizon_days"]
    max_per_crew: int = CFG["max_sites_per_crew_per_day"]
    nudge_cfg = CFG["nudge"]
    pw = CFG["priority_weights"]

    # 1. Get hotspots
    try:
        hotspots_raw = get_hotspot_predictions()
    except Exception as e:
        logger.warning("Hotspot prediction failed: %s", e)
        hotspots_raw = []

    eligible = [
        h for h in hotspots_raw
        if h.get("risk_label") in ("High", "Medium")
        and h.get("lat") is not None
        and h.get("lon") is not None
    ]

    # 2. Priority score
    def _priority(h: Dict) -> float:
        rs = h.get("risk_score", 0) or 0
        rc = min(h.get("report_count", 0) or 0, 20) / 20.0
        return pw["risk_score"] * rs + pw["report_count"] * rc

    eligible.sort(key=_priority, reverse=True)

    # 3. Distribute to (crew, day) slots — round-robin across crews then days
    total_slots = num_crews * horizon * max_per_crew
    sites_to_schedule = eligible[:total_slots]

    slots: List[Dict] = []  # {crew, day_offset, sites:[...]}
    for d in range(horizon):
        for c in range(num_crews):
            slots.append({"crew": c + 1, "day_offset": d, "sites": []})

    slot_idx = 0
    for site in sites_to_schedule:
        while len(slots[slot_idx]["sites"]) >= max_per_crew:
            slot_idx += 1
            if slot_idx >= len(slots):
                break
        if slot_idx >= len(slots):
            break
        slots[slot_idx]["sites"].append(site)

    with _get_conn() as conn:
        join_rate = _smoothed_join_rate(conn)

        plans_inserted = 0
        campaigns_used: List[int] = []
        nudges_sent = 0
        max_nudges = nudge_cfg["max_per_campaign"]

        for slot in slots:
            if not slot["sites"]:
                continue

            day_offset: int = slot["day_offset"]
            crew: int = slot["crew"]
            scheduled_date = (date.today() + timedelta(days=day_offset + 1)).isoformat()

            # First site determines the campaign location label
            first_site = slot["sites"][0]
            location_label = (
                first_site.get("location")
                or f"{first_site['lat']:.4f},{first_site['lon']:.4f}"
            )

            # Find or create campaign row
            existing = conn.execute(
                "SELECT id FROM campaigns WHERE scheduled_date=? AND status='Scheduled' LIMIT 1",
                (scheduled_date,),
            ).fetchone()
            if existing:
                camp_id = existing["id"]
            else:
                cur = conn.execute(
                    "INSERT INTO campaigns (location, scheduled_date, status) VALUES (?,?,?)",
                    (location_label, scheduled_date, "Scheduled"),
                )
                conn.commit()
                camp_id = cur.lastrowid

            campaigns_used.append(camp_id)

            # Idempotency: remove old plans for this campaign+crew+day
            conn.execute(
                "DELETE FROM campaign_plans WHERE campaign_id=? AND crew=? AND day_offset=?",
                (camp_id, crew, day_offset),
            )
            conn.commit()

            # Route: nearest-neighbour from depot
            ordered_sites = _nearest_neighbour(slot["sites"], depot)

            for stop_order, site in enumerate(ordered_sites):
                conn.execute(
                    """INSERT INTO campaign_plans
                       (campaign_id, crew, day_offset, stop_order, lat, lon, location_name, risk_label)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (
                        camp_id,
                        crew,
                        day_offset,
                        stop_order,
                        site["lat"],
                        site["lon"],
                        site.get("location") or "",
                        site.get("risk_label") or "",
                    ),
                )
                plans_inserted += 1
            conn.commit()

        # 5. Nudge citizens (cap: max_nudges total across all campaigns)
        min_rep: int = nudge_cfg["min_reputation"]
        radius_km: float = nudge_cfg["radius_km"]

        citizens = conn.execute(
            "SELECT id, reputation_score FROM users WHERE role='citizen' AND reputation_score >= ?",
            (min_rep,),
        ).fetchall()

        # Map citizen → most recent report location
        citizen_locs: Dict[int, tuple] = {}
        for c in citizens:
            row = conn.execute(
                "SELECT latitude, longitude FROM reports WHERE user_id=? AND latitude IS NOT NULL "
                "ORDER BY id DESC LIMIT 1",
                (c["id"],),
            ).fetchone()
            if row:
                citizen_locs[c["id"]] = (row["latitude"], row["longitude"], c["reputation_score"])

        # Build a flat list of (camp_id, lat, lon) for nudge targeting
        camp_sites: List[tuple] = []
        for camp_id in set(campaigns_used):
            rows = conn.execute(
                "SELECT lat, lon FROM campaign_plans WHERE campaign_id=?",
                (camp_id,),
            ).fetchall()
            for r in rows:
                camp_sites.append((camp_id, r["lat"], r["lon"]))

        nudges_sent_per_camp: Dict[int, int] = {}
        for cit_id, (cit_lat, cit_lon, cit_rep) in citizen_locs.items():
            if nudges_sent >= max_nudges:
                break
            # Find nearest campaign site
            best_camp_id = None
            best_dist = float("inf")
            for camp_id, s_lat, s_lon in camp_sites:
                d = _haversine(cit_lat, cit_lon, s_lat, s_lon)
                if d < best_dist:
                    best_dist = d
                    best_camp_id = camp_id

            if best_camp_id is None or best_dist > radius_km:
                continue

            # Utility: distance-weighted join probability
            distance_factor = max(0.0, 1.0 - (best_dist / radius_km))
            rep_factor = min(cit_rep, 100) / 100.0
            utility = round(join_rate * distance_factor * rep_factor, 3)

            # Check not already notified for this campaign
            already = conn.execute(
                "SELECT id FROM notifications WHERE user_id=? AND campaign_id=?",
                (cit_id, best_camp_id),
            ).fetchone()
            if already:
                continue

            msg = (
                f"A cleanup campaign near you is scheduled. "
                f"Your participation helps keep the neighbourhood clean! "
                f"(Priority score: {utility:.0%})"
            )
            conn.execute(
                "INSERT INTO notifications (user_id, campaign_id, message, utility, response) "
                "VALUES (?,?,?,?,'pending')",
                (cit_id, best_camp_id, msg, utility),
            )
            nudges_sent_per_camp[best_camp_id] = nudges_sent_per_camp.get(best_camp_id, 0) + 1
            nudges_sent += 1
        conn.commit()

    return {
        "status": "ok",
        "hotspots_eligible": len(eligible),
        "campaigns_scheduled": len(set(campaigns_used)),
        "plans_inserted": plans_inserted,
        "nudges_sent": nudges_sent,
    }


# ── read helpers ──────────────────────────────────────────────────────────────
def list_campaigns() -> List[Dict]:
    ensure_tables()
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT c.id, c.location, c.scheduled_date, c.status,
                      COUNT(cp.id) as stop_count
               FROM campaigns c
               LEFT JOIN campaign_plans cp ON cp.campaign_id = c.id
               GROUP BY c.id
               ORDER BY c.scheduled_date, c.id"""
        ).fetchall()
    return [dict(r) for r in rows]


def campaign_plans_detail() -> List[Dict]:
    ensure_tables()
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT cp.*, c.scheduled_date, c.status as campaign_status
               FROM campaign_plans cp
               JOIN campaigns c ON c.id = cp.campaign_id
               ORDER BY c.scheduled_date, cp.crew, cp.day_offset, cp.stop_order"""
        ).fetchall()
    return [dict(r) for r in rows]


def campaign_kpis() -> Dict[str, Any]:
    ensure_tables()
    with _get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) as n FROM campaigns").fetchone()["n"]
        scheduled = conn.execute(
            "SELECT COUNT(*) as n FROM campaigns WHERE status='Scheduled'"
        ).fetchone()["n"]
        completed = conn.execute(
            "SELECT COUNT(*) as n FROM campaigns WHERE status='Completed'"
        ).fetchone()["n"]
        total_stops = conn.execute(
            "SELECT COUNT(*) as n FROM campaign_plans"
        ).fetchone()["n"]
        nudge_row = conn.execute(
            "SELECT COUNT(*) as total, "
            "SUM(CASE WHEN response='accepted' THEN 1 ELSE 0 END) as acc "
            "FROM notifications"
        ).fetchone()
        nudge_total = nudge_row["total"] or 0
        nudge_acc = nudge_row["acc"] or 0
        join_pct = round(nudge_acc / nudge_total * 100, 1) if nudge_total else None
    return {
        "total_campaigns": total,
        "scheduled": scheduled,
        "completed": completed,
        "total_stops": total_stops,
        "nudges_sent": nudge_total,
        "nudges_accepted": nudge_acc,
        "join_rate_pct": join_pct,
    }


def get_notifications(user_id: int) -> List[Dict]:
    ensure_tables()
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT n.id, n.user_id, n.campaign_id, n.message,
                      n.utility as utility_score, n.response as status,
                      n.created_at, c.scheduled_date, c.location as campaign_location
               FROM notifications n
               JOIN campaigns c ON c.id = n.campaign_id
               WHERE n.user_id = ?
               ORDER BY n.created_at DESC""",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]

def respond_notification(notif_id: int, response: str) -> Dict:
    """response must be 'accepted' or 'declined'."""
    ensure_tables()
    if response not in ("accepted", "declined"):
        raise ValueError("response must be 'accepted' or 'declined'")
    with _get_conn() as conn:
        conn.execute(
            "UPDATE notifications SET response=? WHERE id=?",
            (response, notif_id),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM notifications WHERE id=?", (notif_id,)
        ).fetchone()
    if not row:
        raise ValueError(f"Notification {notif_id} not found")
    return dict(row)
