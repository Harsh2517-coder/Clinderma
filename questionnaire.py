"""The 'why do I have these spots?' questionnaire and the reasoning that reads its answers.

Flow: scan -> acne TYPES (acne_types.py) -> 7 or 8 questions chosen for that mix of types -> ranked contributing factors, with the evidence behind each one.
This is NOT a diagnosis and NOT a trained model: nobody has a dataset of 'the reason this person has acne'.  Every number below is a hand-set weight from the published evidence listed in REFS, and
every result shows which answers produced it.  eval_why.py measures how stable the ranking is to the weights.

Question choice (set based, so the catalogue in docs/QUESTIONNAIRE_ALL_COMBINATIONS.md is exact):
  - the types that make up the acne (>=20% of lesions) form the SET; all 31 non-empty sets of the 5 types are handled
  - 3 core questions for women (cycle position, last nights' sleep, time outdoors), 2 for men (sleep, outdoors); the rest of the 8 are the bank questions that score highest for the SET
    (sum of per-type relevance), at most 2 per topic, ties broken by bank order
  - follow-up questions appear only after a matching answer (late period -> pregnancy and PCOS signs; outdoors -> what it was like) and do not count towards the 8
Scoring: a driver's score = prior from the acne types (share-weighted) + points from your answers.  likely >= 1.5, possible >= 0.9; nothing below that is shown as a reason.
Outdoor exposure matters: the real local weather (if the patient allowed it) counts fully only if the person was outdoors more than 2 hours a day, otherwise at 40%.

Evidence searched 2026-12 (summaries only; verify each before citing in a paper) - see REFS."""
from itertools import combinations

import acne_types as AT

REFS = {
    "msd": "MSD Manual (professional), Acne Vulgaris: lesion types and the four causes (sebum, plugging, C. acnes, hormones) - https://www.msdmanuals.com/professional/dermatologic-disorders/acne-and-related-disorders/acne-vulgaris",
    "stoll": "Stoll 2001, The effect of the menstrual cycle on acne - PubMed 11712049 (44% of 400 women report premenstrual flares)",
    "premens": "Premenstrual flare trial, 32 women: papule counts rise before the period - PubMed 28251894",
    "pcos": "Diagnosis and treatment of PCOS, AAFP 2016 (Rotterdam criteria: 2 of hyperandrogenism, irregular ovulation, polycystic ovaries; acne alone is not diagnostic) - https://www.aafp.org/pubs/afp/issues/2016/0715/p106.html",
    "aepcos": "AE-PCOS Society report on adult female acne - PMC8826298",
    "dermnet": "DermNet, nodulocystic acne (more common in males, scarring, early treatment) - https://dermnetnz.org/topics/nodulocystic-acne",
    "drug": "Drug-associated acne - PubMed 20645524 (corticosteroids, anabolic steroids, lithium and others)",
    "diet": "Diet and acne: a systematic review, JAAD Int 2022 - PubMed 35373155 (high glycaemic load associated; dairy and whey possibly; mixed trials)",
    "stress": "Chiu 2003 exam stress and acne - PubMed 12873885; Singapore students - PubMed 17340019; Jeddah students - PubMed 29255370 (association, small studies, causation unclear)",
    "sleep": "Sleep and acne evidence is limited - PubMed 41236274 (sleep was only an adjustment variable in the stress studies)",
    "gut": "Acne and gastrointestinal conditions, population association (Taiwan) - https://www.hmpgloballearningnetwork.com/site/thederm/news/acne-vulgaris-associated-gastrointestinal-issues (association, cause unproven)",
    "cosmetica": "Cleveland Clinic, comedonal acne (oily products, humidity); acne cosmetica; acne mechanica PubMed 123732; StatPearls 17102 (pomade acne, friction)",
    "malassezia": "Cleveland Clinic, fungal acne: Malassezia folliculitis in heat, humidity and sweat can look like pustular acne - https://my.clevelandclinic.org/health/diseases/24341-fungal-acne",
    "picking": "Dermatologist guidance: picking can scar and spread bacteria; face-touching aggravates, does not cause (expert opinion, no trials found)",
    "season": "Seasonal studies conflict: winter worse in an arid region PubMed 12492972, summer worse in tropical self-report studies, no change in a large US study",
}

