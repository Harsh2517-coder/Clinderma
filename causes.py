"""Why might this person have visible acne?  A ranked list of CONTRIBUTING FACTORS, not a diagnosis and not a proven cause.

A photo cannot show why acne appears, and acne usually has several causes at once.  What the app can do honestly is check which known drivers are supported by the
patient's own information and scan, and rank them.  Each driver is an additive score: the sum of the listed factors (so every number can be traced), and every factor carries an
evidence grade.  The weights are written from the published evidence below, NOT learned: no dataset says why a given person has acne.  How stable the ranking is to the choice of
weights is measured in eval_causes.py.

Evidence used for the weights (searched and read as summaries, 2026-12; check before citing in a paper):
  premenstrual flare   Stoll 2001, PubMed 11712049: 44% of 400 women reported premenstrual flares; later studies 59-65% (self-reported, so imprecise)
  hormonal / PCOS      adult female acne, androgen excess, irregular periods, lower-face (jaw, chin) pattern: AE-PCOS Society report (PMC8826298), PubMed 34423850, 35069832
  medicines            drug-associated acne: PubMed 20645524 (corticosteroids, anabolic steroids, lithium and others)
  pomade, friction     StatPearls 17102: pomade acne on forehead and temples; acne mechanica from friction or pressure
  stress, sleep        small observational studies (PubMed 29255370, 17340019): associated, causation unclear; sleep evidence limited (PubMed 41236274)
  season, climate      PubMed 12492972 (winter worse, arid region) vs tropical self-report studies (summer worse) vs a large US study with no change: conflicting
  body-system link     traditional medicine only: not supported by studies
"""
import re
from datetime import datetime, timedelta

import numpy as np

import insights, skin_models

DOMINANT = insights.DOMINANT_SHARE
KEYWORDS = {"oil": r"pomade|hair oil|oiling|\boil\b|hair gel|\bgel\b|\bwax\b|coconut|serum", "friction": r"helmet|mask|\bhat\b|\bcap\b|scarf|strap|headband|turban",
            "cosmetic": r"makeup|make-up|foundation|cosmetic|concealer|cream|sunscreen", "drug": r"steroid|prednis|cortico|dexameth|lithium|testosterone|anabolic|isoniazid|phenytoin|danazol"}
CONFIRM = {"hormonal": "A doctor can check androgen levels and review your periods; guidance for adult women with acne advises this.",
           "premenstrual": "Log your period start dates for 2 to 3 cycles and compare them with your weekly scans.",
           "puberty_age": "Common at this age; a doctor can advise on treatment that suits your skin.",
           "medicine": "Ask the doctor who prescribed it. Do not stop a medicine on your own.",
           "products": "Change one thing at a time for 4 to 6 weeks and compare your weekly scans.",
           "stress_sleep": "Track sleep and stress alongside your weekly scans to see whether they move together.",
           "genetics": "Cannot be changed, but it helps your doctor choose treatment.",
           "climate": "With the weather lookup on, about 10 weekly scans are enough to test whether your spots follow the weather; without it, a year of scans is needed.",
           "body_system": "A doctor can check the related body system if you have symptoms. The face link itself is traditional, not proven."}


def _f(name, detail, w, ev): return {"name": name, "detail": detail, "weight": w, "evidence": ev}


def cycle_day(intake, when):
    """Day of the menstrual cycle on `when` for a regular cycle from the last period start, or None."""
    it = intake or {}
    if it.get("period_regularity") != "regular" or not it.get("last_period") or not it.get("cycle_days"): return None
    try: lp = datetime.strptime(it["last_period"], "%Y-%m-%d"); L = int(it["cycle_days"])
    except (ValueError, TypeError): return None
    return ((when - lp).days % L, L) if 20 <= L <= 45 else None          # python modulo also works for dates before the last period (assumes a regular cycle)


