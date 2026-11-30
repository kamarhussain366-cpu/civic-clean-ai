"""
test_hash_matching.py — Standalone diagnostic for Issue 1.

Verifies that compute_image_hash() is deterministic when called on
the same file twice (SHA-256 and dHash should be identical).

Also tests the code path used in the live API:
  - Write raw bytes to disk → call compute_image_hash(dest_path)
  vs
  - SHA-256 computed directly from raw bytes in memory

If the two approaches produce DIFFERENT SHA-256 values the bug is
confirmed: JPEG re-encoding is altering the file after saving.
(Pillow re-encodes on save by default, changing the byte stream.)
"""

import os
import io
import sys
import hashlib
import tempfile
import shutil
from pathlib import Path
from PIL import Image, ImageDraw

# ── Make sure the project root is importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.fraud_detection_service import compute_image_hash


# ── Helpers ─────────────────────────────────────────────────────────────────

def sha256_of_bytes(data: bytes) -> str:
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def sha256_of_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def make_test_jpeg_bytes() -> bytes:
    """Create a synthetic JPEG image and return its raw bytes."""
    img = Image.new("RGB", (120, 120), color="forestgreen")
    draw = ImageDraw.Draw(img)
    draw.rectangle([30, 30, 90, 90], fill="darkorange")
    draw.ellipse([50, 50, 70, 70], fill="navy")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def write_bytes_to_file(raw: bytes, path: str):
    """Writes raw bytes to path exactly as the API endpoint does."""
    with open(path, "wb") as f:
        f.write(raw)


# ── Tests ────────────────────────────────────────────────────────────────────