DRIVERS = {
    "hormonal": "Hormones (androgens, PCOS)", "cycle": "Your menstrual cycle", "stress": "Stress", "sleep": "Short or poor sleep", "diet": "Diet (sugary foods, dairy, whey)",
    "products": "Oily or heavy skin and hair products", "friction": "Rubbing, touching or picking", "heat": "Heat, humidity and sweat", "cold_dry": "Cold, dry air or indoor AC and heating",
    "medicine": "A medicine or supplement", "genetics": "Family tendency", "gut": "Digestive health (association only)"}
EVIDENCE = {"hormonal": "established", "cycle": "established", "stress": "modest", "sleep": "limited", "diet": "partial", "products": "established", "friction": "established (picking: expert opinion)",
            "heat": "limited and conflicting", "cold_dry": "limited and conflicting", "medicine": "established", "genetics": "established", "gut": "association only"}
REF_OF = {"hormonal": ["pcos", "aepcos", "msd"], "cycle": ["stoll", "premens"], "stress": ["stress"], "sleep": ["sleep"], "diet": ["diet"], "products": ["cosmetica"], "friction": ["cosmetica", "picking"],
          "heat": ["malassezia", "season"], "cold_dry": ["season"], "medicine": ["drug"], "genetics": ["dermnet"], "gut": ["gut"]}
CHECK = {"hormonal": "A doctor can check your periods, hair growth and, if needed, androgen levels. Acne alone does not diagnose PCOS.", "cycle": "Note your period start dates for 2 to 3 cycles and compare with your weekly scans.",
         "stress": "Track stress and spots together for a few weeks.", "sleep": "Keep a regular 7 to 9 hours for 2 weeks and watch whether spots calm.", "diet": "Cut sugary drinks or whey shakes for 4 to 6 weeks and compare scans.",
         "products": "Stop oily hair products and heavy make-up near the face for 4 to 6 weeks; change one thing at a time.", "friction": "Keep helmets, masks and phones clean, and leave spots alone.",
         "heat": "Shower after sweating and wear breathable clothes; if bumps are itchy and all alike, ask a doctor about fungal folliculitis.", "cold_dry": "Use a gentle cleanser and a light moisturiser; avoid scrubbing.",
         "medicine": "Ask the doctor who prescribed it. Never stop a medicine on your own.", "genetics": "Cannot be changed, but it helps your doctor choose treatment early.",
         "gut": "If you have constipation, bloating or acidity most days, a doctor can look at that; the link to acne is only an association."}
ORGAN = {"hormonal": ("Endocrine and reproductive system", "established for PCOS and androgen excess; a doctor must test it"), "cycle": ("Reproductive system (menstrual cycle)", "established"),
         "gut": ("Digestive system", "association only, not proven to cause acne"), "stress": ("Stress and sleep (nervous system)", "modest"), "sleep": ("Stress and sleep (nervous system)", "limited")}

# how much each acne type points to each driver BEFORE any answer (knowledge-based priors, not learned)
PRIOR = {"comedone": {"products": .6, "friction": .4, "heat": .4, "cold_dry": .3, "hormonal": .2, "diet": .2, "genetics": .2},
         "papule": {"cycle": .6, "hormonal": .5, "stress": .4, "diet": .3, "genetics": .3, "heat": .2, "products": .2, "friction": .2},
         "pustule": {"heat": .5, "friction": .4, "hormonal": .3, "cycle": .3, "stress": .3, "products": .3, "diet": .2},
         "nodule": {"hormonal": .7, "genetics": .6, "medicine": .4, "diet": .3, "stress": .3, "gut": .2, "cycle": .2},
         "cyst": {"hormonal": .8, "genetics": .7, "medicine": .5, "stress": .3, "diet": .3, "gut": .2}}
PRIOR_WHY = {"comedone": "closed and open comedones are the clogged-pore stage: oily products, rubbing and humid air are the usual push", "papule": "papules are the lesion that rises most in the week before a period, and hormones drive them",
             "pustule": "pustules go with sweat, rubbing and heat; they can also be a look-alike of fungal folliculitis", "nodule": "deep nodules go with hormones, family tendency and some medicines",
             "cyst": "cysts are the deepest form: hormones, family tendency and some medicines are the main drivers"}