def cycle_signal(series, intake):
    """Within-person test: more spots in the week before the period than in the rest of the cycle?  One-sided Mann-Whitney on the person's own weekly scans.
    series: [{"date": iso, "total": n}].  Needs a regular cycle and enough scans in both groups; says so when it cannot tell."""
    if not intake or intake.get("sex") not in ("Female", "") or intake.get("period_regularity") != "regular": return None
    pre, rest = [], []
    for s in series:
        cd = cycle_day(intake, datetime.fromisoformat(s["date"]))
        if cd: (pre if cd[0] >= cd[1] - 7 else rest).append(s["total"])
    out = {"n_premenstrual": len(pre), "n_other": len(rest), "method": "one-sided Mann-Whitney test on your own scans, with the cycle projected from your last period"}
    if len(pre) < 3 or len(rest) < 5: return {**out, "state": "not_enough_scans", "message": f"Needs at least 3 scans in the week before a period and 5 at other times (you have {len(pre)} and {len(rest)})."}
    from scipy.stats import mannwhitneyu
    p = float(mannwhitneyu(pre, rest, alternative="greater").pvalue); ratio = float(np.median(pre) / max(np.median(rest), 1))
    state = "premenstrual_pattern" if p < 0.05 and ratio >= 1.2 else "no_clear_pattern"
    msg = {"premenstrual_pattern": "Your scans show more spots in the week before your period.", "no_clear_pattern": "Your scans do not show a clear premenstrual pattern so far."}[state]
    return {**out, "state": state, "message": msg, "median_ratio": round(ratio, 2), "p_value": round(p, 3)}


