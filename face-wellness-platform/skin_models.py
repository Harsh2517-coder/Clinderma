"""Analysis models for the skin parameters: severity, season, climate (region), sex, age, skin tone, and change over time.  Nothing here is a diagnosis.

Three pieces, each labelled with how strong its evidence is:
  severity_tier   Hayashi-style grade (Hayashi 2008, PubMed 18477223: inflammatory lesions on half the face, 0-5 mild, 6-20 moderate, 21-50 severe, >50 very severe),
                  applied to the scan's count after correcting for the scan's measured precision/recall.  Approximate: the scan counts all spot types, not only inflammatory ones.
  context_analysis  an additive log-odds-style SCORE per skin concern (knowledge-based: the weights are written down below, not learned, because no labelled dataset exists
                  for season, climate or sex).  Each weight carries an evidence grade, and the score is exactly the sum of its factors, so it can be explained without approximation.
  flare_watch     EWMA forecast residuals + one-sided CUSUM on the weekly spot counts: flags a flare early and says which zones drove it.  Needs no labels; thresholds are calibrated
                  by simulation in eval_xai.py (false-alarm rate and detection delay).
"""
import math
from datetime import datetime

import numpy as np

import insights

SEASONS = {12: "winter", 1: "winter", 2: "winter", 3: "summer", 4: "summer", 5: "summer", 6: "monsoon", 7: "monsoon", 8: "monsoon", 9: "monsoon", 10: "post_monsoon", 11: "post_monsoon"}  # India
SEASON_LABEL = {"winter": "Winter", "summer": "Summer", "monsoon": "Monsoon", "post_monsoon": "Post-monsoon"}
CLIMATES = {"hot_humid": "Hot and humid (coastal)", "hot_dry": "Hot and dry", "temperate": "Moderate or mixed", "cold": "Cold or hill region"}
SKIN_TONES = {"fair": "Fair (Fitzpatrick I-II)", "medium": "Medium or olive (III-IV)", "deep": "Brown to deep (V-VI)"}
PRECISION_RECALL = (0.341, 0.528)       # measured scan precision/recall (models/spot_filter_metrics.json); overwritten at import if the file exists
try:
    import json, os
    _m = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "spot_filter_metrics.json")))["filtered"]; PRECISION_RECALL = (_m["precision"], _m["recall"])
except Exception: pass


def season_of(when=None): return SEASONS[(when or datetime.now()).month]


def severity_tier(rep):
    """Hayashi-style grade from the scan.  half-face count = (true lesions per photo) / 2, with true = observed * precision / recall (measured scan error)."""
    n_views = max(1, len(rep.get("views") or [1])); p, r = PRECISION_RECALL; obs = rep.get("total_spots", 0) / n_views
    est = obs * p / r; half = est / 2; tier = "mild" if half <= 5 else "moderate" if half <= 20 else "severe" if half <= 50 else "very_severe"
    return {"tier": tier, "half_face_estimate": round(half, 1), "scale": "Hayashi cut-offs 5/20/50 on an estimated half-face count", "evidence": "established scale, approximate input",
            "note": "The scan counts every spot type and misses some real ones, so this is a screening grade, not a clinical grade."}


def weather_flags(rep):
    """Real conditions around the scan (only when the patient allowed the weather lookup), else None."""
    w = rep.get("weather")
    if not w: return None
    import weather as W
    hot, cold, humid, dry = w["t_mean"] >= W.HOT, w["t_mean"] <= W.COLD, w["rh_mean"] >= W.HUMID, w["rh_mean"] <= W.DRY
    return {"hot_humid": hot and humid, "cold_dry": cold and dry, "hot_dry": hot and dry, "text": f"{w['t_mean']} °C and {w['rh_mean']}% humidity over the 7 days before the scan in {w['place']}"}


def _partial_spearman(x, y, t):
    """Spearman correlation of x and y after removing each one's linear trend in time t (a partial correlation given time).  Returns (rho, p)."""
    from scipy.stats import rankdata, t as tdist
    rx, ry, rt = rankdata(x), rankdata(y), rankdata(t)
    res = lambda a: a - np.polyval(np.polyfit(rt, a, 1), rt)
    a, b = res(rx), res(ry)
    if a.std() < 1e-9 or b.std() < 1e-9: return 0.0, 1.0
    r = float(np.corrcoef(a, b)[0, 1]); df = len(x) - 3; ts = r * math.sqrt(df / max(1e-12, 1 - r * r)); return r, float(2 * tdist.sf(abs(ts), df))


