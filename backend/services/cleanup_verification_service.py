"""
Module 5 - Before/After Cleanup Verification
============================================
Decides whether a reported garbage spot was REALLY cleaned, using the
"before" photo (citizen's original report) and the "after" photo (MCD worker).

Gates run in this order and stop at the first failure:
  Gate 0  GPS      : after-photo location must be near the report (optional)
  Gate 1  Scene    : ORB + RANSAC - is it the SAME place? (needs opencv)
  Gate 2  Garbage  : Module 1 CNN on the after photo - is garbage gone?
  Gate 3  Change   : SSIM - did the picture actually change? (needs scikit-image)

Gates 1 and 3 are skipped (not failed) if opencv / scikit-image is missing,
so this module can never crash the app.

NOTE: all thresholds are hand-picked starting values, NOT learned from data.
Tune them after testing with real before/after photos.
"""

import os
from typing import Dict, Any, Optional, Tuple

from .verification_service import predict_garbage
from .routing_service import haversine_distance  # returns kilometres

try:
    from PIL import Image, ExifTags
    _HAS_PIL = True
except Exception:  # pragma: no cover
    _HAS_PIL = False

# ---------------------------------------------------------------------------
# Tunable thresholds
# ---------------------------------------------------------------------------
MAX_DIST_M = 75.0            # Gate 0: after-photo must be within this of the report
ENABLE_SCENE_CHECK = True    # Gate 1 on/off
MIN_INLIERS = 20             # Gate 1: min RANSAC inliers to call it "same scene"
MIN_INLIER_RATIO = 0.30      # Gate 1: inliers / good matches
ENABLE_CHANGE_CHECK = True   # Gate 3 on/off
LOW_SSIM = 0.5               # Gate 3: pixel is "changed" if local SSIM below this
MIN_CHANGE = 0.01            # Gate 3: at least 1% of pixels must change
GARBAGE_STILL_CONF = 0.60    # Gate 2: garbage + conf >= this  -> NOT_CLEANED
MAX_SIDE = 640               # resize images for speed

try:
    import cv2
    import numpy as np
    _HAS_CV2 = True
except Exception:  # pragma: no cover
    _HAS_CV2 = False

try:
    from skimage.metrics import structural_similarity as _ssim
    _HAS_SSIM = True
except Exception:  # pragma: no cover
    _HAS_SSIM = False


def _result(status: str, reason: Optional[str], scores: Dict[str, Any]) -> Dict[str, Any]:
    return {"status": status, "reason": reason, "scores": scores}


def extract_exif_gps(image_path: str) -> Tuple[Optional[float], Optional[float]]:
    """Extract (latitude, longitude) from EXIF GPS metadata if present."""
    if not _HAS_PIL or not image_path or not os.path.exists(image_path):
        return None, None
    try:
        with Image.open(image_path) as img:
            exif = img.getexif()
            if not exif:
                return None, None
            gps_info = None
            if hasattr(exif, "get_ifd"):
                try:
                    gps_info = exif.get_ifd(0x8825)
                except Exception:
                    gps_info = None
            if not gps_info:
                for tag_id, value in exif.items():
                    tag_name = ExifTags.TAGS.get(tag_id, tag_id)
                    if tag_name == "GPSInfo":
                        gps_info = value
                        break
            if not gps_info:
                return None, None

            def _to_degrees(dms):
                if not dms or len(dms) < 3:
                    return None
                d = float(dms[0])
                m = float(dms[1])
                s = float(dms[2])
                return d + (m / 60.0) + (s / 3600.0)

            lat_ref = gps_info.get(1)
            lat_dms = gps_info.get(2)
            lon_ref = gps_info.get(3)
            lon_dms = gps_info.get(4)

            if lat_dms and lon_dms:
                lat = _to_degrees(lat_dms)
                lon = _to_degrees(lon_dms)
                if lat is not None and lat_ref and str(lat_ref).upper().startswith("S"):
                    lat = -lat
                if lon is not None and lon_ref and str(lon_ref).upper().startswith("W"):
                    lon = -lon
                return lat, lon
    except Exception:
        pass
    return None, None


def _load_gray(path: str):
    img = cv2.imread(path)
    if img is None:
        return None
    h, w = img.shape[:2]
    scale = MAX_SIDE / float(max(h, w))
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    return img


