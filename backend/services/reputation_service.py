"""
Module 6 - Citizen Reputation Scoring
score = 100 * (good + 3) / (good + bad + 5)     (smoothed: new user = 60)
good = report verified as garbage, not fraud-rejected (+ extra weight if Cleaned)
bad  = fraud_decision REJECT, or AI says not garbage
Recomputed from the reports table every time -> idempotent, never drifts.
Never auto-rejects anything; score is informational / priority only.
"""
from typing import Dict, Any
from ..database import get_db

PRIOR_GOOD = 3
PRIOR_TOTAL = 5


def _tier(score: int) -> str:
    if score >= 80: return "Trusted"
    if score >= 50: return "Regular"
    return "Low Trust"


def compute_score(good: int, bad: int) -> int:
    return round(100 * (good + PRIOR_GOOD) / (good + bad + PRIOR_TOTAL))


def recompute_user(conn, user_id: int) -> Dict[str, Any]:
    rows = conn.execute(
        "SELECT is_verified, status, fraud_decision FROM reports WHERE user_id = ?;", (user_id,)
    ).fetchall()
    good = bad = cleaned = 0
    for r in rows:
        if r["fraud_decision"] == "REJECT" or r["is_verified"] == 0:
            bad += 1
        elif r["is_verified"] == 1:
            good += 1
            if r["status"] == "Cleaned":
                cleaned += 1
    score = compute_score(good, bad)
    conn.execute("UPDATE users SET reputation_score = ? WHERE id = ? AND role = 'citizen';", (score, user_id))
    return {"user_id": user_id, "score": score, "tier": _tier(score),
            "good_reports": good, "bad_reports": bad, "cleaned_reports": cleaned, "total_reports": len(rows)}


def recompute_all() -> list:
    with get_db() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM users WHERE role = 'citizen';").fetchall()]
        return [recompute_user(conn, i) for i in ids]
