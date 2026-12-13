"""Explainable AI for the simulated outlook model (risk_sim), changed in four ways from plain per-feature SHAP.

Plain SHAP gives one number per input column.  That is hard for a patient to read and treats a noisy face scan like a reliable lab value.  This module computes EXACT Shapley values
(interventional, every coalition evaluated, so the values add up to the prediction with no sampling error) and changes the method as follows:

  1. GROUPED: attribution is over six patient-readable groups (body and age, sex, lifestyle, family history, reported conditions, face-scan pattern), not 24 columns.
  2. RELIABILITY-WEIGHTED: the face-scan group is shrunk by the scan's measured reliability for THIS patient (share-weighted per-zone precision, so a nose-heavy pattern, where the
     scan is poor, counts for less).  Both the raw and the trusted push are reported.
  3. EVIDENCE-GRADED: every group carries an evidence grade, and the explanation states how much of the push rests on established risk factors and how much on the unvalidated
     face-zone link.
  4. ACTIONABLE COUNTERFACTUAL: the smallest change in things the patient can change (sleep, stress, smoking, alcohol, weight) that would move the tier down, found by exhaustive
     search over a small grid; if none is enough, it says so.

It explains what the MODEL does.  The model is trained on synthetic data (see SIMULATION.md), so an explanation is not a statement about the patient's body.
"""
import itertools
from math import factorial

import numpy as np

import insights
import risk_sim as R

GROUPS = {"body_age": [0, 2], "sex": [1], "lifestyle": [3, 4, 5, 6], "family": [7, 8, 9], "reported": list(range(10, 18)), "face_scan": list(range(18, 24))}   # columns of risk_sim.features(..., True)
LABEL = {"body_age": "Age and body weight", "sex": "Gender", "lifestyle": "Lifestyle (stress, sleep, smoking, alcohol)", "family": "Family history", "reported": "Conditions you reported", "face_scan": "Face-scan pattern"}
EVIDENCE = {"body_age": "established", "sex": "established", "lifestyle": "established", "family": "established", "reported": "established", "face_scan": "unvalidated"}
COL = {"bmi": 2, "stress": 3, "sleep": 4, "smoke": 5, "alc": 6}
_bg = None


def background(n=150):
    """A fixed reference cohort from the same generator the model was trained on."""
    global _bg
    if _bg is None: _bg = R.features(R.generate(n, R.SCENARIOS[R.PRODUCT_SCENARIO], 11), True)
    return _bg


def shapley(f, x, bg, groups=GROUPS):
    """Exact interventional Shapley values over groups of columns.  f: (n,d)->(n,) ; x: (d,) ; bg: (m,d) reference rows.
    value(S) = mean over reference rows of f(x with the columns of S taken from x, the rest from the reference row).  Returns ({group: phi}, value(empty), value(all) = f(x))."""
    names = list(groups); G = len(names); m, d = bg.shape; X = np.repeat(bg[None], 1 << G, 0)
    for s in range(1 << G):
        for g in range(G):
            if s >> g & 1: X[s][:, groups[names[g]]] = x[groups[names[g]]]
    v = f(X.reshape(-1, d)).reshape(1 << G, m).mean(1); phi = np.zeros(G)
    for g in range(G):
        for s in range(1 << G):
            if s >> g & 1: continue
            k = bin(s).count("1"); phi[g] += factorial(k) * factorial(G - k - 1) / factorial(G) * (v[s | 1 << g] - v[s])
    return dict(zip(names, phi)), float(v[0]), float(v[-1])


def deletion_effect(f, x, bg, cols):
    """How far the prediction moves if these columns are replaced by the reference cohort (the usual faithfulness check)."""
    X = np.repeat(x[None], len(bg), 0); X[:, cols] = bg[:, cols]; return float(f(x[None])[0] - f(X).mean())


def reliability(rep, zone_precision):
    """Scan reliability for this patient: share-weighted zone precision relative to the best zone (1 = all spots are in zones the scan judges well)."""
    sh = rep.get("zone_share") or {}; s = sum(sh.get(z, 0) for z in insights.ZONES)
    if not zone_precision or s <= 0: return None
    best = max(zone_precision.get(z, 0) for z in insights.ZONES) or 1
    return round(sum(sh.get(z, 0) * zone_precision.get(z, 0) for z in insights.ZONES) / s / best, 2)