def analyse(intake, rep, when=None, series=None):
    it = intake or {}; L = it.get("lifestyle") or {}; sex = it.get("sex") or ""; age = it.get("age"); bmi = it.get("bmi"); clim = it.get("climate") or ""; when = when or datetime.now()
    conds = set(it.get("conditions") or []); fh = (it.get("family_history") or "").lower(); share = rep.get("zone_share") or {}; notes = (it.get("skin_notes") or "").lower(); meds = (it.get("medications") or "").lower()
    season = skin_models.season_of(when); D = []

    f = []                                                                                       # hormones and PCOS
    if sex == "Female" and isinstance(age, (int, float)) and age >= 20: f.append(_f("Adult woman", "adult female acne is linked to hormonal factors", 0.5, "established"))
    if share.get("chin", 0) >= DOMINANT: f.append(_f("Face pattern", "spots concentrated on the chin and jaw (the typical hormonal pattern)", 0.6, "partial"))
    if sex == "Female" and it.get("period_regularity") in ("irregular", "none"): f.append(_f("Periods", "irregular or absent periods can point to excess androgens or PCOS", 0.9, "established"))
    if conds & {"endocrine", "reproductive"}: f.append(_f("Reported history", "hormonal or reproductive issue reported", 0.7, "established"))
    if any(k in fh for k in ("diabet", "thyroid", "pcos", "pcod")): f.append(_f("Family history", "diabetes, thyroid disease or PCOS in the family", 0.3, "partial"))
    if isinstance(bmi, (int, float)) and bmi >= 25: f.append(_f("Body weight", f"BMI {bmi} (insulin resistance can raise androgens)", 0.2, "partial"))
    D.append(("hormonal", "Hormones (including PCOS)", f, "established for adult women, partial for the face pattern"))

    f = []                                                                                       # periods: premenstrual flare
    if sex == "Female":
        if it.get("premenstrual_flare") == "yes": f.append(_f("You reported", "spots get worse before your period (44% to 65% of women report this)", 1.0, "established"))
        cd = cycle_day(it, when)
        if cd and cd[0] >= cd[1] - 7: f.append(_f("Cycle timing", "this scan is in the week before your expected period", 0.4, "established"))
        sig = cycle_signal(series, it) if series else None
        if sig and sig["state"] == "premenstrual_pattern": f.append(_f("Your own scans", f"{sig['median_ratio']}x more spots in the week before your period (p={sig['p_value']})", 0.6, "your data"))
    D.append(("premenstrual", "Your menstrual cycle", f, "established"))

    f = []                                                                                       # age / puberty
    if isinstance(age, (int, float)) and age <= 24: f.append(_f("Age", "teens and early twenties: oil production and androgens are high", 0.9, "established"))
    D.append(("puberty_age", "Age (puberty and young adulthood)", f, "established"))

    f = []                                                                                       # medicines
    if re.search(KEYWORDS["drug"], meds): f.append(_f("Medicine", "a medicine you listed is on the list of drugs associated with acne", 1.2, "established"))
    D.append(("medicine", "A medicine you take", f, "established"))

    f = []                                                                                       # products and friction
    if re.search(KEYWORDS["oil"], notes): f.append(_f("Hair or skin oils", "oily hair or skin products you listed (pomade acne appears on the forehead and temples)", 0.7 + (0.3 if share.get("forehead", 0) >= DOMINANT else 0), "established"))
    if re.search(KEYWORDS["friction"], notes): f.append(_f("Friction", "helmet, mask, cap or strap rubbing the skin (acne mechanica)", 0.6, "established"))
    if re.search(KEYWORDS["cosmetic"], notes): f.append(_f("Cosmetics", "make-up or heavy creams listed", 0.4, "established"))
    D.append(("products", "Skin and hair products, or friction", f, "established"))

    f = []                                                                                       # stress and sleep
    if L.get("stress") == "High": f.append(_f("Stress", "high stress reported (studies find an association; causation unclear)", 0.6, "modest"))
    elif L.get("stress") == "Moderate": f.append(_f("Stress", "moderate stress reported", 0.2, "modest"))
    if isinstance(L.get("sleep_hours"), (int, float)) and L["sleep_hours"] < 6: f.append(_f("Sleep", f"only {L['sleep_hours']} hours a night", 0.3, "limited"))
    D.append(("stress_sleep", "Stress and sleep", f, "modest"))

    f = []                                                                                       # family
    if "acne" in fh: f.append(_f("Family history", "acne runs in your family", 0.6, "general guidance"))
    D.append(("genetics", "Family tendency", f, "general guidance"))

    f = []                                                                                       # climate, season, region (real local weather when the patient allowed the lookup)
    wf = skin_models.weather_flags(rep)
    if wf:
        if wf["hot_humid"]: f.append(_f("Local weather", f"heat and humidity: {wf['text']} (tropical studies report acne worse in heat and humidity)", 0.8, "limited and conflicting"))
        if wf["cold_dry"]: f.append(_f("Local weather", f"cold, dry air: {wf['text']} (a hospital study from an arid region reported acne worse in winter)", 0.5, "limited and conflicting"))
        ws = skin_models.weather_signal(series) if series else None
        if ws and ws["state"] in ("humidity_pattern", "heat_pattern"): f.append(_f("Your own scans", f"{ws['message']} (partial rho {ws.get('rho_humidity') if ws['state'] == 'humidity_pattern' else ws.get('rho_temperature')}, time trend removed)", 0.6, "your data"))
    elif clim == "hot_humid" and season in ("summer", "monsoon"): f.append(_f("Climate and season", "heat and humidity (tropical studies report acne worse in summer)", 0.8, "limited and conflicting"))
    if not wf and clim == "hot_dry" and season == "winter": f.append(_f("Climate and season", "dry region in winter (a hospital study from an arid region reported acne worse in winter)", 0.5, "limited and conflicting"))
    if not wf and not clim and season in ("summer", "monsoon"): f.append(_f("Season", "warm season (climate not given, so the effect is small)", 0.3, "limited and conflicting"))
    D.append(("climate", "Climate and season (region)", f, "limited and conflicting"))

    f = []                                                                                       # body-system link (traditional)
    top = (rep.get("findings") or [None])[0]
    if top:
        for s in top["system_keys"]:
            if s in conds and s not in ("endocrine", "reproductive", "stress_sleep") and len(f) < 2: f.append(_f("Face zone and reported condition", f"spots are concentrated where traditional medicine links the face to your reported {insights.SYSTEMS[s]}", 0.4, "traditional, unvalidated"))
    D.append(("body_system", "A body-system problem (traditional link)", f, "traditional, unvalidated"))

    out = []
    for key, label, factors, ev in D:
        s = round(sum(x["weight"] for x in factors), 2); lvl = "likely" if s >= 1.0 else "possible" if s >= 0.5 else "none"
        out.append({"key": key, "label": label, "score": s, "level": lvl, "evidence": ev, "factors": factors, "how_to_check": CONFIRM[key]})
    out.sort(key=lambda d: -d["score"]); flagged = [d for d in out if d["level"] != "none"]
    head = ("Best-supported contributors for you: " + ", ".join(f"{d['label']} ({d['level']})" for d in flagged[:3]) + ".") if flagged else "The information given is not enough to point to a reason."
    return {"headline": head, "drivers": out, "when": when.isoformat(timespec="seconds"),
            "not_assessed": ["diet quality (high-sugar or dairy-heavy diets)", "skin-care routine and sunscreen", "hair growth or other signs of excess androgens (a doctor checks these)", "bacteria and oil production (need a clinical exam)"],
            "caveat": "A photo cannot show why acne appears, and acne usually has several causes at once. This ranks which known drivers your information supports. It is not a diagnosis."}