def align_to_before(before_img, after_img):
    """ORB features + RANSAC homography. Returns (warped_after, good, inliers)."""
    g1 = cv2.cvtColor(before_img, cv2.COLOR_BGR2GRAY)
    g2 = cv2.cvtColor(after_img, cv2.COLOR_BGR2GRAY)
    orb = cv2.ORB_create(nfeatures=1500)
    k1, d1 = orb.detectAndCompute(g1, None)
    k2, d2 = orb.detectAndCompute(g2, None)
    if d1 is None or d2 is None or len(k1) < 10 or len(k2) < 10:
        return None, 0, 0

    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
    pairs = matcher.knnMatch(d2, d1, k=2)
    good = [m for m, n in (p for p in pairs if len(p) == 2) if m.distance < 0.75 * n.distance]
    if len(good) < 10:
        return None, len(good), 0

    src = np.float32([k2[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([k1[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
    if H is None:
        return None, len(good), 0
    inliers = int(mask.sum())
    h, w = before_img.shape[:2]
    warped = cv2.warpPerspective(after_img, H, (w, h))
    return warped, len(good), inliers


def change_fraction(before_img, warped_after) -> float:
    """Fraction of pixels whose local SSIM is below LOW_SSIM."""
    a = cv2.cvtColor(before_img, cv2.COLOR_BGR2GRAY)
    b = cv2.cvtColor(warped_after, cv2.COLOR_BGR2GRAY)
    _, full = _ssim(a, b, full=True, data_range=255)
    return float((full < LOW_SSIM).mean())


def verify_cleanup(
    before_path: str,
    after_path: str,
    report_lat: float,
    report_lon: float,
    after_lat: Optional[float] = None,
    after_lon: Optional[float] = None,
) -> Dict[str, Any]:
    scores: Dict[str, Any] = {}

    # ---- Gate 0: location --------------------------------------------------
    # If GPS coordinates not provided explicitly, attempt EXIF extraction from after photo
    if (after_lat is None or after_lon is None) and after_path:
        exif_lat, exif_lon = extract_exif_gps(after_path)
        if exif_lat is not None and exif_lon is not None:
            after_lat, after_lon = exif_lat, exif_lon
            scores["exif_gps_extracted"] = True
            scores["after_lat"] = round(after_lat, 6)
            scores["after_lon"] = round(after_lon, 6)

    if after_lat is not None and after_lon is not None:
        dist_m = haversine_distance(report_lat, report_lon, after_lat, after_lon) * 1000.0
        scores["dist_m"] = round(dist_m, 1)
        if dist_m > MAX_DIST_M:
            return _result("REJECTED", f"Photo taken {dist_m:.0f} m away from the report location", scores)

    warped = None
    before_img = after_img = None

    # ---- Gate 1: same place? ----------------------------------------------
    if ENABLE_SCENE_CHECK and _HAS_CV2 and before_path and os.path.exists(before_path):
        try:
            before_img = _load_gray(before_path)
            after_img = _load_gray(after_path)
            if before_img is not None and after_img is not None:
                warped, good, inliers = align_to_before(before_img, after_img)
                scores["good_matches"] = good
                scores["inliers"] = inliers
                ratio = (inliers / good) if good else 0.0
                if warped is None or inliers < MIN_INLIERS or ratio < MIN_INLIER_RATIO:
                    return _result("REJECTED", "After photo does not look like the same place as the report photo", scores)
        except Exception as e:
            scores["scene_check_error"] = str(e)
            warped = None

    # ---- Gate 2: is garbage gone? -----------------------------------------
    try:
        pred = predict_garbage(after_path)
    except Exception as e:
        return _result("MANUAL_REVIEW", f"AI check failed: {e}", scores)

    conf = float(pred.get("confidence", 0.0))
    scores["garbage_prob_after"] = round(conf, 2) if pred.get("is_garbage") else round(1 - conf, 2)
    scores["after_label"] = pred.get("severity") or "not_garbage"
    if pred.get("is_garbage"):
        if conf >= GARBAGE_STILL_CONF:
            return _result("NOT_CLEANED", "Garbage is still visible in the after photo", scores)
        return _result("MANUAL_REVIEW", "AI is unsure whether garbage remains", scores)

    # ---- Gate 3: did the picture really change? ----------------------------
    if ENABLE_CHANGE_CHECK and _HAS_SSIM and _HAS_CV2 and warped is not None and before_img is not None:
        try:
            changed = change_fraction(before_img, warped)
            scores["changed_area"] = round(changed, 3)
            if changed < MIN_CHANGE:
                return _result("MANUAL_REVIEW", "No visible change between before and after photos", scores)
        except Exception as e:
            scores["change_check_error"] = str(e)

    return _result("VERIFIED", None, scores)