def counterfactual(f, x, tier, cutoffs, label):
    """Smallest change in modifiable factors that moves the tier down one step.  Fewest changed factors first, then the smallest normalised change."""
    lo, hi = cutoffs; target = hi if tier == "higher" else lo if tier == "typical" else None
    if target is None: return None
    opts = {"sleep": [x[COL["sleep"]]] + [s for s in (7.0, 7.5, 8.0) if s > x[COL["sleep"]]], "stress": [x[COL["stress"]]] + [v for v in (0.0, 1.0) if v < x[COL["stress"]]],
            "smoke": [x[COL["smoke"]]] + ([0.0] if x[COL["smoke"]] else []), "alc": [x[COL["alc"]]] + ([0.0] if x[COL["alc"]] else []),
            "bmi": [x[COL["bmi"]]] + ([24.5] if x[COL["bmi"]] > 25 else [])}
    keys = list(opts); rows, meta = [], []
    for combo in itertools.product(*[opts[k] for k in keys]):
        r = x.copy(); ch = []
        for k, v in zip(keys, combo):
            if v != x[COL[k]]: r[COL[k]] = v; ch.append(k)
        if ch: rows.append(r); meta.append((ch, combo))
    if not rows: return {"found": False, "text": "Nothing you can change in this model would lower this level."}
    p = f(np.array(rows)); scale = {"sleep": 2.0, "stress": 2.0, "smoke": 1.0, "alc": 1.0, "bmi": 5.0}; best = None
    for (ch, combo), pr in zip(meta, p):
        if pr < target:
            cost = (len(ch), sum(abs(dict(zip(keys, combo))[k] - x[COL[k]]) / scale[k] for k in ch))
            if best is None or cost < best[0]: best = (cost, ch, dict(zip(keys, combo)))
    if best is None: return {"found": False, "text": "No single realistic change in sleep, stress, smoking, alcohol or weight is enough to lower this level in the model."}
    name = {"sleep": "sleep", "stress": "stress", "smoke": "smoking", "alc": "alcohol", "bmi": "weight"}; stressn = {0.0: "low", 1.0: "moderate"}
    def part(k):
        v = best[2][k]
        return (f"sleeping {v:g} h a night (now {x[COL['sleep']]:g})" if k == "sleep" else f"{stressn[v]} stress" if k == "stress" else "no smoking" if k == "smoke" else
                "no regular alcohol" if k == "alc" else "a BMI near 24.5")
    nxt = "Typical" if tier == "higher" else "Lower attention"
    return {"found": True, "changes": [{"factor": name[k], "to": best[2][k]} for k in best[1]], "text": f"In this model, {' and '.join(part(k) for k in best[1])} would move {label} down to {nxt}."}


def explain_patient(intake, rep, zone_precision=None):
    """Explanation of the simulated outlook for one scan, or None when the outlook model is missing.  Needs rep['simulated_outlook'] to exist already."""
    import joblib, os
    out = rep.get("simulated_outlook"); path = os.path.join(R.HERE, "models", "risk_sim.joblib")
    if not out or not os.path.exists(path): return None
    M = R._loaded or joblib.load(path); d, area = R.patient_arrays(intake, rep["zone_counts"], rep.get("zone_area")); x = R.features(d, True, area)[0]; bg = background()
    rho = reliability(rep, zone_precision); tiers = {t["system"]: t["tier"] for t in out["tiers"]}; order = [t["system"] for t in out["tiers"] if t["tier"] != "lower"][:3] or [out["tiers"][0]["system"]]
    systems = []
    for s in order:
        si = R.SYS.index(s); f = lambda X, si=si: M["models"][si].predict_proba(X)[:, 1]; phi, base, fx = shapley(f, x, bg)
        tot = sum(abs(v) for v in phi.values()) or 1.0; trusted = dict(phi)
        if rho is not None: trusted["face_scan"] = phi["face_scan"] * rho
        tt = sum(abs(v) for v in trusted.values()) or 1.0; valid = sum(abs(v) for g, v in phi.items() if EVIDENCE[g] == "established") / tot
        pushes = sorted(({"group": g, "label": LABEL[g], "evidence": EVIDENCE[g], "push_pct": round(100 * phi[g] / tot), "trusted_push_pct": round(100 * trusted[g] / tt)} for g in GROUPS), key=lambda p: -abs(p["trusted_push_pct"]))
        systems.append({"system": s, "label": insights.SYSTEMS[s], "tier": tiers[s], "pushes": pushes, "established_share_pct": round(100 * valid), "completeness_error": float(abs(sum(phi.values()) - (fx - base))),
                        "counterfactual": counterfactual(f, x, tiers[s], M["tier_cutoffs"][si], insights.SYSTEMS[s])})
    return {"method": "exact grouped Shapley, scan-reliability weighted, evidence graded, with counterfactual", "scan_reliability": rho, "systems": systems,
            "note": "Explains the simulated model, which was trained on synthetic data. Positive push = toward higher attention. Percentages are shares of the total push, not probabilities."}
