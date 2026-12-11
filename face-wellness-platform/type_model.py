"""Acne TYPE detector for new scans: the locally trained RF-DETR small (5 classes: comedone, nodule, papule, pustule, cyst; trained on ACNE04 lesion-type boxes plus patient photos).
It runs on each photo the patient uploads (locally, nothing leaves the machine) and returns how many lesions of each type it found.  scan.py still decides the spot count and the face zones;
this only decides the MIX of types (acne_types.for_scan splits each photo's counted spots by the mix).  People in the hard-coded registry and seeded history are not touched.
Model file (123 MB, kept out of the project): TYPE_MODEL_PATH, default ~/Downloads/FaceVeda_acne_detector/five_class_with_patient_photos/rfdetr-small-5class.onnx.  TYPE_MODEL=off disables it.
TYPE_MODEL_CONF (default 0.15) is the confidence cut-off, picked on held-out photos (models/type_model_metrics.json, made by eval_types.py).  Input: the whole photo stretched to 512 x 512."""
import os

import detectors

DEFAULT = os.path.expanduser("~/Downloads/FaceVeda_acne_detector/five_class_with_patient_photos/rfdetr-small-5class.onnx")
CLASSES = ["comedone", "nodule", "papule", "pustule", "cyst"]          # the model's class order
_m = {"d": None, "tried": False}


def get():
    """The loaded detector, or None when it is switched off, the file is missing or onnxruntime is not installed (the caller then falls back to the hard-coded mix)."""
    if _m["tried"]: return _m["d"]
    _m["tried"] = True
    if os.environ.get("TYPE_MODEL", "").lower() == "off": return None
    path = os.environ.get("TYPE_MODEL_PATH", DEFAULT)
    if not os.path.exists(path): return None
    try: _m["d"] = detectors.OnnxDetector(path, CLASSES, float(os.environ.get("TYPE_MODEL_CONF", "0.15")), 512)
    except Exception: _m["d"] = None
    return _m["d"]


def classify(bgr):
    """{type: lesions found} for one photo, or None when the model is not available or fails on this photo."""
    d = get()
    if d is None: return None
    try: found = d.detect(bgr)
    except Exception: return None
    return {t: sum(1 for x in found if x["cls"] == t) for t in CLASSES}