LIKELY, POSSIBLE = 1.5, 0.9


def O(v, l, e=None, f=()): return {"v": v, "l": l, "e": e or {}, "f": tuple(f)}


YN = lambda e=None, f=(): [O("yes", "Yes", e, f), O("no", "No"), O("unsure", "Not sure")]
W = lambda c=0, p=0, u=0, n=0, y=0: {"comedone": c, "papule": p, "pustule": u, "nodule": n, "cyst": y}

# kind: one = pick one, many = pick any.  core = always asked.  ask_if = follow-up, shown only after a matching answer (not part of the 8).  sex: 'F' = women only.
BANK = [
    dict(id="cycle", domain="cycle", core=True, sex="F", kind="one", text="Where are you in your menstrual cycle right now?", opts=[
        O("now", "My period is going on right now", {"cycle": .8}), O("before", "My period is due within the next 7 days", {"cycle": 1.0}), O("after", "My period ended in the last 7 days", {"cycle": .1}),
        O("mid", "Neither: I am between periods"), O("late", "My period is late by more than a week", {"hormonal": .6, "cycle": .2}, ["late"]), O("irregular", "My periods are usually irregular", {"hormonal": .9}, ["irregular"]),
        O("none", "I do not get periods (pregnancy, menopause, contraception or another reason)")],
         why="Spots rise in the week before a period in many women (44% to 65% report it), mostly as papules. Late or irregular periods point to hormones.", ref=["stoll", "premens", "pcos"]),
    dict(id="preg", domain="cycle", ask_if=("cycle", ["late"]), kind="one", text="Could you be pregnant?", opts=[O("yes", "Yes", {"hormonal": .3}, ["pregnancy"]), O("no", "No"), O("unsure", "Not sure", {"hormonal": .3}, ["pregnancy"])],
         why="A late period has several causes, pregnancy among them, and pregnancy changes hormones and which acne medicines are safe.", ref=["pcos"]),
    dict(id="hair", domain="hormonal", ask_if=("cycle", ["late", "irregular"]), kind="one", text="Have you noticed new hair on your chin, upper lip or chest, thinning hair on your scalp, or weight gain you cannot explain?",
         opts=[O("yes", "Yes", {"hormonal": 1.0}, ["pcos"]), O("no", "No"), O("unsure", "Not sure")], why="Irregular periods with acne and excess hair are two of the three Rotterdam signs of PCOS; a doctor must confirm.", ref=["pcos", "aepcos"]),
    dict(id="sleep", domain="sleep", core=True, kind="one", text="On average, how many hours did you sleep per night over the last 2 to 3 nights?", opts=[
        O("lt5", "Less than 5 hours", {"sleep": .8}), O("5_6", "5 to 6 hours", {"sleep": .5}), O("6_7", "6 to 7 hours", {"sleep": .1}), O("7_9", "7 to 9 hours"), O("gt9", "More than 9 hours")],
         why="Short sleep and stress rise together and both are linked with worse acne in small studies.", ref=["sleep", "stress"]),
    dict(id="out", domain="climate", core=True, kind="one", text="In the last 3 days, were you outdoors for more than 2 hours a day?", opts=[O("yes", "Yes, outdoors a lot"), O("no", "No, mostly indoors")],
         why="The weather only matters if you were actually in it, so we ask before counting heat, humidity or cold.", ref=["season"]),
    dict(id="out_env", domain="climate", ask_if=("out", ["yes"]), kind="many", text="What was it like where you were? (pick all that apply)", opts=[
        O("hot", "Hot", {"heat": .6}), O("humid", "Humid or sticky", {"heat": .6}), O("cold", "Cold", {"cold_dry": .5}), O("dry", "Dry or windy", {"cold_dry": .5}), O("mild", "Pleasant, nothing extreme")],
         why="Heat and humidity favour sweat and yeast and clog pores; cold dry air strips the skin. Evidence on season is mixed.", ref=["season", "malassezia"]),
    dict(id="indoor", domain="climate", ask_if=("out", ["no"]), kind="one", text="Were you mostly in an air-conditioned or heated room?", opts=[O("yes", "Yes", {"cold_dry": .4}), O("no", "No, normal room or fan")],
         why="Air conditioning and heaters dry the skin even when the weather outside is mild.", ref=["season"]),
    dict(id="travel", domain="climate", ask_if=("out", ["yes", "no"]), kind="one", text="In the last month, did you travel to or move to a place with a very different climate?", opts=[
        O("no", "No"), O("hot", "Yes, a hotter or more humid place", {"heat": .4}), O("cold", "Yes, a colder or drier place", {"cold_dry": .4})],
         why="Region and season matter through the climate you are actually living in, and a recent change in it can unsettle skin; the evidence is limited.", ref=["season"]),
    # ---- type-specific bank; w = relevance to comedone, papule, pustule, nodule, cyst (0 to 3)
    dict(id="products", domain="products", w=W(3, 1, 1), kind="many", text="In the last 2 weeks, did you use any of these on your face or hair?", opts=[
        O("oil", "Hair oil, pomade, gel or wax", {"products": .8}), O("makeup", "Make-up or foundation", {"products": .5}), O("cream", "A thick moisturiser or sunscreen", {"products": .4}), O("none", "None of these")],
         why="Oily products and make-up plug pores; pomade acne shows on the forehead and temples, and acne cosmetica as closed comedones where the product sits.", ref=["cosmetica"]),
    dict(id="remove", domain="products", w=W(2, 1, 1), kind="one", text="Do you go to sleep with make-up or sunscreen still on?", opts=[O("often", "Often", {"products": .5}), O("sometimes", "Sometimes", {"products": .2}), O("never", "Never")],
         why="Product left on skin overnight is more likely to plug pores.", ref=["cosmetica"]),
    dict(id="newprod", domain="products", w=W(2, 1, 2), kind="one", text="Did you start any new skin, hair or make-up product in the last 4 weeks?", opts=YN({"products": .7}),
         why="A new product that clogs pores shows up within weeks.", ref=["cosmetica"]),
    dict(id="friction", domain="friction", w=W(3, 1, 2), kind="many", text="Do you regularly wear or hold any of these for long hours?", opts=[
        O("gear", "Helmet, face mask, cap, headband, scarf or strap", {"friction": .7}), O("phone", "Phone pressed against one cheek", {"friction": .4}), O("none", "None of these")],
         why="Pressure and rubbing cause acne mechanica where the gear touches; phone acne is dermatologist-reported only.", ref=["cosmetica", "picking"]),
    dict(id="shave", domain="friction", w=W(1, 1, 3), kind="one", text="Do the spots mostly appear where you shave, wax or thread?", opts=YN({"friction": .5}, ["shaving"]),
         why="Shaving and hair removal cause ingrown-hair bumps that look like pustules.", ref=["cosmetica"]),
    dict(id="touch", domain="friction", w=W(1, 2, 3, 2, 1), kind="one", text="Do you squeeze, pick or keep touching your spots?", opts=[
        O("often", "Often", {"friction": .6}, ["picking"]), O("sometimes", "Sometimes", {"friction": .3}), O("never", "Never")],
         why="Picking does not start acne but inflames it, spreads bacteria and leaves scars.", ref=["picking"]),
    dict(id="pillow", domain="friction", w=W(1, 1, 1), kind="one", text="How often do you change your pillow cover and face towel?", opts=[O("weekly", "At least weekly"), O("monthly", "Every 2 to 4 weeks", {"friction": .2}), O("rarely", "Rarely", {"friction": .4})],
         why="Common advice, but only anecdotal evidence.", ref=["picking"]),
    dict(id="sweat", domain="heat", w=W(2, 1, 3), kind="one", text="Do you sweat a lot (exercise, hot work, packed bus) and stay in sweaty clothes or skip washing afterwards?", opts=[O("yes", "Yes, often", {"heat": .8}), O("sometimes", "Sometimes", {"heat": .4}), O("rarely", "Rarely")],
         why="Sweat, heat and humidity feed yeast and plug pores.", ref=["malassezia", "cosmetica"]),
    dict(id="itch", domain="heat", w=W(0, 1, 3), kind="one", text="Are most of the bumps small, all about the same size, and itchy?", opts=YN({"heat": .3}, ["fungal"]),
         why="Fungal (Malassezia) folliculitis looks like pustular acne but is itchy and uniform, and acne treatments often do not work on it.", ref=["malassezia"]),
    dict(id="stress", domain="stress", w=W(1, 3, 1, 1, 1), kind="one", text="How stressed have you felt in the last 2 weeks (exams, work, family, health)?", opts=[
        O("none", "Not stressed"), O("little", "A little", {"stress": .2}), O("moderate", "Moderately", {"stress": .5}), O("high", "A lot", {"stress": .8}), O("vhigh", "Extremely", {"stress": 1.0})],
         why="Acne severity tracked exam stress in student studies, but they are small and cannot prove cause.", ref=["stress"]),
    dict(id="stress_days", domain="stress", ask_if=("stress", ["moderate", "high", "vhigh"]), kind="one", text="Do your spots get worse on the more stressful days or weeks?", opts=YN({"stress": .4}),
         why="Your own pattern is stronger evidence for you than a general study.", ref=["stress"]),
    dict(id="onset", domain="hormonal", w=W(1, 3, 1, 2, 2), kind="one", text="When did your acne first start, and has it changed recently?", opts=[
        O("teen", "Started in my teens", {"genetics": .2}), O("adult", "Started after age 20", {"hormonal": .6}), O("sudden", "Got much worse in the last 3 months", {"hormonal": .5, "stress": .2, "medicine": .2})],
         why="Acne that starts or flares in adulthood, or suddenly, points to hormones, stress or a new medicine.", ref=["aepcos", "drug"]),
    dict(id="bc", domain="hormonal", sex="F", w=W(0, 3, 1, 1, 1), kind="one", text="Have you started, stopped or changed hormonal contraception (pill, implant, injection, coil) in the last 6 months?", opts=[
        O("yes", "Yes", {"hormonal": .8}), O("no", "No"), O("never", "I do not use any")], why="Starting or stopping hormones moves acne in either direction.", ref=["aepcos"]),
    dict(id="family", domain="genetics", w=W(1, 1, 1, 3, 3), kind="one", text="Did a parent or sibling have severe acne or acne scars?", opts=YN({"genetics": 1.0}),
         why="Acne is strongly heritable, and family history goes with severe, scarring acne.", ref=["dermnet", "msd"]),
    dict(id="meds", domain="medicine", w=W(1, 1, 2, 3, 3), kind="many", text="In the last 3 months, did you use any of these?", opts=[
        O("steroid", "Steroid tablets, injections or face creams", {"medicine": 1.2}), O("anabolic", "Bodybuilding or anabolic supplements", {"medicine": 1.4}),
        O("other", "Lithium, anti-epilepsy or TB medicines", {"medicine": .8}), O("none", "None of these")], why="Corticosteroids, anabolic steroids and lithium are known to cause or worsen acne.", ref=["drug"]),
    dict(id="sugar", domain="diet", w=W(1, 2, 1, 1, 1), kind="one", text="In the last 2 weeks, how often did you have sugary drinks, sweets or white-bread snacks?", opts=[
        O("rare", "Rarely"), O("some", "1 to 3 days a week", {"diet": .1}), O("most", "Most days", {"diet": .4}), O("daily", "Several times a day", {"diet": .6})],
         why="A high glycaemic load is associated with acne in reviews; trials are mixed.", ref=["diet"]),
    dict(id="dairy", domain="diet", w=W(1, 1, 1, 2, 2), kind="one", text="How often do you have milk, cheese or whey-protein shakes?", opts=[
        O("rare", "Rarely"), O("some", "A few times a week", {"diet": .1}), O("daily", "Daily", {"diet": .3}), O("whey", "Whey or protein shakes", {"diet": .6})],
         why="Dairy and especially whey are linked to acne in observational data; the effect depends on the person.", ref=["diet"]),
    dict(id="dry", domain="climate", w=W(2, 1, 1), kind="one", text="Does your skin feel tight, dry or flaky, or do you wash or scrub more than twice a day?", opts=[O("yes", "Yes", {"cold_dry": .6}), O("no", "No")],
         why="Stripping the skin irritates it and makes pores plug.", ref=["season"]),
    dict(id="gut", domain="gut", w=W(1, 1, 1, 2, 2), kind="one", text="Do you have constipation, bloating or acidity on most days?", opts=[O("yes", "Yes", {"gut": .6}), O("sometimes", "Sometimes", {"gut": .2}), O("no", "No")],
         why="Large studies find acne and digestive problems together; whether one causes the other is not proven.", ref=["gut"]),
    dict(id="pain", domain="severity", w=W(0, 0, 0, 3, 3), kind="one", text="Are some lumps deep and painful, lasting weeks or leaving dark marks or scars?", opts=YN(None, ["nodulocystic"]),
         why="Deep, scarring acne needs a doctor early: creams alone usually do not work and early treatment limits scars.", ref=["dermnet"]),
    dict(id="redflag", domain="severity", w=W(0, 0, 0, 2, 3), kind="one", text="Did a sudden, severe breakout come with fever, joint pain, tiredness or open bleeding sores?", opts=YN(None, ["urgent"]),
         why="Acne fulminans is a rare, sudden, feverish form that needs urgent medical care.", ref=["msd"]),
]
BY_ID = {q["id"]: q for q in BANK}
ALL_SETS = [list(c) for r in range(1, 6) for c in combinations(AT.TYPES, r)]          # the 31 non-empty sets of the 5 types
CORE = {"F": ["cycle", "sleep", "out"], "M": ["sleep", "out"]}
MAX_PER_DOMAIN = 2


