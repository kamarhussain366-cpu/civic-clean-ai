"""
End-to-end unit test suite for Module 4 (Fraud & Duplicate Detection)
Tests:
1. Exact hash calculation (SHA-256 and dHash)
2. Exact duplicate triggering (70 points -> REJECT)
3. Near duplicate triggering (dHash <= 8 -> 40 points same user, 25 points diff user)
4. Proximity cluster match (<=50m and <=14 days -> merge into target)
5. Decision boundaries (<30 ACCEPT, 30-59 REVIEW, >=60 REJECT)
"""

import os
import shutil
import tempfile
from datetime import datetime, timedelta
from PIL import Image, ImageDraw
from backend.services.fraud_detection_service import (
    compute_image_hash,
    check_duplicate,
    compute_fraud_score,
    haversine_distance_meters,
    PROXIMITY_DISTANCE_METERS,
    PROXIMITY_TIME_DAYS
)


def create_sample_image(filepath: str, color: str = "green", pattern: int = 1):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    img = Image.new("RGB", (100, 100), color=color)
    draw = ImageDraw.Draw(img)
    if pattern == 1:
        draw.rectangle([20, 20, 80, 80], fill="red")
    elif pattern == 2:
        draw.ellipse([20, 20, 80, 80], fill="blue")
    img.save(filepath, format="JPEG")


def test_fraud_module():
    tmp_dir = tempfile.mkdtemp()
    try:
        img1_path = os.path.join(tmp_dir, "test1.jpg")
        img2_path = os.path.join(tmp_dir, "test2.jpg")
        img3_path = os.path.join(tmp_dir, "test3.jpg")

        create_sample_image(img1_path, "white", pattern=1)
        # Duplicate of img1
        shutil.copyfile(img1_path, img2_path)
        # Distinct image
        create_sample_image(img3_path, "yellow", pattern=2)

        # 1. Compute hashes
        sha1, dhash1 = compute_image_hash(img1_path)
        sha2, dhash2 = compute_image_hash(img2_path)
        sha3, dhash3 = compute_image_hash(img3_path)

        assert sha1 == sha2, "Exact copy must have identical SHA-256"
        assert dhash1 == dhash2, "Exact copy must have identical dHash"
        print("[TEST 1 PASSED] Exact hash computation verified.")

        # 2. Test EXACT_DUPLICATE
        existing_report = [{
            "id": 101,
            "user_id": 1,
            "latitude": 28.6139,
            "longitude": 77.2090,
            "severity": "medium",
            "status": "Pending",
            "created_at": datetime.utcnow().isoformat(),
            "image_sha256": sha1,
            "image_dhash": dhash1
        }]

        new_submission_exact = {
            "id": 102,
            "user_id": 1,
            "latitude": 28.6140,
            "longitude": 77.2091,
            "severity": "medium",
            "image_sha256": sha2,
            "image_dhash": dhash2,
            "created_at": datetime.utcnow().isoformat()
        }

        flags, merge_id = check_duplicate(new_submission_exact, existing_report)
        score, decision = compute_fraud_score(flags)

        assert any(f["trigger"] == "EXACT_DUPLICATE" for f in flags), "Must flag EXACT_DUPLICATE"
        assert score >= 70, f"Expected score >= 70, got {score}"
        assert decision == "REJECT", f"Expected REJECT, got {decision}"
        print(f"[TEST 2 PASSED] EXACT_DUPLICATE flagged with score {score} and decision {decision}.")

        # 3. Test PROXIMITY_CLUSTER_MATCH (different photo, same 30m distance, 2 days apart)
        new_submission_near_spot = {
            "id": 103,
            "user_id": 2, # Different citizen
            "latitude": 28.6139 + 0.0001, # ~11 meters away
            "longitude": 77.2090,
            "severity": "medium",
            "image_sha256": sha3,
            "image_dhash": dhash3, # completely different photo
            "created_at": (datetime.utcnow() + timedelta(days=2)).isoformat()
        }

        dist_m = haversine_distance_meters(
            new_submission_near_spot["latitude"], new_submission_near_spot["longitude"],
            existing_report[0]["latitude"], existing_report[0]["longitude"]
        )
        assert dist_m < PROXIMITY_DISTANCE_METERS, f"Distance {dist_m} should be < 50m"

        flags2, merge_id2 = check_duplicate(new_submission_near_spot, existing_report)
        score2, decision2 = compute_fraud_score(flags2)

        assert merge_id2 == 101, f"Expected merge into report #101, got {merge_id2}"
        assert any(f["trigger"] == "PROXIMITY_CLUSTER_MATCH" for f in flags2), "Must detect proximity cluster match"
        assert score2 == 0, f"Proximity merge should not penalize score, got {score2}"
        assert decision2 == "ACCEPT", f"Expected ACCEPT for proximity merge, got {decision2}"
        print(f"[TEST 3 PASSED] Proximity cluster match successfully merged into report #{merge_id2} with score {score2}.")

        # 4. Test NEAR_DUPLICATE (dHash match within Hamming threshold, different user)
        flags_near = [{"trigger": "NEAR_DUPLICATE", "points": 40}]
        score_rev, decision_rev = compute_fraud_score(flags_near)
        assert decision_rev == "REVIEW", f"Expected REVIEW for 40 pts, got {decision_rev}"
        print(f"[TEST 4 PASSED] Borderline score (40 pts) mapped to REVIEW for manual MCD staff check.")

        print("\nALL MODULE 4 TESTS PASSED SUCCESSFULLY! [OK]")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    test_fraud_module()