def weather_signal(series):
    """Within-person test: do this person's spot counts follow the weather of the week before each scan?  Partial Spearman correlation with humidity and with temperature, controlling for time:
    weather drifts with the season and spot counts drift with treatment or age, so without removing the time trend a shared drift looks like a weather effect (35% false positives in simulation,
    near 5% after).  Each test at p<0.025 so the two together stay near 5%.  Needs 10 scans with weather.  Shows association only."""
    rows = [(s["total"], s["weather"]["rh_mean"], s["weather"]["t_mean"], datetime.fromisoformat(s["date"]).timestamp()) for s in series if s.get("weather")]
    out = {"n": len(rows), "method": "partial Spearman correlation of spot count with the previous 7 days' mean humidity and temperature, controlling for time (each at p < 0.025)"}
    if len(rows) < 10: return {**out, "state": "not_enough_scans", "message": f"Needs 10 scans with weather data (you have {len(rows)})."} if rows or series else None
    a = np.array(rows, float)
    if a[:, 0].std() == 0 or a[:, 1].std() == 0 or a[:, 2].std() == 0: return {**out, "state": "no_clear_pattern", "message": "Your spot counts or the weather did not vary enough to compare."}
    rh, p_rh = _partial_spearman(a[:, 1], a[:, 0], a[:, 3]); t, p_t = _partial_spearman(a[:, 2], a[:, 0], a[:, 3])
    out.update(rho_humidity=round(rh, 2), p_humidity=round(p_rh, 3), rho_temperature=round(t, 2), p_temperature=round(p_t, 3))
    if rh >= 0.3 and p_rh < 0.025: return {**out, "state": "humidity_pattern", "message": "Your spot counts tend to be higher after more humid weeks."}
    if t >= 0.3 and p_t < 0.025: return {**out, "state": "heat_pattern", "message": "Your spot counts tend to be higher after hotter weeks."}
    return {**out, "state": "no_clear_pattern", "message": "Your spot counts do not clearly follow the weather so far."}


def _f(name, detail, w, ev): return {"name": name, "detail": detail, "weight": w, "evidence": ev}


def context_analysis(intake, rep, when=None):
    """Per-concern score = sum of factor weights (so every number can be traced).  Levels: watch >= 1.0, mild >= 0.5, otherwise none."""
    it = intake or {}; L = it.get("lifestyle") or {}; sex = it.get("sex") or ""; age = it.get("age"); tone = it.get("skin_tone") or ""; clim = it.get("climate") or ""
    season = season_of(when); sev = rep.get("severity") or severity_tier(rep); conds = set(it.get("conditions") or []); fh = (it.get("family_history") or "").lower()
    share = rep.get("zone_share") or {}; bmi = it.get("bmi"); out = []

    f = []   # dark marks after spots (post-inflammatory hyperpigmentation): darker tones and severe acne are the established risk factors; sun exposure adds
    if tone == "medium": f.append(_f("Skin tone", "medium or olive skin (Fitzpatrick III-IV)", 0.5, "established"))
    if tone == "deep": f.append(_f("Skin tone", "brown to deep skin (Fitzpatrick V-VI): marks are more frequent and last longer", 1.0, "established"))
    if sev["tier"] == "moderate": f.append(_f("Severity", "moderate spot burden", 0.4, "established"))
    if sev["tier"] in ("severe", "very_severe"): f.append(_f("Severity", "high spot burden", 0.8, "established"))
    if season == "summer" and clim in ("hot_humid", "hot_dry", ""): f.append(_f("Season and climate", "strong summer sun", 0.3, "established (sun exposure)"))
    out.append(("dark_marks", "Dark marks after spots (post-inflammatory hyperpigmentation)", f, "established"))

    f = []   # hormone-linked acne pattern: partial modern support (adult women, jaw and chin, PCOS)
    if sex == "Female": f.append(_f("Gender", "female", 0.5, "partial"))
    if isinstance(age, (int, float)) and 18 <= age <= 45: f.append(_f("Age", "18 to 45 years", 0.3, "partial"))
    if share.get("chin", 0) >= insights.DOMINANT_SHARE: f.append(_f("Face pattern", "spots concentrated on the chin and jaw", 0.6, "partial"))
    if conds & {"endocrine", "reproductive"}: f.append(_f("Reported history", "hormonal or reproductive issue reported", 0.6, "partial"))
    if any(k in fh for k in ("diabet", "thyroid", "pcos", "pcod")): f.append(_f("Family history", "diabetes, thyroid disease or PCOS in the family", 0.3, "partial"))
    if isinstance(bmi, (int, float)) and bmi >= 25: f.append(_f("Body weight", f"BMI {bmi}", 0.2, "partial"))
    if sex == "Male": f = [x for x in f if x["name"] != "Gender"]
    out.append(("hormonal", "Hormone-linked acne pattern", f, "partial"))

    f = []   # seasonal flare: studies disagree, so the direction depends on the climate; weights are small on purpose
    wf = weather_flags(rep)
    if wf:
        if wf["hot_humid"]: f.append(_f("Local weather", f"heat and humidity: {wf['text']}", 0.8, "limited and conflicting"))
    elif clim == "hot_humid" and season in ("summer", "monsoon"): f.append(_f("Season and climate", "heat and humidity: tropical studies report acne worse in summer", 0.8, "limited and conflicting"))
    if not wf and clim == "hot_dry" and season == "winter": f.append(_f("Season and climate", "dry region: a hospital study from an arid region reported acne worse in winter", 0.5, "limited and conflicting"))
    if not wf and not clim and season in ("summer", "monsoon"): f.append(_f("Season", "warm season (climate not given, so the effect is small)", 0.3, "limited and conflicting"))
    if wf and wf["cold_dry"]: f.append(_f("Local weather", f"cold, dry air: {wf['text']} (a hospital study from an arid region reported acne worse in winter)", 0.5, "limited and conflicting"))
    if isinstance(L.get("sleep_hours"), (int, float)) and L["sleep_hours"] < 6 and f: f.append(_f("Sleep", f"only {L['sleep_hours']} hours", 0.2, "limited"))
    out.append(("seasonal_flare", "Seasonal flare watch (heat, humidity and sweat)", f, "limited and conflicting"))

    f = []   # dry-skin and eczema flares in cold, low-humidity weather (general dermatology guidance; the scan cannot see this)
    if wf:
        if wf["cold_dry"]: f.append(_f("Local weather", f"cold, dry air: {wf['text']}", 0.8, "general guidance"))
        elif wf["hot_dry"]: f.append(_f("Local weather", f"hot, dry air: {wf['text']}", 0.3, "general guidance"))
    else:
        if season == "winter": f.append(_f("Season", "winter air is drier", 0.6, "general guidance"))
        if clim == "cold": f.append(_f("Climate", "cold region", 0.5, "general guidance"))
        if clim == "hot_dry": f.append(_f("Climate", "hot and dry region", 0.3, "general guidance"))
    out.append(("dryness", "Dry-skin and eczema flare watch (not measured by the scan)", f, "general guidance"))

    res = []
    for key, label, factors, ev in out:
        s = round(sum(x["weight"] for x in factors), 2); lvl = "watch" if s >= 1.0 else "mild" if s >= 0.5 else "none"
        res.append({"key": key, "label": label, "score": s, "level": lvl, "evidence": ev, "factors": factors})
    return {"season": season, "season_label": SEASON_LABEL[season], "climate": CLIMATES.get(clim, "not given"), "skin_tone": SKIN_TONES.get(tone, "not given"), "concerns": res,
            "note": "Weights are knowledge-based and were not learned from data: no labelled dataset exists for season, climate or gender. Evidence is graded per factor."}