def _public(q):
    return {"id": q["id"], "text": q["text"], "kind": q["kind"], "core": bool(q.get("core")), "followup": bool(q.get("ask_if")), "ask_if": ({"q": q["ask_if"][0], "any": q["ask_if"][1]} if q.get("ask_if") else None), "why": q["why"], "ref": [REFS[r] for r in q["ref"]],
            "options": [{"v": o["v"], "l": o["l"]} for o in q["opts"]]}


def pick(type_set, female):
    """Ids of the 7 or 8 main questions for a SET of acne types and a sex (follow-ups are added by the caller from ask_if)."""
    core = CORE["F" if female else "M"]; used = {}
    for c in core: used[BY_ID[c]["domain"]] = used.get(BY_ID[c]["domain"], 0) + 1
    cand = [q for q in BANK if "w" in q and (female or q.get("sex") != "F")]
    rank = sorted(cand, key=lambda q: (-sum(q["w"][t] for t in type_set), BANK.index(q))); chosen = []
    for q in rank:
        if len(chosen) >= 8 - len(core): break
        if used.get(q["domain"], 0) >= MAX_PER_DOMAIN or sum(q["w"][t] for t in type_set) <= 0: continue
        chosen.append(q["id"]); used[q["domain"]] = used.get(q["domain"], 0) + 1
    return core, chosen