def test_same_file_twice():
    """Calling compute_image_hash on the same path twice must be identical."""
    print("\n" + "="*70)
    print("TEST 1: Same file path called twice → hashes must match")
    print("="*70)

    tmp = tempfile.mkdtemp()
    try:
        path = os.path.join(tmp, "sample.jpg")
        raw = make_test_jpeg_bytes()
        write_bytes_to_file(raw, path)

        sha1, dhash1 = compute_image_hash(path)
        sha2, dhash2 = compute_image_hash(path)

        print(f"  Call 1 → SHA-256: {sha1}")
        print(f"  Call 2 → SHA-256: {sha2}")
        print(f"  SHA-256 match: {'YES ✓' if sha1 == sha2 else 'NO ✗ (BUG!)'}")
        print(f"  dHash match  : {'YES ✓' if dhash1 == dhash2 else 'NO ✗'}")

        assert sha1 == sha2, "BUG: compute_image_hash is NOT deterministic for same file path!"
        assert dhash1 == dhash2, "BUG: dHash is NOT deterministic for same file path!"
        print("  TEST 1 PASSED ✓")
        return sha1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_two_copies_of_same_raw_bytes():
    """
    Simulates what happens when the SAME photo file is uploaded twice:
      - raw_bytes identical
      - saved to two different filenames (as the API does with uuid filenames)
      - SHA-256 of file A vs file B must match
    """
    print("\n" + "="*70)
    print("TEST 2: Two files written from identical raw bytes → SHA-256 must match")
    print("="*70)

    tmp = tempfile.mkdtemp()
    try:
        raw = make_test_jpeg_bytes()

        path_a = os.path.join(tmp, "upload_aaaaaa.jpg")
        path_b = os.path.join(tmp, "upload_bbbbbb.jpg")
        write_bytes_to_file(raw, path_a)
        write_bytes_to_file(raw, path_b)

        sha_a, dhash_a = compute_image_hash(path_a)
        sha_b, dhash_b = compute_image_hash(path_b)

        print(f"  File A SHA-256 : {sha_a}")
        print(f"  File B SHA-256 : {sha_b}")
        print(f"  SHA-256 match  : {'YES ✓' if sha_a == sha_b else 'NO ✗ (BUG!)'}")

        # Also confirm in-memory sha256 of raw bytes equals both
        sha_raw = sha256_of_bytes(raw)
        print(f"  Raw bytes SHA-256: {sha_raw}")
        print(f"  Raw==FileA: {'YES ✓' if sha_raw == sha_a else 'NO ✗ — FILE WAS RE-ENCODED DURING SAVE (BUG!)'}")

        assert sha_a == sha_b, "BUG: Identical uploads produce different SHA-256 after file-save!"
        assert sha_raw == sha_a, "BUG: File bytes on disk differ from original upload bytes — re-encoding detected!"
        print("  TEST 2 PASSED ✓")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_different_images_differ():
    """Sanity check: different images must produce different SHA-256 and different dHash."""
    print("\n" + "="*70)
    print("TEST 3: Different images → SHA-256 and dHash must differ")
    print("="*70)

    tmp = tempfile.mkdtemp()
    try:
        img1 = Image.new("RGB", (120, 120), color="forestgreen")
        ImageDraw.Draw(img1).rectangle([30, 30, 90, 90], fill="red")

        img2 = Image.new("RGB", (120, 120), color="white")
        ImageDraw.Draw(img2).ellipse([20, 20, 100, 100], fill="purple")

        path_1 = os.path.join(tmp, "img1.jpg")
        path_2 = os.path.join(tmp, "img2.jpg")

        buf1 = io.BytesIO()
        img1.save(buf1, format="JPEG", quality=95)
        write_bytes_to_file(buf1.getvalue(), path_1)

        buf2 = io.BytesIO()
        img2.save(buf2, format="JPEG", quality=95)
        write_bytes_to_file(buf2.getvalue(), path_2)

        sha1, dhash1 = compute_image_hash(path_1)
        sha2, dhash2 = compute_image_hash(path_2)

        print(f"  Image 1 SHA-256: {sha1[:32]}...")
        print(f"  Image 2 SHA-256: {sha2[:32]}...")
        print(f"  SHA-256 differ : {'YES ✓' if sha1 != sha2 else 'NO ✗ (collision!)'}")
        print(f"  Image 1 dHash  : {dhash1}")
        print(f"  Image 2 dHash  : {dhash2}")
        print(f"  dHash differ   : {'YES ✓' if dhash1 != dhash2 else 'NO ✗ (collision!)'}")

        assert sha1 != sha2, "SHA-256 collision on different images — impossible unless identical bytes."
        print("  TEST 3 PASSED ✓")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_check_duplicate_sha256_ordering():
    """
    Verify that check_duplicate() runs STEP 1 (SHA-256) BEFORE STEP 3 (PROXIMITY).
    Both hash-match AND proximity-match conditions will be true simultaneously
    so we can prove which step fires first by checking the returned flag trigger.
    """
    print("\n" + "="*70)
    print("TEST 4: check_duplicate() STEP priority — SHA-256 must win over PROXIMITY")
    print("="*70)

    tmp = tempfile.mkdtemp()
    try:
        from backend.services.fraud_detection_service import check_duplicate, compute_fraud_score

        raw = make_test_jpeg_bytes()
        path_a = os.path.join(tmp, "report_orig.jpg")
        path_b = os.path.join(tmp, "report_dup.jpg")
        write_bytes_to_file(raw, path_a)
        write_bytes_to_file(raw, path_b)

        sha_a, dhash_a = compute_image_hash(path_a)
        sha_b, dhash_b = compute_image_hash(path_b)

        # Create existing report with same hash, same location (both conditions met)
        existing = [{
            "id": 999,
            "user_id": 1,
            "latitude": 28.6000,
            "longitude": 77.2000,
            "severity": "medium",
            "is_garbage": True,
            "status": "Pending",
            "created_at": "2026-10-07T10:00:00",
            "image_sha256": sha_a,
            "image_dhash": dhash_a,
            "reporter_count": 1,
            "merged_into_report_id": None,
        }]

        candidate = {
            "user_id": 2,
            "latitude": 28.6000,  # Same location → PROXIMITY would also fire
            "longitude": 77.2000,
            "severity": "medium",
            "is_garbage": True,
            "image_sha256": sha_b,
            "image_dhash": dhash_b,
            "created_at": "2026-10-07T12:00:00",
        }

        flags, merge_id = check_duplicate(candidate, existing)
        first_trigger = flags[0]["trigger"] if flags else "NONE"

        print(f"  First triggered flag: {first_trigger}")
        print(f"  Merge target ID     : {merge_id}")
        assert first_trigger == "EXACT_DUPLICATE", (
            f"BUG: Expected EXACT_DUPLICATE to fire first, got {first_trigger}"
        )
        assert merge_id == 999, f"Expected merge into #999, got {merge_id}"
        print("  TEST 4 PASSED ✓ — EXACT_DUPLICATE fires before PROXIMITY_CLUSTER_MATCH")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    print("\n[DIAGNOSTIC] Module 4 Hash Matching Diagnostic - Civic Clean AI")
    print("="*70)

    try:
        test_same_file_twice()
        test_two_copies_of_same_raw_bytes()
        test_different_images_differ()
        test_check_duplicate_sha256_ordering()
        print("\n[ALL DIAGNOSTIC TESTS PASSED]")
    except AssertionError as e:
        print(f"\n[DIAGNOSTIC FAILED]: {e}")
        sys.exit(1)
