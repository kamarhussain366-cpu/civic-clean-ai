import os
import json
import shutil
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel

from ..database import get_db
from ..models.report import ReportResponse, ReportUpdate
from ..services.verification_service import predict_garbage
from ..services.fraud_detection_service import (
    compute_image_hash,
    check_duplicate,
    compute_fraud_score
)
from ..services.reputation_service import recompute_user
from ..services.cleanup_verification_service import verify_cleanup

router = APIRouter(prefix="/api/reports", tags=["reports"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


class VerificationResponse(BaseModel):
    report: ReportResponse
    prediction: Dict[str, Any]


@router.post("", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    user_id: int = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    description: Optional[str] = Form(None),
    photo: UploadFile = File(...)
):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, email FROM users WHERE id = ?;", (user_id,))
        user_row = cursor.fetchone()
        if not user_row:
            raise HTTPException(status_code=404, detail="User not found")

        # Read raw bytes directly from upload
        raw_bytes = await photo.read()
        file_ext = os.path.splitext(photo.filename or "image.jpg")[1]
        if not file_ext:
            file_ext = ".jpg"
        unique_filename = f"{uuid.uuid4().hex}{file_ext}"
        dest_path = os.path.join(UPLOAD_DIR, unique_filename)

        with open(dest_path, "wb") as buffer:
            buffer.write(raw_bytes)

        photo_web_path = f"/uploads/{unique_filename}"
        now_str = datetime.utcnow().isoformat()

        # -------------------------------------------------------------
        # MODULE 1: AI Auto-Verification & Severity Classification
        # -------------------------------------------------------------
        try:
            ai_result = predict_garbage(dest_path)
            is_verified = 1 if ai_result.get("is_garbage", False) else 0
            severity = ai_result.get("severity") or ("medium" if is_verified else "not_garbage")
            confidence = ai_result.get("confidence", 0.90)
        except Exception as e:
            print(f"[create_report] Auto-verification error: {e}")
            is_verified = 0
            severity = "medium"
            confidence = 0.50

        # -------------------------------------------------------------
        # MODULE 4: Image Hashing & Duplicate / Fraud Detection
        # -------------------------------------------------------------
        try:
            image_sha256, image_dhash = compute_image_hash(dest_path)
        except Exception as e:
            print(f"[create_report] Image hashing error: {e}")
            image_sha256 = None
            image_dhash = None

        # Fetch existing active reports to evaluate duplicates & spatial proximity
        cursor.execute("""
            SELECT id, user_id, latitude, longitude, severity, is_verified, status, created_at,
                   image_sha256, image_dhash, reporter_count, merged_into_report_id
            FROM reports
            WHERE (is_synthetic IS NULL OR is_synthetic = 0);
        """)
        existing_rows = cursor.fetchall()
        
        existing_reports = []
        for r in existing_rows:
            d = dict(r)
            d["is_garbage"] = bool(d.get("is_verified", 0))
            existing_reports.append(d)

        candidate_report = {
            "user_id": user_id,
            "latitude": latitude,
            "longitude": longitude,
            "severity": severity,
            "image_sha256": image_sha256,
            "image_dhash": image_dhash,
            "created_at": now_str
        }

        flags, merge_target_id = check_duplicate(candidate_report, existing_reports)
        fraud_score, fraud_decision = compute_fraud_score(flags)
        fraud_flags_json = json.dumps(flags) if flags else None

        # Check if PROXIMITY_CLUSTER_MATCH suggests merging into an existing report
        if merge_target_id is not None:
            cursor.execute(
                """
                UPDATE reports
                SET reporter_count = COALESCE(reporter_count, 1) + 1,
                    updated_at = ?
                WHERE id = ?;
                """,
                (now_str, merge_target_id)
            )

            cursor.execute(
                """
                INSERT INTO reports (
                    user_id, photo_path, latitude, longitude, description,
                    severity, is_verified, confidence, cluster_id, status, created_at, updated_at,
                    image_sha256, image_dhash, fraud_score, fraud_decision,
                    merged_into_report_id, reporter_count, fraud_flags
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    user_id,
                    photo_web_path,
                    latitude,
                    longitude,
                    description.strip() if description else None,
                    severity,
                    is_verified,
                    confidence,
                    None,
                    "Pending",
                    now_str,
                    now_str,
                    image_sha256,
                    image_dhash,
                    fraud_score,
                    "ACCEPT",  # Merged complaints from genuine co-citizens are accepted
                    merge_target_id,
                    1,
                    fraud_flags_json
                )
            )
            new_id = cursor.lastrowid
        else:
            # Standard Insert with Fraud Evaluation
            cursor.execute(
                """
                INSERT INTO reports (
                    user_id, photo_path, latitude, longitude, description,
                    severity, is_verified, confidence, cluster_id, status, created_at, updated_at,
                    image_sha256, image_dhash, fraud_score, fraud_decision,
                    merged_into_report_id, reporter_count, fraud_flags
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    user_id,
                    photo_web_path,
                    latitude,
                    longitude,
                    description.strip() if description else None,
                    severity,
                    is_verified,
                    confidence,
                    None,
                    "Pending",
                    now_str,
                    now_str,
                    image_sha256,
                    image_dhash,
                    fraud_score,
                    fraud_decision,
                    None,
                    1,
                    fraud_flags_json
                )
            )
            new_id = cursor.lastrowid

        conn.commit()

        # -------------------------------------------------------------
        # MODULE 6 TRIGGER: Recalculate User Reputation Score Safely
        # -------------------------------------------------------------
        try:
            recompute_user(conn, user_id)
        except Exception as e:
            print(f"[create_report] Reputation score trigger error: {e}")

        cursor.execute(
            """
            SELECT r.*, u.name as user_name, u.email as user_email
            FROM reports r
            JOIN users u ON r.user_id = u.id
            WHERE r.id = ?;
            """,
            (new_id,)
        )
        row = cursor.fetchone()
        return ReportResponse.from_row(row)


@router.post("/{report_id}/verify", response_model=VerificationResponse)
def verify_report(report_id: int):
    """
    On-demand AI verification endpoint.
    Runs inference, updates report, and recalculates citizen reputation score.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM reports WHERE id = ?;", (report_id,))
        report_row = cursor.fetchone()
        if not report_row:
            raise HTTPException(status_code=404, detail="Report not found")

        photo_path = report_row["photo_path"]
        
        # Run inference via verification_service
        prediction = predict_garbage(photo_path)
        
        is_verified = 1 if prediction.get("is_garbage", False) else 0
        severity = prediction.get("severity") or ("medium" if is_verified else "not_garbage")
        confidence = prediction.get("confidence", 0.90)
        now_str = datetime.utcnow().isoformat()

        cursor.execute(
            """
            UPDATE reports
            SET is_verified = ?, severity = ?, confidence = ?, updated_at = ?
            WHERE id = ?;
            """,
            (is_verified, severity, confidence, now_str, report_id)
        )
        conn.commit()

        # MODULE 6 TRIGGER: Recalculate score after re-verification
        try:
            recompute_user(conn, report_row["user_id"])
        except Exception as e:
            print(f"[verify_report] Reputation trigger error: {e}")

        cursor.execute(
            """
            SELECT r.*, u.name as user_name, u.email as user_email
            FROM reports r
            JOIN users u ON r.user_id = u.id
            WHERE r.id = ?;
            """,
            (report_id,)
        )
        updated_row = cursor.fetchone()

        return {
            "report": ReportResponse.from_row(updated_row),
            "prediction": prediction
        }


@router.get("", response_model=List[ReportResponse])
def get_all_reports(
    include_synthetic: bool = False,
    include_rejected: bool = False,
    include_merged: bool = False,
    review_only: bool = False
):
    """Fetch all reports for MCD dashboard."""
    with get_db() as conn:
        cursor = conn.cursor()

        conditions = []
        if not include_synthetic:
            conditions.append("(r.is_synthetic IS NULL OR r.is_synthetic = 0)")

        if review_only:
            conditions.append("r.fraud_decision = 'REVIEW'")
        else:
            if not include_rejected:
                conditions.append("(r.fraud_decision IS NULL OR r.fraud_decision != 'REJECT')")
            if not include_merged:
                conditions.append("r.merged_into_report_id IS NULL")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        query = f"""
            SELECT r.*, u.name as user_name, u.email as user_email
            FROM reports r
            JOIN users u ON r.user_id = u.id
            {where_clause}
            ORDER BY r.created_at DESC;
        """
        cursor.execute(query)
        rows = cursor.fetchall()
        return [ReportResponse.from_row(r) for r in rows]


@router.get("/user/{user_id}", response_model=List[ReportResponse])
def get_user_reports(user_id: int):
    """Fetch all reports by a specific citizen for 'My Reports' screen."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT r.*, u.name as user_name, u.email as user_email
            FROM reports r
            JOIN users u ON r.user_id = u.id
            WHERE r.user_id = ? AND (r.is_synthetic IS NULL OR r.is_synthetic = 0)
            ORDER BY r.created_at DESC;
            """,
            (user_id,)
        )
        rows = cursor.fetchall()
        return [ReportResponse.from_row(r) for r in rows]


@router.patch("/{report_id}", response_model=ReportResponse)
def update_report_status(report_id: int, payload: ReportUpdate):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM reports WHERE id = ?;", (report_id,))
        existing = cursor.fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Report not found")

        updates = []
        params = []

        if payload.status is not None:
            if payload.status not in ["Pending", "In Progress", "Cleaned"]:
                raise HTTPException(
                    status_code=400,
                    detail="Status must be one of: Pending, In Progress, Cleaned"
                )
            updates.append("status = ?")
            params.append(payload.status)

        if payload.severity is not None:
            updates.append("severity = ?")
            params.append(payload.severity)

        if payload.is_verified is not None:
            updates.append("is_verified = ?")
            params.append(1 if payload.is_verified else 0)

        if payload.confidence is not None:
            updates.append("confidence = ?")
            params.append(payload.confidence)

        if payload.cluster_id is not None:
            updates.append("cluster_id = ?")
            params.append(payload.cluster_id)

        if payload.after_photo_path is not None:
            updates.append("after_photo_path = ?")
            params.append(payload.after_photo_path)

        if payload.fraud_decision is not None:
            if payload.fraud_decision not in ["ACCEPT", "REVIEW", "REJECT"]:
                raise HTTPException(status_code=400, detail="Invalid fraud decision")
            updates.append("fraud_decision = ?")
            params.append(payload.fraud_decision)

        now_str = datetime.utcnow().isoformat()
        updates.append("updated_at = ?")
        params.append(now_str)

        params.append(report_id)
        query = f"UPDATE reports SET {', '.join(updates)} WHERE id = ?;"
        cursor.execute(query, tuple(params))
        conn.commit()

        # MODULE 6 TRIGGER: Recalculate user reputation upon updating report status
        try:
            recompute_user(conn, existing["user_id"])
        except Exception as e:
            print(f"[update_report_status] Reputation trigger error: {e}")

        cursor.execute(
            """
            SELECT r.*, u.name as user_name, u.email as user_email
            FROM reports r
            JOIN users u ON r.user_id = u.id
            WHERE r.id = ?;
            """,
            (report_id,)
        )
        updated_row = cursor.fetchone()
        return ReportResponse.from_row(updated_row)


@router.post("/{report_id}/upload-after", response_model=ReportResponse)
async def upload_after_photo(report_id: int, after_photo: UploadFile = File(...)):
    """
    MODULE 5: Upload an after-cleanup photo for a report and run verification.
    MODULE 6: Recalculate reporter reputation after cleanup action.
    """
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM reports WHERE id = ?;", (report_id,))
        report = cursor.fetchone()
        if not report:
            raise HTTPException(status_code=404, detail="Report not found")

        if report["status"] != "In Progress":
            raise HTTPException(status_code=400, detail="Report not eligible for after-photo upload")

        raw_bytes = await after_photo.read()
        file_ext = os.path.splitext(after_photo.filename or "image.jpg")[1] or ".jpg"
        unique_name = f"{uuid.uuid4().hex}{file_ext}"
        dest_path = os.path.join(UPLOAD_DIR, unique_name)
        
        with open(dest_path, "wb") as f:
            f.write(raw_bytes)
            
        after_web_path = f"/uploads/{unique_name}"

        before_lat = float(report["latitude"])
        before_lon = float(report["longitude"])
        after_ts = datetime.utcnow().isoformat()

        # MODULE 5 Verification Service Execution
        verification = verify_cleanup(
            report_id=report_id,
            before_photo_path=report["photo_path"],
            after_photo_path=dest_path,
            after_lat=before_lat,
            after_lon=before_lon,
            after_timestamp=after_ts,
        )

        new_status = report["status"]
        if verification.get("status") == "VERIFIED":
            new_status = "Cleaned"

        cursor.execute(
            """
            UPDATE reports
            SET after_photo_path = ?, cleanup_verified = ?, cleanup_verified_at = ?, status = ?, updated_at = ?
            WHERE id = ?;
            """,
            (
                after_web_path,
                1 if verification.get("status") == "VERIFIED" else 0,
                after_ts,
                new_status,
                after_ts,
                report_id,
            ),
        )
        conn.commit()

        # MODULE 6 TRIGGER: Recalculate reporter reputation after cleanup verification
        try:
            recompute_user(conn, report["user_id"])
        except Exception as e:
            print(f"[upload_after_photo] Reputation trigger error: {e}")

        cursor.execute(
            """
            SELECT r.*, u.name as user_name, u.email as user_email
            FROM reports r
            JOIN users u ON r.user_id = u.id
            WHERE r.id = ?;
            """,
            (report_id,)
        )
        updated_row = cursor.fetchone()
        return ReportResponse.from_row(updated_row)