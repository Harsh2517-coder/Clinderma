"""Measures the new analysis and explanation methods.  python3 eval_xai.py  ->  results/xai_eval.json
 A. XAI on the simulated outlook model:  completeness (values add up), faithfulness (deleting the top group moves the prediction more than deleting a random group, and in the claimed direction),
    how often scan-reliability weighting changes the top group, how often a counterfactual exists.
 B. XAI on the REAL spot filter (67,566 candidate spots from 555 expert-labelled photos, person-grouped hold-out): same faithfulness test.  This is the only real-data check of the method.
 C. Flare watch: false alarms and detection delay on simulated Poisson series (scanner noise is Poisson-like), (a damped-trend forecast was tried and dropped: it lost to repeating the last value, MAE 4.7 vs 3.2).
All simulated parts say so; nothing here claims clinical accuracy."""
import glob, json, os, pickle

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold

import insights, risk_sim as R, skin_models as SM, spot_features as SF, xai

HERE = os.path.dirname(os.path.abspath(__file__)); rng = np.random.default_rng(0); res = {}


def faithfulness(f, X, bg, groups):
    top, rnd, agree, comp = [], [], 0, 0.0
    for x in X:
        phi, b, fx = xai.shapley(f, x, bg, groups); comp = max(comp, abs(sum(phi.values()) - (fx - b))); g = max(phi, key=lambda k: abs(phi[k]))
        eff = {k: xai.deletion_effect(f, x, bg, cols) for k, cols in groups.items()}; top.append(abs(eff[g])); rnd.append(np.mean([abs(v) for v in eff.values()])); agree += np.sign(eff[g]) == np.sign(phi[g])
    return {"n": len(X), "max_completeness_error": comp, "top_group_deletion": round(float(np.mean(top)), 4), "random_group_deletion": round(float(np.mean(rnd)), 4),
            "ratio": round(float(np.mean(top) / np.mean(rnd)), 2), "direction_agreement": round(agree / len(X), 3)}


# ---------- A. simulated outlook model
M = joblib.load(os.path.join(HERE, "models", "risk_sim.joblib")); test = R.generate(2000, R.SCENARIOS[R.PRODUCT_SCENARIO], 99); X = R.features(test, True); bg = xai.background()
prec = {z: v["precision"] for z, v in json.load(open(os.path.join(HERE, "models", "spot_filter_metrics.json")))["zones"].items()}; A = {}
for s in ("digestive", "endocrine", "stress_sleep"):
    si = R.SYS.index(s); f = lambda Z, si=si: M["models"][si].predict_proba(Z)[:, 1]; idx = rng.choice(len(X), 120, replace=False); A[s] = faithfulness(f, X[idx], bg, xai.GROUPS)
    changed = found = elig = 0; p = f(X[idx]); lo, hi = M["tier_cutoffs"][si]
    for x, pr in zip(X[idx], p):
        tier = "higher" if pr >= hi else "typical" if pr >= lo else "lower"
        phi, _, _ = xai.shapley(f, x, bg, xai.GROUPS); share = x[19:24]; rho = xai.reliability({"zone_share": dict(zip(insights.ZONES, share / max(share.sum(), 1e-9)))}, prec) or 1
        t = dict(phi); t["face_scan"] *= rho; changed += max(phi, key=lambda k: abs(phi[k])) != max(t, key=lambda k: abs(t[k]))
        if tier != "lower":
            elig += 1; c = xai.counterfactual(f, x, tier, (lo, hi), s); found += bool(c and c["found"])
    A[s]["reliability_changes_top_group_pct"] = round(100 * changed / len(idx), 1); A[s]["counterfactual_found_pct"] = round(100 * found / max(elig, 1), 1); print("A", s, A[s], flush=True)
res["A_simulated_outlook"] = A

