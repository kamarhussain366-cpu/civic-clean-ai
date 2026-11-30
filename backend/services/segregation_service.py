"""
Module 7 (bonus) - Segregation Compliance Check (wet vs dry)
Level 1: bin-colour rule (OpenCV HSV)   -> supporting evidence only
Level 2: CNN P(segregated)              -> main verdict, OPTIONAL (used only if the model file exists)
Fusion  : thresholds + UNSURE band. Without a trained model the verdict is always UNSURE
          (colour alone never proves what is inside a bin). All thresholds are untuned starting values.
"""
import json
import os
from typing import Any, Dict, Optional

try:
    import cv2
    import numpy as np
    _HAS_CV2 = True
except Exception:  # pragma: no cover
    _HAS_CV2 = False

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BACKEND_DIR, "config", "segregation_config.json")

with open(CONFIG_PATH, "r", encoding="utf-8") as _f:
    CFG = json.load(_f)

_MODEL = None
_MODEL_TRIED = False


def colour_ratios(img_bgr) -> Dict[str, float]:
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    kernel = np.ones((5, 5), np.uint8)
    out = {}
    for name, ranges in CFG["bin_colours_hsv"].items():
        mask = np.zeros(hsv.shape[:2], np.uint8)
        for lo, hi in ranges:
            mask |= cv2.inRange(hsv, tuple(lo), tuple(hi))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        out[name] = float(mask.mean() / 255)
    return out


def bin_evidence(ratios: Dict[str, float]) -> str:
    m = CFG["min_colour_ratio"]
    wet, dry = ratios.get("wet_green", 0) >= m, ratios.get("dry_blue", 0) >= m
    if wet and dry:
        return "two_bins_visible"
    if wet or dry:
        return "one_bin_visible"
    return "no_bins_visible"


def _load_model():
    global _MODEL, _MODEL_TRIED
    if _MODEL_TRIED:
        return _MODEL
    _MODEL_TRIED = True
    path = os.path.join(BACKEND_DIR, CFG["model_path"])
    if os.path.exists(path):
        try:
            import tensorflow as tf
            _MODEL = tf.keras.models.load_model(path)
        except Exception:
            _MODEL = None
    return _MODEL


def predict_p_segregated(path: str) -> Optional[float]:
    """P(segregated) from the CNN (class order: mixed=0, segregated=1), or None if no model."""
    model = _load_model()
    if model is None:
        return None
    from PIL import Image
    img = Image.open(path).convert("RGB").resize((224, 224))
    arr = np.expand_dims(np.asarray(img, dtype="float32"), 0)  # model has preprocess_input inside
    return float(model.predict(arr, verbose=0)[0][0])


def decide(p: Optional[float], evidence: str) -> Dict[str, str]:
    hi, lo = CFG["p_segregated_high"], CFG["p_segregated_low"]
    if p is None:
        return {"label": "UNSURE", "reason": "No trained segregation model yet; bin-colour evidence only"}
    if p >= hi:
        return {"label": "SEGREGATED", "reason": "Waste appears to belong to a single stream"}
    if p <= lo:
        if evidence == "two_bins_visible":
            return {"label": "UNSURE", "reason": "Two bins visible but contents look mixed; human review"}
        return {"label": "MIXED", "reason": "Wet and dry waste appear together"}
    return {"label": "UNSURE", "reason": "Model is not confident; human review"}


def check_segregation(photo_path: str) -> Dict[str, Any]:
    ratios, evidence = {}, "no_bins_visible"
    if _HAS_CV2:
        img = cv2.imread(photo_path)
        if img is not None:
            h, w = img.shape[:2]
            s = CFG["max_side"] / float(max(h, w))
            if s < 1.0:
                img = cv2.resize(img, (int(w * s), int(h * s)))
            ratios = colour_ratios(img)
            evidence = bin_evidence(ratios)
    p = predict_p_segregated(photo_path)
    d = decide(p, evidence)
    conf = None if p is None else round(max(p, 1 - p), 2)
    return {
        "label": d["label"],
        "confidence": conf,
        "reason": d["reason"],
        "evidence": {
            "p_segregated": None if p is None else round(p, 3),
            "bin_evidence": evidence,
            "green_ratio": round(ratios.get("wet_green", 0.0), 3),
            "blue_ratio": round(ratios.get("dry_blue", 0.0), 3),
        },
        "model_version": CFG["model_version"] if p is not None else "colour-rule-only",
    }
