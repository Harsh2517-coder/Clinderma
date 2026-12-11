"""Demo database only: python3 demo_answers.py
Fills the questionnaire for every demo account (patientNN@faceveda.local) so the 'Why my acne?' results, and the answers over the weeks, are visible straight away.
The answers are EXAMPLES, not given by a real patient: each is taken from the patient's own health form where it has one (stress, sleep hours, periods, family history, medicines, products, climate, real weather at the scan)
and filled in with seeded random choices where it has not.  The result is saved on the latest scan with demo=True, and the app shows a 'demo answers' notice.  Re-running replaces them."""
import json, random, re
from datetime import datetime, timedelta

import acne_types, app as A, causes, questionnaire as Q, skin_models

Q_KEY = {"oil": r"pomade|hair oil|oiling|\boil\b|hair gel|\bgel\b|\bwax\b|coconut", "cos": r"makeup|make-up|foundation|cosmetic|concealer|cream|sunscreen", "fr": r"helmet|mask|\bhat\b|\bcap\b|scarf|strap|headband|turban"}
db = A.connect(); done = 0
for r in db.execute("SELECT id FROM users WHERE email LIKE 'patient%@faceveda.local' ORDER BY id").fetchall():
    pid = r["id"]; rows = db.execute("SELECT id, created, report_json FROM scans WHERE patient_id=? ORDER BY id", (pid,)).fetchall()
    if not rows: continue
    last = rows[-1]; picks = [(last, 0)]                          # the latest scan and the scans about 2, 4 and 6 weeks before it: four answer sets over seven weeks
    for k, wk in enumerate((2, 4, 6), 1):
        tgt = datetime.fromisoformat(last["created"]) - timedelta(weeks=wk); c = min(rows[:-1], key=lambda x: abs(datetime.fromisoformat(x["created"]) - tgt), default=None)
        if c and abs(datetime.fromisoformat(c["created"]) - tgt).days <= 4 and all(c["id"] != x[0]["id"] for x in picks): picks.append((c, k))
    for s, k in picks:
        rng = random.Random(pid * 7919 + k); it = A._intake(db, pid) or {}; rep = json.loads(s["report_json"]); sex = it.get("sex") or ""; L = it.get("lifestyle") or {}; when = datetime.fromisoformat(s["created"])
        at = rep.get("acne_types") or acne_types.for_scan(sex, rep, A._registry_id(db, pid))
        if not at: continue
        rep["acne_types"] = at; share = at["profile"]["shares"]; notes = (it.get("skin_notes") or "").lower(); meds = (it.get("medications") or "").lower(); wf = skin_models.weather_flags(rep)
        ch = lambda *o, w=None: rng.choices(o, weights=w)[0]; A_ = {}
        if sex not in ("Female", "Male"): A_["sex"] = "Other"
        def cyc():
            reg = it.get("period_regularity")
            if reg == "irregular": return ch("irregular", "late", w=[3, 1])
            if reg == "none": return "none"
            cd = causes.cycle_day(it, when)
            if cd: d, n = cd; return "now" if d < 5 else "after" if d < 8 else "before" if d >= n - 7 else "mid"
            return ch("now", "before", "after", "mid", w=[1, 2, 1, 3])
        sl = L.get("sleep_hours"); stress = L.get("stress")
        plan = {
            "cycle": cyc, "preg": lambda: "no", "hair": lambda: "yes" if set(it.get("conditions") or []) & {"endocrine", "reproductive"} else "no",
            "sleep": lambda: ("lt5" if sl < 5 else "5_6" if sl < 6 else "6_7" if sl < 7 else "7_9" if sl <= 9 else "gt9") if isinstance(sl, (int, float)) else ch("6_7", "7_9"),
            "out": lambda: ch("yes", "no", w=[55, 45]),
            "out_env": lambda: ["hot", "humid"] if wf and wf["hot_humid"] else ["hot"] if wf and wf["hot_dry"] else ["cold", "dry"] if wf and wf["cold_dry"] else ["mild"],
            "indoor": lambda: ch("yes", "no"), "travel": lambda: ch("no", "hot", "cold", w=[90, 6, 4]),
            "products": lambda: (["oil"] if re.search(Q_KEY["oil"], notes) else []) + (["makeup"] if re.search(Q_KEY["cos"], notes) else []) or [ch("none", "cream", w=[85, 15])],
            "remove": lambda: ch("sometimes", "never", w=[1, 2]) if re.search(Q_KEY["cos"], notes) else "never",
            "newprod": lambda: ch("no", "yes", w=[80, 20]), "friction": lambda: ["gear"] if re.search(Q_KEY["fr"], notes) else [ch("none", "phone", w=[80, 20])],
            "shave": lambda: ch("no", "yes", w=[75, 25]), "touch": lambda: ch("often", "sometimes", "never", w=[20, 45, 35]), "pillow": lambda: ch("weekly", "monthly", "rarely", w=[40, 40, 20]),
            "sweat": lambda: ch("yes", "sometimes", "rarely", w=[30, 40, 30]) if it.get("climate") == "hot_humid" else ch("yes", "sometimes", "rarely", w=[10, 35, 55]), "itch": lambda: ch("no", "unsure", w=[90, 10]),
            "stress": lambda: {"High": ch("high", "vhigh", w=[4, 1]), "Moderate": "moderate", "Low": ch("none", "little")}.get(stress, "little"), "stress_days": lambda: ch("yes", "no", w=[60, 40]),
            "onset": lambda: ch("teen", "adult", "sudden", w=[40, 45, 15]) if (it.get("age") or 0) >= 22 else "teen", "bc": lambda: ch("no", "yes", "never", w=[40, 15, 45]),
            "family": lambda: "yes" if "acne" in (it.get("family_history") or "").lower() else ch("no", "unsure", w=[70, 30]),
            "meds": lambda: ["steroid"] if re.search(r"steroid|prednis|cortico|dexameth", meds) else [ch("none", "other", w=[95, 5])] if not meds.strip() else ["none"],
            "sugar": lambda: ch("rare", "some", "most", "daily", w=[15, 40, 30, 15]), "dairy": lambda: ch("rare", "some", "daily", "whey", w=[20, 40, 30, 10]),
            "dry": lambda: ch("no", "yes", w=[65, 35]), "gut": lambda: ch("no", "sometimes", "yes", w=[55, 30, 15]),
            "pain": lambda: "yes" if share["nodule"] + share["cyst"] >= 0.3 else "no", "redflag": lambda: "no",
        }
        qs = Q.build(at["profile"]["set"], sex)
        for q in qs:                                                # walk the questionnaire the way a patient would, including follow-ups only when they would be shown
            if q["id"] == "sex": continue
            if q["ask_if"]:
                a = A_.get(q["ask_if"]["q"])
                if a is None or not any(v in q["ask_if"]["any"] for v in (a if isinstance(a, list) else [a])): continue
            A_[q["id"]] = plan[q["id"]]()
        ans = A._clean_answers(A_); res = Q.explain(at["profile"]["counts"], sex, ans, rep)
        rep["acne_why"] = {**res, "answers": ans, "created": s["created"]}
        db.execute("UPDATE scans SET report_json=? WHERE id=?", (json.dumps(rep), s["id"])); done += 1
db.commit(); print("filled", done, "answer sets")