def build(type_set, sex):
    """The full interactive questionnaire for a set of acne types: list of questions in asking order, follow-ups included.  sex: 'Female', 'Male' or '' (unknown: a sex question comes first)."""
    ts = [t for t in AT.TYPES if t in type_set]
    if not ts: raise ValueError("no acne types")
    female = sex == "Female" or sex == ""; core, chosen = pick(ts, female); order = [core[0]] + chosen + core[1:] if female else chosen + core; qs = []
    if sex not in ("Female", "Male"):
        qs.append({"id": "sex", "text": "Which describes you best? (this decides whether period questions are asked)", "kind": "one", "core": True, "followup": False, "ask_if": None, "why": "Hormone-related questions only apply to people who have periods.", "ref": [],
                   "options": [{"v": "Female", "l": "Female"}, {"v": "Male", "l": "Male"}, {"v": "Other", "l": "Other or prefer not to say"}]})
    for qid in order:
        q = _public(BY_ID[qid])
        if qid == "cycle" and sex == "": q["ask_if"] = {"q": "sex", "any": ["Female"]}
        qs.append(q)
        qs += [_public(f) for f in BANK if f.get("ask_if") and f["ask_if"][0] == qid]
    return qs


def main_count(qs): return sum(1 for q in qs if not q["followup"] and q["id"] != "sex")


