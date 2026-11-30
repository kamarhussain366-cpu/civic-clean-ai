"""Module 7 routes. Own table `segregation_checks`; reports table is NOT modified."""
import json
import os
from datetime import datetime

from fastapi import APIRouter, HTTPException

from ..database import get_db
from ..services.segregation_service import check_segregation

router = APIRouter(prefix="/api", tags=["segregation"])

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BACKEND_DIR, "uploads")


def _ensure_table():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS segregation_checks (
                report_id INTEGER PRIMARY KEY,
                label TEXT NOT NULL,
                confidence REAL,
                reason TEXT,
                evidence TEXT,
                model_version TEXT,
                checked_at TEXT NOT NULL,
                FOREIGN KEY (report_id) REFERENCES reports (id) ON DELETE CASCADE
            );
        """)


_ensure_table()


def _row_to_dict(r):
    return {"report_id": r["report_id"], "label": r["label"], "confidence": r["confidence"],
            "reason": r["reason"], "evidence": json.loads(r["evidence"] or "{}"),
            "model_version": r["model_version"], "checked_at": r["checked_at"]}


@router.post("/reports/{report_id}/segregation-check")
def segregation_check(report_id: int):
    with get_db() as conn:
        rep = conn.execute("SELECT id, photo_path, is_verified FROM reports WHERE id = ?;", (report_id,)).fetchone()
        if not rep:
            raise HTTPException(status_code=404, detail="Report not found")

        if rep["is_verified"] == 0:  # Module 1 said "not garbage" -> stop
            result = {"label": "NOT_APPLICABLE", "confidence": None,
                      "reason": "Module 1 did not verify garbage in this photo",
                      "evidence": {}, "model_version": "n/a"}
        else:
            path = os.path.join(UPLOAD_DIR, os.path.basename(rep["photo_path"]))
            if not os.path.exists(path):
                raise HTTPException(status_code=404, detail="Report photo file missing")
            result = check_segregation(path)

        conn.execute(
            """INSERT INTO segregation_checks (report_id,label,confidence,reason,evidence,model_version,checked_at)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(report_id) DO UPDATE SET label=excluded.label, confidence=excluded.confidence,
               reason=excluded.reason, evidence=excluded.evidence, model_version=excluded.model_version,
               checked_at=excluded.checked_at;""",
            (report_id, result["label"], result["confidence"], result["reason"],
             json.dumps(result["evidence"]), result["model_version"], datetime.utcnow().isoformat()),
        )
    return {"report_id": report_id, **result}


@router.get("/reports/{report_id}/segregation")
def get_segregation(report_id: int):
    with get_db() as conn:
        r = conn.execute("SELECT * FROM segregation_checks WHERE report_id = ?;", (report_id,)).fetchone()
    if not r:
        raise HTTPException(status_code=404, detail="No segregation check yet")
    return _row_to_dict(r)


@router.get("/segregation/summary")
def segregation_summary():
    with get_db() as conn:
        rows = conn.execute("SELECT label, COUNT(*) AS n FROM segregation_checks GROUP BY label;").fetchall()
    counts = {r["label"]: r["n"] for r in rows}
    assessed = counts.get("MIXED", 0) + counts.get("SEGREGATED", 0)
    return {"counts": counts,
            "mixed_rate": round(counts.get("MIXED", 0) / assessed, 2) if assessed else None}
