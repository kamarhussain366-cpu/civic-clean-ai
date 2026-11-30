"""
Test script for Task 4:
Submits the same image file 3 times via the FastAPI TestClient / API
Confirms:
1. All 3 end up with the same merged_into_report_id (pointing to the first one)
2. reporter_count = 3 on that first report
3. The other 2 submissions do NOT appear as separate report cards on the default dashboard (GET /api/reports)
4. Confirm SHA-256 computation is deterministic and logged
"""

import os
import io
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from backend.main import app
from backend.database import get_db

client = TestClient(app)

def create_in_memory_image():
    img = Image.new("RGB", (120, 120), color="blue")
    draw = ImageDraw.Draw(img)
    draw.rectangle([30, 30, 90, 90], fill="yellow")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()

def test_three_identical_submissions():
    img_bytes = create_in_memory_image()
    
    # 1. First submission
    files1 = {"photo": ("test_pile.jpg", io.BytesIO(img_bytes), "image/jpeg")}
    data1 = {
        "user_id": 1,
        "latitude": 28.6200,
        "longitude": 77.2100,
        "description": "First report of pile"
    }
    res1 = client.post("/api/reports", data=data1, files=files1)
    assert res1.status_code == 201, f"Failed 1st submission: {res1.text}"
    rep1 = res1.json()
    rep1_id = rep1["id"]
    rep1_sha = rep1["image_sha256"]
    print(f"\n[SUBMISSION 1] Created Report #{rep1_id} with SHA-256: {rep1_sha}")
    assert rep1["merged_into_report_id"] is None
    assert rep1["reporter_count"] == 1

    # 2. Second submission with the exact same image and same location
    files2 = {"photo": ("test_pile.jpg", io.BytesIO(img_bytes), "image/jpeg")}
    data2 = {
        "user_id": 2,
        "latitude": 28.6200,
        "longitude": 77.2100,
        "description": "Second report of same pile"
    }
    res2 = client.post("/api/reports", data=data2, files=files2)
    assert res2.status_code == 201, f"Failed 2nd submission: {res2.text}"
    rep2 = res2.json()
    rep2_id = rep2["id"]
    rep2_sha = rep2["image_sha256"]
    print(f"[SUBMISSION 2] Created Report #{rep2_id} with SHA-256: {rep2_sha}")
    assert rep2_sha == rep1_sha, "SHA-256 must be identical across identical uploads"
    assert rep2["merged_into_report_id"] == rep1_id, f"Report 2 should merge into #{rep1_id}, got {rep2['merged_into_report_id']}"
    # Verify exact duplicate trigger was logged and flagged
    flags2 = rep2.get("fraud_flags") or []
    assert any(f["trigger"] == "EXACT_DUPLICATE" for f in flags2), f"Expected EXACT_DUPLICATE flag, got {flags2}"

    # 3. Third submission with the exact same image
    files3 = {"photo": ("test_pile.jpg", io.BytesIO(img_bytes), "image/jpeg")}
    data3 = {
        "user_id": 3,
        "latitude": 28.6200,
        "longitude": 77.2100,
        "description": "Third report of same pile"
    }
    res3 = client.post("/api/reports", data=data3, files=files3)
    assert res3.status_code == 201, f"Failed 3rd submission: {res3.text}"
    rep3 = res3.json()
    rep3_id = rep3["id"]
    rep3_sha = rep3["image_sha256"]
    print(f"[SUBMISSION 3] Created Report #{rep3_id} with SHA-256: {rep3_sha}")
    assert rep3_sha == rep1_sha, "SHA-256 must be identical across identical uploads"
    assert rep3["merged_into_report_id"] == rep1_id, f"Report 3 should merge into root #{rep1_id}, got {rep3['merged_into_report_id']}"

    # 4. Check Root Report in DB has reporter_count = 3
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, reporter_count, merged_into_report_id FROM reports WHERE id = ?", (rep1_id,))
        row1 = cursor.fetchone()
        assert row1["reporter_count"] == 3, f"Expected reporter_count = 3, got {row1['reporter_count']}"
        print(f"[ROOT CHECK] Report #{rep1_id} reporter_count = {row1['reporter_count']} [OK]")

    # 5. Check Default Dashboard (GET /api/reports) does NOT show the other 2 submissions
    res_dash = client.get("/api/reports")
    assert res_dash.status_code == 200
    dash_reports = res_dash.json()
    dash_ids = [r["id"] for r in dash_reports]

    assert rep1_id in dash_ids, f"Root report #{rep1_id} must appear on dashboard"
    assert rep2_id not in dash_ids, f"Merged duplicate #{rep2_id} must NOT appear on dashboard"
    assert rep3_id not in dash_ids, f"Merged duplicate #{rep3_id} must NOT appear on dashboard"

    # Find rep1 on dashboard and check reporter_count = 3
    root_on_dash = next(r for r in dash_reports if r["id"] == rep1_id)
    assert root_on_dash["reporter_count"] == 3
    assert root_on_dash["merged_into_report_id"] is None
    print(f"[DASHBOARD CHECK] Only Report #{rep1_id} appears on active dashboard with reporter_count=3. Rep #{rep2_id} and #{rep3_id} excluded [OK]")

    print("\nALL 3-SUBMISSION EXACT DUPLICATE MERGE TESTS PASSED SUCCESSFULLY! [OK]")

if __name__ == "__main__":
    test_three_identical_submissions()
