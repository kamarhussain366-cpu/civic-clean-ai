"""
================================================================================
Civic Clean AI - Module 4: Fraud & Duplicate Detection Service
================================================================================

This module runs alongside Module 1 (AI verification) on every new citizen report.
It detects fraudulent, spam, duplicate, or re-uploaded photos and identifies
reports that represent the same spatial/temporal garbage incident so MCD
resources are not dispatched multiple times to the exact same pile.

Strict Matching Priority & Mutual Exclusivity
=============================================
The three detection mechanisms are checked in STRICT ORDER — each step exits
immediately upon a match, never proceeding to the next weaker step:

  STEP 1 — EXACT_DUPLICATE (SHA-256 binary hash match):
      Checked first across ALL existing reports regardless of location or
      severity. A SHA-256 match means the identical file bytes were uploaded
      again; merge immediately and stop.

  STEP 2 — NEAR_DUPLICATE (perceptual dHash Hamming distance <= 8):
      Checked second across ALL existing reports if Step 1 produced no match.
      A low Hamming distance means the images are visually indistinguishable
      (cropped, rescaled, WhatsApp-compressed copy). Merge and stop.

  STEP 3 — PROXIMITY_CLUSTER_MATCH (spatial + temporal + category):
      ONLY executed when both Step 1 AND Step 2 found no image match.
      This represents DIFFERENT citizens submitting DIFFERENT photos of the
      SAME physical garbage pile in the real world.

      Strict conditions for PROXIMITY_CLUSTER_MATCH (all must be true):
        (a) Both reports must have is_garbage = True (a "not_garbage" photo
            is NEVER eligible for clustering with anything; it is not a
            valid civic issue).
        (b) Their severity labels must be IDENTICAL — not just "in the same
            rough category". "medium" matches "medium" only.
        (c) Spatial distance <= PROXIMITY_DISTANCE_METERS (50 m).
        (d) Time gap <= PROXIMITY_TIME_DAYS (14 days).
        (e) Existing report must be unresolved (Pending or In Progress).

Configurable Thresholds — Known Limitation
==========================================
  PROXIMITY_DISTANCE_METERS = 50.0 m
  PROXIMITY_TIME_DAYS       = 14 days
  DHASH_HAMMING_THRESHOLD   = 8 bits

These are heuristic, hand-picked domain thresholds reflecting typical Indian
urban neighbourhood density and MCD resolution cycles. They are NOT learned
from regression data.
"""

import os
import hashlib
import logging
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional
from PIL import Image
import imagehash

from .routing_service import haversine_distance

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configurable constants (documented as heuristic, not data-derived)
# ---------------------------------------------------------------------------
PROXIMITY_DISTANCE_METERS: float = 50.0
PROXIMITY_TIME_DAYS: int = 14
DHASH_HAMMING_THRESHOLD: int = 8

# Fraud scoring weights
SCORE_EXACT_DUPLICATE: int = 70
SCORE_NEAR_DUPLICATE_SAME_USER: int = 40
SCORE_NEAR_DUPLICATE_DIFF_USER: int = 25

# Decision thresholds
THRESHOLD_REVIEW: int = 30
THRESHOLD_REJECT: int = 60


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def compute_image_hash(image_path: str) -> Tuple[str, str]:
    """
    Computes both exact SHA-256 (deterministic binary match) and perceptual
    dHash from the raw file bytes on disk without any re-encoding.

    SHA-256 is computed by reading the file in 64 KB chunks — NOT through
    Pillow, so JPEG re-encoding never alters the bytes used for comparison.

    Returns:
      (sha256_hex_str, dhash_hex_str)
    """
    if not os.path.isabs(image_path):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if image_path.startswith("/uploads/"):
            image_path = os.path.join(base_dir, image_path.lstrip("/"))
        elif image_path.startswith("uploads/"):
            image_path = os.path.join(base_dir, image_path)

    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")

    # --- SHA-256 from raw binary bytes (never re-encoded) ---
    sha256 = hashlib.sha256()
    with open(image_path, "rb") as f:
        while chunk := f.read(65536):
            sha256.update(chunk)
    sha256_hash = sha256.hexdigest()

    # --- perceptual dHash from Pillow (fine to decode for visual comparison) ---
    with Image.open(image_path) as img:
        dh = imagehash.dhash(img.convert("RGB"))
        dhash_str = str(dh)

    print(f"[Module4] Hash | File: {os.path.basename(image_path)} | SHA256: {sha256_hash} | dHash: {dhash_str}")
    logger.info(f"[Module4] Hash | {os.path.basename(image_path)} | SHA256: {sha256_hash} | dHash: {dhash_str}")
    return sha256_hash, dhash_str


def calculate_dhash_hamming_distance(hash1_str: str, hash2_str: str) -> Optional[int]:
    """Hamming distance between two hex dHash strings. None if either is invalid."""
    try:
        return int(imagehash.hex_to_hash(hash1_str) - imagehash.hex_to_hash(hash2_str))
    except Exception as e:
        logger.warning(f"[Module4] dHash distance error: {e}")
        return None


def haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance between two GPS coordinates in metres (routing_service returns km)."""
    return haversine_distance(lat1, lon1, lat2, lon2) * 1000.0


def resolve_original_report_id(
    matched_report: Dict[str, Any],
    existing_by_id: Dict[int, Dict[str, Any]]
) -> int:
    """
    Walk up the merged_into_report_id chain to find the root report ID.
    Prevents all duplicates of duplicates from scattering across multiple
    parent records; they all collapse into the single primary report.
    """
    current = matched_report
    visited: set = set()
    while current and current.get("merged_into_report_id"):
        parent_id = current["merged_into_report_id"]
        if parent_id in visited or parent_id == current.get("id"):
            break
        visited.add(parent_id)
        current = existing_by_id.get(parent_id, current)
        if current.get("id") == parent_id:
            break
    return current.get("id")


# ---------------------------------------------------------------------------
# Core duplicate / fraud checker
# ---------------------------------------------------------------------------

def check_duplicate(
    new_report: Dict[str, Any],
    existing_reports: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    """
    Evaluate whether a new submission duplicates or spatially clusters with
    an existing report.

    Parameters
    ----------
    new_report : dict with keys:
        user_id, latitude, longitude, severity, is_garbage (bool),
        image_sha256, image_dhash, created_at
    existing_reports : list of dicts fetched from the DB

    Returns
    -------
    (flags, merge_target_report_id)
      flags  -- explainable audit list of triggered checks
      merge_target_report_id -- ID of the root report to merge into, or None
    """
    flags: List[Dict[str, Any]] = []

    new_sha    = new_report.get("image_sha256")
    new_dhash  = new_report.get("image_dhash")
    new_lat    = float(new_report.get("latitude", 0.0))
    new_lon    = float(new_report.get("longitude", 0.0))
    new_user   = new_report.get("user_id")
    # Normalise: severity and is_garbage from candidate
    new_sev    = (new_report.get("severity") or "").lower().strip()
    new_is_garbage = bool(new_report.get("is_garbage", True))

    existing_by_id = {r["id"]: r for r in existing_reports if r.get("id")}

    try:
        new_dt = datetime.fromisoformat(
            (new_report.get("created_at") or datetime.utcnow().isoformat()).replace("Z", "+00:00")
        )
    except Exception:
        new_dt = datetime.utcnow()

    # =========================================================================
    # STEP 1 — EXACT_DUPLICATE (SHA-256)
    # Runs first, across ALL existing reports, ignoring geography entirely.
    # =========================================================================
    print(f"[Module4] STEP 1 start — comparing new SHA256={new_sha} against {len(existing_reports)} existing reports")
    if new_sha:
        for ex in existing_reports:
            if ex.get("id") == new_report.get("id"):
                continue
            ex_sha = ex.get("image_sha256")
            print(f"[Module4]   vs report #{ex.get('id')} SHA256={ex_sha}")
            if ex_sha and new_sha == ex_sha:
                ex_id     = ex["id"]
                target_id = resolve_original_report_id(ex, existing_by_id)
                flags.append({
                    "trigger": "EXACT_DUPLICATE",
                    "points": SCORE_EXACT_DUPLICATE,
                    "matched_report_id": target_id,
                    "details": (
                        f"Identical SHA-256 matches Report #{ex_id} "
                        f"(root #{target_id})"
                    )
                })
                print(f"[Module4] STEP 1 HIT: EXACT_DUPLICATE with #{ex_id} -> merging into root #{target_id}")
                logger.info(f"[Module4] EXACT_DUPLICATE with #{ex_id} -> root #{target_id}")
                return flags, target_id

    print(f"[Module4] STEP 1 done — no SHA-256 match found")

    # =========================================================================
    # STEP 2 — NEAR_DUPLICATE (perceptual dHash)
    # Only reached if Step 1 found nothing.
    # =========================================================================
    print(f"[Module4] STEP 2 start — dHash comparison (threshold={DHASH_HAMMING_THRESHOLD})")
    if new_dhash:
        best: Optional[Dict[str, Any]] = None
        best_dist = 999

        for ex in existing_reports:
            if ex.get("id") == new_report.get("id"):
                continue
            ex_dhash = ex.get("image_dhash")
            if not ex_dhash:
                continue
            d = calculate_dhash_hamming_distance(new_dhash, ex_dhash)
            if d is not None:
                print(f"[Module4]   vs report #{ex.get('id')} dHash={ex_dhash} dist={d}")
            if d is not None and d <= DHASH_HAMMING_THRESHOLD and d < best_dist:
                best_dist = d
                best = ex

        if best is not None:
            ex_id     = best["id"]
            target_id = resolve_original_report_id(best, existing_by_id)
            same_user = (new_user == best.get("user_id"))
            pts       = SCORE_NEAR_DUPLICATE_SAME_USER if same_user else SCORE_NEAR_DUPLICATE_DIFF_USER
            flags.append({
                "trigger": "NEAR_DUPLICATE",
                "points": pts,
                "matched_report_id": target_id,
                "details": (
                    f"dHash Hamming={best_dist} <= {DHASH_HAMMING_THRESHOLD} "
                    f"({'same user' if same_user else 'diff user'}), "
                    f"Report #{ex_id} (root #{target_id})"
                )
            })
            print(f"[Module4] STEP 2 HIT: NEAR_DUPLICATE with #{ex_id} dist={best_dist} -> root #{target_id}")
            logger.info(f"[Module4] NEAR_DUPLICATE with #{ex_id} dist={best_dist} -> root #{target_id}")
            return flags, target_id

    print(f"[Module4] STEP 2 done — no near-duplicate found")

    # =========================================================================
    # STEP 3 — PROXIMITY_CLUSTER_MATCH
    # Only reached when BOTH Step 1 and Step 2 found nothing.
    #
    # Guard rails (all must pass):
    #   • new report must be is_garbage=True (never cluster "not_garbage")
    #   • existing report must be is_garbage=True
    #   • severity labels must be IDENTICAL (not just "same bucket")
    #   • within PROXIMITY_DISTANCE_METERS
    #   • within PROXIMITY_TIME_DAYS
    #   • existing report is unresolved (Pending / In Progress)
    # =========================================================================
    print(f"[Module4] STEP 3 start — proximity cluster check (new is_garbage={new_is_garbage}, sev={new_sev})")

    # Rule: never cluster a "not_garbage" submission with anything
    if not new_is_garbage:
        print("[Module4] STEP 3 skipped — new report is_garbage=False, not eligible for proximity merging")
        logger.info("[Module4] STEP 3 skipped — not_garbage report is ineligible for proximity merge")
        print("[Module4] NO MATCH: unique submission (not_garbage).")
        return flags, None

    best_prox = None
    best_prox_dist = float("inf")

    for ex in existing_reports:
        if ex.get("id") == new_report.get("id"):
            continue

        ex_status = ex.get("status", "Pending")
        if ex_status not in ("Pending", "In Progress"):
            continue

        # Guard (a): existing report must also be is_garbage=True
        ex_is_garbage = bool(ex.get("is_garbage", True))
        if not ex_is_garbage:
            print(f"[Module4]   skipping #{ex.get('id')} — existing is_garbage=False")
            continue

        # Guard (b): severity labels must be IDENTICAL
        ex_sev = (ex.get("severity") or "").lower().strip()
        if new_sev != ex_sev or new_sev == "not_garbage" or ex_sev == "not_garbage":
            print(f"[Module4]   skipping #{ex.get('id')} — severity mismatch ({new_sev} != {ex_sev})")
            continue

        # Guard (c,d): spatial and temporal proximity
        ex_lat = float(ex.get("latitude", 0.0))
        ex_lon = float(ex.get("longitude", 0.0))
        dist_m = haversine_distance_meters(new_lat, new_lon, ex_lat, ex_lon)

        try:
            ex_dt       = datetime.fromisoformat((ex.get("created_at") or "").replace("Z", "+00:00"))
            time_days   = abs((new_dt - ex_dt).total_seconds()) / 86400.0
        except Exception:
            time_days = 999.0

        print(f"[Module4]   #{ex.get('id')}: dist={dist_m:.1f}m  days={time_days:.1f}  sev={ex_sev}")

        if dist_m <= PROXIMITY_DISTANCE_METERS and time_days <= PROXIMITY_TIME_DAYS and dist_m < best_prox_dist:
            best_prox_dist = dist_m
            best_prox = (ex, dist_m, time_days)

    if best_prox is not None:
        matched_ex, dist_m, time_d = best_prox
        ex_id     = matched_ex["id"]
        target_id = resolve_original_report_id(matched_ex, existing_by_id)
        flags.append({
            "trigger": "PROXIMITY_CLUSTER_MATCH",
            "points": 0,
            "matched_report_id": target_id,
            "details": (
                f"Within {dist_m:.1f}m and {time_d:.1f}d of active Report #{ex_id} "
                f"(identical severity={new_sev}, both is_garbage=True, root #{target_id})"
            )
        })
        print(f"[Module4] STEP 3 HIT: PROXIMITY_CLUSTER_MATCH with #{ex_id} ({dist_m:.1f}m) -> root #{target_id}")
        logger.info(f"[Module4] PROXIMITY_CLUSTER_MATCH with #{ex_id} ({dist_m:.1f}m) -> root #{target_id}")
        return flags, target_id

    print("[Module4] NO MATCH: unique submission. Creating new independent report.")
    logger.info("[Module4] NO MATCH: unique submission.")
    return flags, None


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def compute_fraud_score(flags: List[Dict[str, Any]]) -> Tuple[int, str]:
    """
    Maps cumulative flag points to a fraud decision:
      score < 30  -> ACCEPT
      30 <= score < 60 -> REVIEW  (manual MCD staff check)
      score >= 60 -> REJECT
    """
    total = min(max(sum(f.get("points", 0) for f in flags), 0), 100)
    if total < THRESHOLD_REVIEW:
        return total, "ACCEPT"
    if total < THRESHOLD_REJECT:
        return total, "REVIEW"
    return total, "REJECT"
