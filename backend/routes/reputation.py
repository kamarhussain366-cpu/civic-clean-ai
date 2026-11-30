from fastapi import APIRouter, HTTPException
from ..database import get_db
from ..services.reputation_service import recompute_user, recompute_all

router = APIRouter(prefix="/api/reputation", tags=["reputation"])


@router.get("/leaderboard")
def leaderboard(limit: int = 10):
    stats = sorted(recompute_all(), key=lambda s: (-s["score"], -s["good_reports"]))[:limit]
    with get_db() as conn:
        names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM users;").fetchall()}
    for s in stats:
        s["name"] = names.get(s["user_id"])
    return stats


@router.get("/{user_id}")
def user_reputation(user_id: int):
    with get_db() as conn:
        u = conn.execute("SELECT id, name, role FROM users WHERE id = ?;", (user_id,)).fetchone()
        if not u:
            raise HTTPException(status_code=404, detail="User not found")
        if u["role"] != "citizen":
            raise HTTPException(status_code=400, detail="Only citizens have reputation")
        out = recompute_user(conn, user_id)
    out["name"] = u["name"]
    return out
