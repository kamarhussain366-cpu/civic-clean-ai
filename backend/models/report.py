import json
from typing import Optional, List, Any
from pydantic import BaseModel
from .user import UserResponse


class ReportBase(BaseModel):
    user_id: int
    photo_path: str
    latitude: float
    longitude: float
    description: Optional[str] = None
    severity: Optional[str] = None
    is_verified: Optional[bool] = None
    confidence: Optional[float] = None
    cluster_id: Optional[int] = None
    status: str = "Pending"
    after_photo_path: Optional[str] = None
    image_sha256: Optional[str] = None
    image_dhash: Optional[str] = None
    fraud_score: Optional[int] = 0
    fraud_decision: Optional[str] = "ACCEPT"
    merged_into_report_id: Optional[int] = None
    reporter_count: Optional[int] = 1
    fraud_flags: Optional[Any] = None


class ReportUpdate(BaseModel):
    status: Optional[str] = None
    severity: Optional[str] = None
    is_verified: Optional[bool] = None
    confidence: Optional[float] = None
    cluster_id: Optional[int] = None
    after_photo_path: Optional[str] = None
    fraud_decision: Optional[str] = None


class ReportResponse(BaseModel):
    id: int
    user_id: int
    photo_path: str
    latitude: float
    longitude: float
    description: Optional[str] = None
    severity: Optional[str] = None
    is_verified: Optional[bool] = None
    confidence: Optional[float] = None
    cluster_id: Optional[int] = None
    status: str
    created_at: str
    updated_at: str
    after_photo_path: Optional[str] = None
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    is_synthetic: Optional[bool] = False
    image_sha256: Optional[str] = None
    image_dhash: Optional[str] = None
    fraud_score: Optional[int] = 0
    fraud_decision: Optional[str] = "ACCEPT"
    merged_into_report_id: Optional[int] = None
    reporter_count: Optional[int] = 1
    fraud_flags: Optional[Any] = None

    @classmethod
    def from_row(cls, row):
        if not row:
            return None
        
        flags = None
        if "fraud_flags" in row.keys() and row["fraud_flags"]:
            try:
                flags = json.loads(row["fraud_flags"])
            except Exception:
                flags = row["fraud_flags"]

        return cls(
            id=row["id"],
            user_id=row["user_id"],
            photo_path=row["photo_path"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            description=row["description"],
            severity=row["severity"],
            is_verified=bool(row["is_verified"]) if row["is_verified"] is not None else None,
            confidence=row["confidence"] if "confidence" in row.keys() else None,
            cluster_id=row["cluster_id"],
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            after_photo_path=row["after_photo_path"],
            user_name=row["user_name"] if "user_name" in row.keys() else None,
            user_email=row["user_email"] if "user_email" in row.keys() else None,
            is_synthetic=bool(row["is_synthetic"]) if "is_synthetic" in row.keys() and row["is_synthetic"] is not None else False,
            image_sha256=row["image_sha256"] if "image_sha256" in row.keys() else None,
            image_dhash=row["image_dhash"] if "image_dhash" in row.keys() else None,
            fraud_score=row["fraud_score"] if "fraud_score" in row.keys() and row["fraud_score"] is not None else 0,
            fraud_decision=row["fraud_decision"] if "fraud_decision" in row.keys() and row["fraud_decision"] is not None else "ACCEPT",
            merged_into_report_id=row["merged_into_report_id"] if "merged_into_report_id" in row.keys() else None,
            reporter_count=row["reporter_count"] if "reporter_count" in row.keys() and row["reporter_count"] is not None else 1,
            fraud_flags=flags
        )
