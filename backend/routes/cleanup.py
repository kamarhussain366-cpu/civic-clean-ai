"""
Module 5 route: POST /api/reports/{report_id}/verify-cleanup

Lives in its OWN file so routes/reports.py is not touched.
Accepts the MCD worker's "after" photo, runs the cleanup gates and updates the report.
"""
import os
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..database import get_db
from ..models.report import ReportResponse
from ..services.cleanup_verification_service import verify_cleanup

router = APIRouter(prefix="/api/reports", tags=["cleanup"])

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BACKEND_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _local_path(web_path: Optional[str]) -> Optional[str]:
    """'/uploads/abc.jpg' -> absolute file path on disk."""
    if not web_path:
        return None
    return os.path.join(UPLOAD_DIR, os.path.basename(web_path))


@router.post("/{report_id}/verify-cleanup")
async def verify_report_cleanup(
    report_id: int,
    after_photo: UploadFile = File(...),
    lat: Optional[float] = Form(None),
    lon: Optional[float] = Form(None),
):
    with get_db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM reports WHERE id = ?;", (report_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Report not found")

        # Save the after photo
        ext = os.path.splitext(after_photo.filename or "after.jpg")[1] or ".jpg"
        fname = f"after_{uuid.uuid4().hex}{ext}"
        dest = os.path.join(UPLOAD_DIR, fname)
        with open(dest, "wb") as f:
            f.write(await after_photo.read())

        result = verify_cleanup(
            before_path=_local_path(row["photo_path"]),
            after_path=dest,
            report_lat=row["latitude"],
            report_lon=row["longitude"],
            after_lat=lat,
            after_lon=lon,
        )

        now = datetime.utcnow().isoformat()
        new_status = row["status"]
        if result["status"] == "VERIFIED":
            new_status = "Cleaned"

        cur.execute(
            "UPDATE reports SET after_photo_path = ?, status = ?, updated_at = ? WHERE id = ?;",
            (f"/uploads/{fname}", new_status, now, report_id),
        )
        cur.execute(
            """
            SELECT r.*, u.name AS user_name, u.email AS user_email
            FROM reports r JOIN users u ON r.user_id = u.id WHERE r.id = ?;
            """,
            (report_id,),
        )
        updated = cur.fetchone()

    return {"result": result, "report": ReportResponse.from_row(updated)}