# ---------- B. real spot filter
imgs, rows = [], []
for fn in sorted(glob.glob(os.path.join(HERE, "results", "spots_shard_*.pkl"))):
    sh = pickle.load(open(fn, "rb")); off = len(imgs); imgs += sh["images"]; rows += [{**r, "img": r["img"] + off} for r in sh["rows"]]
Xs = np.array([r["x"] for r in rows], float); y = np.array([r["label"] for r in rows]); gid = {g: i for i, g in enumerate(sorted({im["group"] for im in imgs}))}; grp = np.array([gid[imgs[r["img"]]["group"]] for r in rows])
tr, te = next(GroupKFold(5).split(Xs, y, grp)); clf = HistGradientBoostingClassifier(max_iter=250, learning_rate=0.06, max_leaf_nodes=24, l2_regularization=1.0, random_state=0).fit(Xs[tr], y[tr])
N = SF.NAMES; G = {"size_shape": ["w", "h", "aspect", "area"], "detector_score": ["score", "strength", "scale", "method"], "colour_contrast": ["L_in", "a_in", "b_in", "L_ring", "a_ring", "b_ring", "dL", "da", "db", "dE", "a_p90"],
                   "texture": ["L_std", "lap", "skin_ratio"], "position": ["x_rel", "y_rel", "edge_dist"] + [f"zone_{z}" for z in SF.ZONES], "crowding": ["neighbors"]}
G = {k: [N.index(n) for n in v] for k, v in G.items()}; assert sorted(sum(G.values(), [])) == list(range(len(N)))
fs = lambda Z: clf.predict_proba(Z)[:, 1]; sel = rng.choice(te, 150, replace=False); bgs = Xs[rng.choice(tr, 80, replace=False)]; B = faithfulness(fs, Xs[sel], bgs, G)
mean_abs = {k: 0.0 for k in G}
for x in Xs[sel][:60]:
    phi, _, _ = xai.shapley(fs, x, bgs, G)
    for k in G: mean_abs[k] += abs(phi[k]) / 60
B["mean_abs_attribution_by_group"] = {k: round(v, 4) for k, v in sorted(mean_abs.items(), key=lambda t: -t[1])}; res["B_real_spot_filter"] = B; print("B", B, flush=True)

# ---------- C. flare watch and forecast (simulated Poisson counts)
def run(mu, ramp, weeks, onset):
    m = np.ones(weeks); m[onset:] = np.minimum(1, (np.arange(weeks - onset) + 1) / 3) * (ramp - 1) + 1; return rng.poisson(mu * m)
C = {}
for mu in (6, 10, 16):
    fa_w = fa_f = n_w = 0; det = []; dl = []
    for _ in range(300):
        t = run(mu, 1.0, 40, 40)
        for k in range(5, 41):
            st = SM.flare_watch([{"total": int(v), "zones": {}} for v in t[:k]])["state"]; fa_w += st in ("early_warning", "flare"); fa_f += st == "flare"; n_w += 1
    for _ in range(300):
        t = run(mu, 1.6, 16, 10); hit = None
        for k in range(11, 17):
            st = SM.flare_watch([{"total": int(v), "zones": {}} for v in t[:k]])["state"]
            if st in ("early_warning", "flare"): hit = k - 10; break
        det.append(hit is not None); dl.append(hit) if hit else None
    C[f"mean_count_{mu}"] = {"false_alert_per_100_scan_weeks": round(100 * fa_w / n_w, 1), "false_flare_per_100_scan_weeks": round(100 * fa_f / n_w, 1), "detected_within_6_weeks_of_onset_pct": round(100 * np.mean(det), 1),
                             "median_weeks_to_alert": float(np.median(dl)) if dl else None}; print("C", mu, C[f"mean_count_{mu}"], flush=True)
res["C_flare_watch_simulated"] = C
json.dump(res, open(os.path.join(HERE, "results", "xai_eval.json"), "w"), indent=1, default=float); print("saved results/xai_eval.json")
