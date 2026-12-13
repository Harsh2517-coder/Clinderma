"""How well does the RF-DETR type detector recover a photo's MIX of acne types?  Held-out patient-style photos with box labels (YOLO format, class ids 0 comedone, 1 nodule, 2 papule, 3 pustule, 4 cyst).
    python3 eval_types.py <test_dir with images/ and labels/>  [model.onnx]       -> prints a table and writes models/type_model_metrics.json
Per photo: total-variation distance between the detector's type shares and the labelled shares (0 = same mix, 1 = completely different), and whether the main type is right.
The baseline is the fixed 'unknown sex' template that new scans used before the detector."""
import glob, json, os, sys

import cv2, numpy as np

import acne_types as AT, detectors, type_model

T = sys.argv[1]; M = sys.argv[2] if len(sys.argv) > 2 else type_model.DEFAULT; CL = type_model.CLASSES; order = [AT.TYPES.index(c) for c in CL]
det = detectors.OnnxDetector(M, CL, 0.05, 512); tmpl = np.array([AT.TEMPLATE[""][t] for t in AT.TYPES]); rows = []
for im in sorted(glob.glob(T + "/images/*")):
    g = np.zeros(5)
    for l in open(os.path.join(T, "labels", os.path.splitext(os.path.basename(im))[0] + ".txt")):
        p = l.split()
        if len(p) >= 5: g[order[int(p[0])]] += 1
    img = cv2.imread(im)
    if g.sum() and img is not None: rows.append((g / g.sum(), det.detect(img, 0.05)))
GS = np.array([r[0] for r in rows]); out = {"photos": len(rows), "model": os.path.basename(M), "rows": {}}


def score(P):
    tv = float(np.abs(P - GS).sum(1).mean() / 2); top = float((P.argmax(1) == GS.argmax(1)).mean()); return {"tv_distance": round(tv, 3), "main_type_right": round(top, 3)}


out["rows"]["fixed template (before)"] = score(np.tile(tmpl, (len(rows), 1)))
for conf in (0.10, 0.15, 0.20, 0.30):
    P, zero = [], 0
    for _, dets in rows:
        c = np.array([sum(1 for x in dets if x["cls"] == t and x["conf"] >= conf) for t in AT.TYPES], float)
        zero += c.sum() == 0; P.append(c / c.sum() if c.sum() else tmpl)                     # no detection: template fills in, as in the app
    out["rows"][f"detector conf {conf}"] = {**score(np.array(P)), "photos_with_no_detection": int(zero)}
for k, v in out["rows"].items(): print(f"{k:28s}", v)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "type_model_metrics.json"), "w"), indent=1)