TOPIC = {"climate": "climate", "cycle": "cycle", "diet": "diet", "friction": "rubbing and touching", "genetics": "family history", "gut": "digestion", "heat": "sweat and heat", "hormonal": "hormone", "medicine": "medicine", "products": "product", "severity": "severity", "sleep": "sleep", "stress": "stress"}


def summary(out, prof):
    """One or two plain sentences: the top reason, the clues (from the scan or from an answer) that gave it the most points, and the next reasons."""
    if not out: return f"Your scan found {prof['text'][0].lower() + prof['text'][1:]}, but neither the scan nor your answers point strongly to one reason; several small factors may add up."
    top = out[0]; fr = []
    for b in top["because"]:
        if b.get("frag") and b["frag"] not in fr: fr.append(b["frag"])
        if len(fr) == 2: break
    s = f"Top contributor: {top['label']}. " + ("Why: " + " and ".join(fr) + (" point" if len(fr) > 1 else " points") + " to it." if fr else "Why: the pattern in your scan.")
    return s + (" Also possible: " + ", ".join(d["label"] for d in out[1:3]) + "." if len(out) > 1 else "")


def answer_list(answers):
    """[{'q': question, 'a': the answer(s) as the patient read them}] in question-bank order, for showing back to the patient and doctor."""
    out = []
    for q in BANK:
        a = answers.get(q["id"])
        if a is None: continue
        ls = [o["l"] for v in (a if isinstance(a, list) else [a]) for o in q["opts"] if o["v"] == v]
        if ls: out.append({"q": q["text"], "a": "; ".join(ls), "l": ls})
    return out


