"""Checks on the acne cause analysis.  python3 eval_causes.py  ->  results/causes_eval.json
There are no labels for 'the real reason this person has acne', so accuracy cannot be measured.  What can be measured:
  1. Ranking stability: if every weight is changed by a random factor between 0.7 and 1.3, how often does the best-supported driver stay first?  (A ranking that flips under small weight changes
     would be an artefact of the numbers chosen.)  Run on the demo patients' latest scans.
  2. How often a clear leader exists (top score at least 0.3 above the second).
  3. Power of the within-person cycle test (simulated Poisson weekly counts, 28-day cycle): detection rate when spots really rise 40% before the period, and false-positive rate when they do not.
  4. The weather test: false positives (including the shared-time-trend trap) and power."""
import json, os, sys
from datetime import datetime, timedelta

import numpy as np

import app as A, causes

rng = np.random.default_rng(1); HERE = os.path.dirname(os.path.abspath(__file__)); res = {}
db = A.connect(); stab, clear, tops, nflag = [], 0, {}, 0
for r in db.execute("SELECT s.report_json, p.intake_json FROM scans s JOIN patients p ON p.user_id=s.patient_id JOIN users u ON u.id=s.patient_id WHERE u.email LIKE 'patient%@faceveda.local' AND s.id IN (SELECT MAX(id) FROM scans GROUP BY patient_id)"):
    c = json.loads(r[0])["causes"]; D = [d for d in c["drivers"] if d["factors"]]
    if not D: continue
    nflag += 1; base = max(D, key=lambda d: d["score"])["key"]; srt = sorted((d["score"] for d in D), reverse=True); clear += len(srt) < 2 or srt[0] - srt[1] >= 0.3; tops[base] = tops.get(base, 0) + 1; same = 0
    for _ in range(500): same += max(D, key=lambda d: sum(f["weight"] * rng.uniform(0.7, 1.3) for f in d["factors"]))["key"] == base
    stab.append(same / 500)
res["ranking_stability"] = {"patients_with_any_driver": nflag, "mean_top_driver_unchanged": round(float(np.mean(stab)), 3), "min": round(float(np.min(stab)), 3), "share_with_clear_leader": round(clear / nflag, 3), "top_driver_counts": tops,
                            "perturbation": "each factor weight x U(0.7, 1.3), 500 draws per patient"}
print("stability", res["ranking_stability"], flush=True)


def power(effect, n_scans, sims=400, mean=10):
    hit = 0; L = 28
    for _ in range(sims):
        lp = datetime(2026, 12, 1) - timedelta(days=int(rng.integers(0, L))); start = datetime(2026, 12, 1) - timedelta(weeks=n_scans); ser = []
        for k in range(n_scans):
            d = start + timedelta(weeks=k, hours=int(rng.integers(0, 24))); cd = ((d - lp).days % L)
            ser.append({"date": d.isoformat(), "total": int(rng.poisson(mean * (effect if cd >= L - 7 else 1.0)))})
        it = {"sex": "Female", "period_regularity": "regular", "last_period": lp.strftime("%Y-%m-%d"), "cycle_days": L}
        s = causes.cycle_signal(ser, it); hit += bool(s and s["state"] == "premenstrual_pattern")
    return round(hit / sims, 3)


res["cycle_test_power_simulated"] = {f"{n}_weekly_scans": {"false_positive_no_effect": power(1.0, n), "detected_when_spots_rise_40pct": power(1.4, n), "detected_when_spots_rise_80pct": power(1.8, n)} for n in (12, 24, 40)}
print("cycle test", json.dumps(res["cycle_test_power_simulated"]), flush=True)
# 4. weather test: false positives (the shared-time-trend trap) and power, simulated weekly scans
import skin_models as SM


def wpower(effect, trend, n_scans, sims=300):
    hit = 0
    for _ in range(sims):
        days = [datetime(2026, 8, 15) + timedelta(weeks=k) for k in range(n_scans)]; rh = np.array([85 - 25 * k / n_scans + rng.normal(0, 8) for k in range(n_scans)]); tt = np.array([30 - 6 * k / n_scans + rng.normal(0, 1.5) for k in range(n_scans)])
        base = (np.linspace(8, 22, n_scans) if rng.random() < .5 else np.linspace(22, 8, n_scans)) if trend else np.full(n_scans, 12.0); lam = base * np.exp(effect * (rh - rh.mean()) / rh.std())
        ser = [{"date": d.isoformat(), "total": int(rng.poisson(l)), "weather": {"rh_mean": float(r), "t_mean": float(t)}} for d, l, r, t in zip(days, lam, rh, tt)]
        hit += SM.weather_signal(ser)["state"] in ("humidity_pattern", "heat_pattern")
    return round(hit / sims, 3)


res["weather_test_simulated"] = {f"{n}_weekly_scans": {"false_positive_no_effect_no_trend": wpower(0, False, n), "false_positive_no_effect_shared_trend": wpower(0, True, n), "detected_humidity_effect_0.25_per_SD": wpower(0.25, True, n),
                                                       "detected_humidity_effect_0.5_per_SD": wpower(0.5, True, n)} for n in (14, 26, 40)}
res["weather_test_note"] = "without removing the time trend the false-positive rate on a shared trend was 35% (measured before the fix), which is why the test controls for time"
print("weather test", json.dumps(res["weather_test_simulated"]), flush=True)

json.dump(res, open(os.path.join(HERE, "results", "causes_eval.json"), "w"), indent=1); print("saved results/causes_eval.json")
