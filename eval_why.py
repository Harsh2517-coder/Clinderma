"""Checks on the questionnaire and its reasoning.  python3 eval_why.py -> results/why_eval.json
There is no label for 'the real reason this person has acne', so accuracy cannot be measured.  What can be measured:
  1. Coverage: all 31 type sets x 2 sexes give 8 main questions (7 for an unknown sex that turns out male), and how many distinct lists there are.
  2. Face validity: hand-written cases where the textbook answer is clear (a doctor would agree) and the ranking must contain it.
  3. Behaviour on the 87 registry people with random answers: how many reasons are shown (it should not flag everything), which top reasons appear.
  4. Stability: every weight multiplied by U(0.7, 1.3); how often the top reason stays the same."""
import json, os
from collections import Counter

import numpy as np

import acne_types as AT, questionnaire as Q

rng = np.random.default_rng(3); HERE = os.path.dirname(os.path.abspath(__file__)); res = {}
sizes = Counter(); lists = {"Female": set(), "Male": set()}
for s in Q.ALL_SETS:
    for sex in lists:
        qs = Q.build(s, sex); sizes[Q.main_count(qs)] += 1; lists[sex].add(tuple(q["id"] for q in qs if not q["followup"]))
res["coverage"] = {"sets": len(Q.ALL_SETS), "main_question_counts": dict(sizes), "distinct_lists_female": len(lists["Female"]), "distinct_lists_male": len(lists["Male"]), "bank_size": len(Q.BANK)}
CASES = [  # (name, counts, sex, answers, driver that must be among the top 2)
    ("papules, period due this week", {"papule": 9, "pustule": 2, "comedone": 1}, "Female", {"cycle": "before", "sleep": "7_9", "out": "no"}, "cycle"),
    ("closed comedones, hair oil and make-up", {"comedone": 10, "papule": 2}, "Male", {"products": ["oil", "makeup"], "sleep": "7_9", "out": "no"}, "products"),
    ("nodules and cysts, family history and anabolic supplements", {"nodule": 5, "cyst": 3, "papule": 2}, "Male", {"family": "yes", "meds": ["anabolic"], "pain": "yes"}, "medicine"),
    ("adult woman, irregular periods and extra hair", {"papule": 6, "pustule": 3, "nodule": 1}, "Female", {"cycle": "irregular", "hair": "yes", "onset": "adult"}, "hormonal"),
    ("pustules, sweaty, helmet", {"pustule": 8, "comedone": 2}, "Male", {"sweat": "yes", "friction": ["gear"], "out": "yes", "out_env": ["hot", "humid"]}, "heat"),
    ("papules, high stress, poor sleep", {"papule": 7, "pustule": 2}, "Male", {"stress": "vhigh", "stress_days": "yes", "sleep": "lt5"}, "stress"),
]
ok = []
for name, c, sex, a, want in CASES:
    r = Q.explain(c, sex, a); top = [d["key"] for d in r["drivers"][:2]]; ok.append({"case": name, "expected_in_top2": want, "top2": top, "pass": want in top})
res["face_validity"] = {"cases": ok, "passed": sum(x["pass"] for x in ok), "of": len(ok)}
nflag, tops, stab, lead = [], Counter(), [], 0
for p in AT.registry()["patients"]:
    counts = AT.totals(p["views"]); sex = ["Female", "Male"][int(rng.integers(0, 2))]
    for _ in range(10):
        ans = {}
        for q in Q.BANK:
            if "w" not in q and not q.get("core") and not q.get("ask_if"): continue
            if q.get("sex") == "F" and sex != "Female": continue
            if rng.random() < 0.15: continue
            neutral = [o["v"] for o in q["opts"] if not o["e"]] or [q["opts"][0]["v"]]          # a typical person mostly gives the no-effect answer (70% of the time)
            pick = neutral if rng.random() < 0.7 else [o["v"] for o in q["opts"]]
            ans[q["id"]] = [pick[int(rng.integers(0, len(pick)))]] if q["kind"] == "many" else pick[int(rng.integers(0, len(pick)))]
        r = Q.explain(counts, sex, ans); D = r["drivers"]; nflag.append(len(D))
        if D: tops[D[0]["key"]] += 1; lead += len(D) < 2 or D[0]["score"] - D[1]["score"] >= 0.3
        if D:
            base = D[0]["key"]; stab.append(np.mean([(lambda rr: bool(rr["drivers"]) and rr["drivers"][0]["key"] == base)(Q.explain(counts, sex, ans, None, rng)) for _ in range(60)]))
res["random_answers_on_registry"] = {"runs": len(nflag), "mean_reasons_shown": round(float(np.mean(nflag)), 2), "share_with_no_reason": round(float(np.mean([n == 0 for n in nflag])), 3), "share_showing_5_or_more": round(float(np.mean([n >= 5 for n in nflag])), 3),
                                     "top_reason_counts": dict(tops.most_common()), "note": "answers are simulated (70% no-effect answers, 30% random, 15% skipped), so this shows behaviour, not accuracy"}
res["stability"] = {"mean_top_reason_unchanged": round(float(np.mean(stab)), 3), "min": round(float(np.min(stab)), 3), "share_with_clear_leader": round(lead / max(1, len(stab)), 3), "perturbation": "each weight x U(0.7, 1.3), 60 draws per run"}
print(json.dumps(res, indent=1)); json.dump(res, open(os.path.join(HERE, "results", "why_eval.json"), "w"), indent=1)