def explain(counts, sex, answers, rep=None, jitter=None):
    """Rank the contributing factors from the acne types, the answers and (optionally) the scan's real weather.  answers: {question_id: value or [values]}.  Returns the result block.
    jitter: a numpy Generator; every weight is multiplied by U(0.7, 1.3) (used only by eval_why.py to test how stable the ranking is)."""
    m = (lambda: jitter.uniform(0.7, 1.3)) if jitter is not None else (lambda: 1.0)
    prof = AT.profile(counts)
    if not prof: return None
    female = sex == "Female" or answers.get("sex") == "Female"; sc = {d: 0.0 for d in DRIVERS}; why = {d: [] for d in DRIVERS}; flags = set()
    for t in AT.TYPES:                                                                             # 1. what the acne types point to
        for d, w in PRIOR[t].items():
            if d == "cycle" and not female: continue
            pts = prof["shares"][t] * w * m(); sc[d] += pts
            if pts >= 0.12: why[d].append({"kind": "your acne type", "text": f"{round(100 * prof['shares'][t])}% of your spots are {AT.SHORT[t]}: {PRIOR_WHY[t]}", "pts": round(pts, 2), "frag": f"your scan ({round(100 * prof['shares'][t])}% {AT.SHORT[t]})"})
    for qid, a in answers.items():                                                                 # 2. what the answers say
        q = BY_ID.get(qid)
        if not q: continue
        for v in (a if isinstance(a, list) else [a]):
            o = next((o for o in q["opts"] if o["v"] == v), None)
            if not o: continue
            flags |= set(o["f"])
            for d, pts in o["e"].items():
                if qid in ("out_env",): continue                                                   # climate is combined below
                pts *= m(); sc[d] += pts; why[d].append({"kind": "your answer", "text": f"{q['text']} {o['l']}", "pts": pts, "frag": f"your {TOPIC[q['domain']]} answer (\"{o['l']}\")"})
    expo = 1.0 if answers.get("out") == "yes" else 0.4 if answers.get("out") == "no" else 0.7      # 3. climate, scaled by actually being outside
    self_pts = {"heat": 0.0, "cold_dry": 0.0}
    for v in (answers.get("out_env") or []):
        o = next((o for o in BY_ID["out_env"]["opts"] if o["v"] == v), None)
        for d, p in (o["e"].items() if o else []): self_pts[d] = max(self_pts[d], p)
    wx = _weather(rep)
    for d in ("heat", "cold_dry"):
        w_pts = wx[d] * expo * m() if wx else 0.0; best = max(self_pts[d] * m(), w_pts)
        if best:
            sc[d] += best
            if w_pts >= self_pts[d]: why[d].append({"kind": "real weather", "text": f"{wx['text']}; you said you were {'outdoors a lot' if expo == 1 else 'mostly indoors' if expo < 0.7 else 'not sure how much outdoors'}, so it counts at {round(100 * expo)}%", "pts": round(w_pts, 2), "frag": "the real weather where you live"})
            else: why[d].append({"kind": "your answer", "text": "You were outdoors in " + ("hot or humid" if d == "heat" else "cold or dry") + " conditions", "pts": best, "frag": "you were outdoors in " + ("hot or humid" if d == "heat" else "cold or dry") + " conditions"})
    out = []
    for d, s in sorted(sc.items(), key=lambda kv: -kv[1]):
        lvl = "likely" if s >= LIKELY else "possible" if s >= POSSIBLE else "none"
        if lvl != "none": out.append({"key": d, "label": DRIVERS[d], "score": round(s, 2), "level": lvl, "evidence": EVIDENCE[d], "because": sorted(why[d], key=lambda x: -x["pts"]), "how_to_check": CHECK[d], "refs": [REFS[r] for r in REF_OF[d]]})
    organ = {}
    for dv in out:
        if dv["key"] in ORGAN: name, ev = ORGAN[dv["key"]]; organ.setdefault(name, {"system": name, "level": dv["level"], "evidence": ev, "from": []})["from"].append(dv["label"])
    if rep and rep.get("findings"):
        z = rep["findings"][0]; organ["traditional face map"] = {"system": "Traditional face map: " + z["label"], "level": "traditional", "evidence": "traditional medicine only, unvalidated", "from": [f"{z['spots']} spots in this zone"]}
    notes = []
    if "urgent" in flags: notes.append(("urgent", "A sudden severe breakout with fever, joint pain or open sores needs urgent medical care. Please see a doctor today."))
    if "pregnancy" in flags: notes.append(("doctor", "Your period is late and a pregnancy is possible or not ruled out: take a pregnancy test and tell your doctor before using any acne medicine."))
    if "pcos" in flags: notes.append(("doctor", "Irregular periods with acne and extra hair or thinning are signs a doctor should check for PCOS (acne alone is not enough to diagnose it)."))
    if "nodulocystic" in flags: notes.append(("doctor", "Deep, painful or scarring lumps are best seen by a doctor early; creams alone usually do not work and early treatment limits scars."))
    if "fungal" in flags: notes.append(("look-alike", "Small, similar, itchy bumps can be fungal folliculitis, which looks like acne but needs different treatment. Ask a doctor."))
    if "picking" in flags: notes.append(("habit", "Picking raises the risk of scars; the spots heal faster if left alone."))
    if "shaving" in flags: notes.append(("look-alike", "Bumps in the shaved or waxed area may be ingrown hairs rather than acne."))
    head = ("Best-supported contributors for you: " + ", ".join(f"{d['label']} ({d['level']})" for d in out[:3]) + ".") if out else "Your answers do not point strongly to any one reason; several small factors may add up."
    return {"headline": head, "summary": summary(out, prof), "answer_list": answer_list(answers), "profile": prof, "drivers": out, "body_systems": list(organ.values()), "notes": [{"kind": k, "text": t} for k, t in notes], "answered": sorted(answers),
            "caveat": "Acne usually has several causes at once. This ranks the factors your acne types and answers support, using weights set from published studies. It is not a diagnosis, and it has not been tested against doctors' judgments."}


def _weather(rep):
    if not rep or not rep.get("weather"): return None
    import skin_models
    f = skin_models.weather_flags(rep)
    return {"heat": 0.8 if f and f["hot_humid"] else 0.0, "cold_dry": 0.5 if f and f["cold_dry"] else 0.0, "text": f["text"]} if f else None
