"""Builds acne_registry.json: per-person, per-view (left / front / right) lesion-type counts from the team's hand-annotated Clinderma photos.
  python3 build_registry.py <images_dir> <labels_dir> <views.json>
views.json = {image file name: 'front'|'left'|'right'} from scan.py's view detector (the same detector the platform uses).
People are grouped by the identifier in the file name (phone-number style names and the two named series); the output holds ONLY a pseudonym (P001...) and counts, never a file name or number.
Image groups that mix many unknown people (batch files with no person id) are skipped.  A person with several photos of the same side gets the rounded mean per type.
A side with no photo is ESTIMATED from the sides that exist: side counts are scaled by the average side/front ratio measured on the people who have all three sides, and marked 'estimated'."""
import collections, hashlib, json, os, re, statistics, sys

import acne_types as AT

NAMES = ["open_comedone", "closed_comedone", "papule", "pustule", "nodule", "cyst", "macrocomedone", "milia"]
SKIP_PREFIX = ("v3_batch3", "v3_batch4")                      # many different people under one name


def person_of(stem): return re.sub(r"_\d{6}$", "", stem)


def main(img_dir, lab_dir, views_json):
    views = json.load(open(views_json)); groups = collections.defaultdict(list)
    for f in sorted(os.listdir(img_dir)):
        stem = f.rsplit(".", 1)[0]
        if stem.startswith(SKIP_PREFIX) or views.get(f) not in AT.VIEWS: continue
        groups[person_of(stem)].append((stem, views[f]))
    per = {}
    for pid, imgs in groups.items():
        by = collections.defaultdict(list)
        for stem, v in imgs:
            c = collections.Counter()
            for line in open(os.path.join(lab_dir, stem + ".txt")):
                t = AT.CLASS_TO_TYPE.get(NAMES[int(line.split()[0])])
                if t: c[t] += 1
            by[v].append(c)
        per[pid] = {v: {t: round(statistics.mean(c[t] for c in cs)) for t in AT.TYPES} for v, cs in by.items()}
    per = {k: v for k, v in per.items() if sum(sum(c.values()) for c in v.values()) > 0}
    ratio = {}
    for side in ("left", "right"):
        r = [sum(v[side].values()) / sum(v["front"].values()) for v in per.values() if all(s in v for s in AT.VIEWS) and sum(v["front"].values()) > 0]
        ratio[side] = round(statistics.median(r), 2) if r else 0.6
    out = []
    for i, (key, v) in enumerate(sorted(per.items(), key=lambda kv: hashlib.sha1(kv[0].encode()).hexdigest()), 1):
        est = []; tot = lambda s: sum(v[s].values())
        for side in AT.VIEWS:
            if side in v: continue
            est.append(side); have = [s for s in AT.VIEWS if s in v]
            if side == "front": base = {t: statistics.mean(v[s][t] / ratio.get(s, 1) for s in have) for t in AT.TYPES}; k = 1
            else:
                base = {t: (v["front"][t] if "front" in v else v[have[0]][t] / ratio.get(have[0], 1)) for t in AT.TYPES}; k = ratio[side]
            v[side] = {t: round(base[t] * k) for t in AT.TYPES}
        out.append({"id": f"P{i:03d}", "views": {s: v[s] for s in AT.VIEWS}, "estimated_views": est})
    json.dump({"source": "Clinderma hand-annotated photos (8 lesion classes folded to 5 types; milia dropped)", "persons": len(out), "side_to_front_ratio_median": ratio,
               "note": "Hard-coded demo table: counts come from hand annotation; sides listed under estimated_views were not photographed and are inferred. Pseudonymous: no names, numbers or images.", "patients": out},
              open(os.path.join(AT.HERE, "acne_registry.json"), "w"), indent=0)
    print(len(out), "people;", sum(1 for p in out if not p["estimated_views"]), "with all 3 sides photographed; side/front ratio", ratio)


if __name__ == "__main__":
    main(*sys.argv[1:4])