# ---------------------------------------------------------------- change over time
LAM, K_REF, H_ALARM, H_WARN, SIGMA_FLOOR = 0.4, 0.5, 3.5, 2.0, 0.15      # thresholds chosen from the simulated trade-off in eval_xai.py (about 6 false early alerts per 100 scan-weeks)


def _resid(y):
    """One-step-ahead EWMA forecast errors of log1p counts, and their robust scale."""
    z, r = y[0], [0.0]
    for v in y[1:]: r.append(v - z); z = LAM * v + (1 - LAM) * z
    r = np.array(r); sig = max(SIGMA_FLOOR, 1.4826 * float(np.median(np.abs(r[1:] - np.median(r[1:]))))) if len(r) > 2 else SIGMA_FLOOR
    return r, sig


def cusum(totals, k=K_REF):
    """Returns (upward S, downward S, sigma) after the last scan: one-sided CUSUM on the standardised residuals (S drifts back to 0 when counts settle)."""
    y = np.log1p(np.asarray(totals, float)); r, sig = _resid(y); su = sd = 0.0
    for v in r[1:]: su = max(0.0, su + v / sig - k); sd = max(0.0, sd - v / sig - k)
    return su, sd, sig


def flare_watch(series, h=H_ALARM, warn=H_WARN):
    """series: [{"date","total","zones"}] oldest first.  state: flare / early_warning / improving / stable / too_few_scans, and the zones whose counts rose most."""
    if len(series) < 5: return {"state": "too_few_scans", "message": f"{len(series)} scans so far; trend alerts start from 5.", "scans": len(series)}
    tot = [s["total"] for s in series]; su, sd, sig = cusum(tot)
    state = "flare" if su > h else "early_warning" if su > warn else "improving" if sd > h else "stable"
    z = [s.get("zones") or {} for s in series]; base = {k: float(np.mean([a.get(k, 0) for a in z[-6:-3]] or [0])) for k in insights.ZONES}; now = {k: float(np.mean([a.get(k, 0) for a in z[-3:]])) for k in insights.ZONES}
    rose = sorted(((k, round(now[k] - base[k], 1)) for k in insights.ZONES), key=lambda t: -t[1])
    drivers = [{"zone": k, "change": d} for k, d in rose[:2] if d > 0.5] if state in ("flare", "early_warning") else []
    msg = {"flare": "Spot counts have risen for several scans in a row. Consider a doctor review.", "early_warning": "Spot counts are starting to climb. Keep scanning weekly and watch the next result.",
           "improving": "Spot counts have been falling steadily.", "stable": "No unusual change in the recent scans."}[state]
    return {"state": state, "message": msg, "cusum_up": round(su, 2), "cusum_down": round(sd, 2), "threshold": h, "warn_at": warn, "drivers": drivers, "scans": len(series),
            "method": "EWMA residuals + one-sided CUSUM on log spot counts"}
