"""Acne lesion TYPES for a scan: comedone, papule, pustule, nodule, cyst.

The detector in scan.py finds spots and their face zone but cannot say what TYPE a spot is, and no type classifier exists yet.  Until one does, types come from hard-coded tables:
  1. REGISTRY (acne_registry.json): 85 people whose photos the team annotated by hand with 8 lesion classes (the Clinderma set; ACNE04 has a single class, 'acne', so it cannot give types).
     Each person has left / front / right counts per type.  Built by build_registry.py.  People with a missing side have that side ESTIMATED from the sides they do have (marked as such).
  2. TEMPLATE: a new person who is not in the registry gets their detected spot total split by a fixed mix chosen from their gender.  The mixes are PLACEHOLDERS written from the qualitative
     literature (adult female acne: mostly papules and pustules; males: more comedones and more nodulocystic acne), not measured.  Replace assign() with a real classifier when one exists.
Everything here is labelled 'hard-coded' in the output so it is never mistaken for a measurement."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = ["comedone", "papule", "pustule", "nodule", "cyst"]
LABEL = {"comedone": "Comedones (blackheads and whiteheads)", "papule": "Papules (red bumps)", "pustule": "Pustules (pus-filled)", "nodule": "Nodules (deep, hard lumps)", "cyst": "Cysts (deep, pus-filled)"}
SHORT = {"comedone": "comedones", "papule": "papules", "pustule": "pustules", "nodule": "nodules", "cyst": "cysts"}
CLASS_TO_TYPE = {"open_comedone": "comedone", "closed_comedone": "comedone", "macrocomedone": "comedone", "papule": "papule", "pustule": "pustule", "nodule": "nodule", "cyst": "cyst"}   # milia dropped: not acne
MIN_SHARE, MIN_COUNT = 0.20, 2            # a type is 'dominant' when it is at least 20% of the lesions and at least 2 lesions
VIEWS = ("left", "front", "right")
TEMPLATE = {                              # PLACEHOLDER mixes, see the module docstring
    "Female": {"comedone": 0.20, "papule": 0.40, "pustule": 0.28, "nodule": 0.08, "cyst": 0.04},
    "Male": {"comedone": 0.28, "papule": 0.30, "pustule": 0.20, "nodule": 0.13, "cyst": 0.09},
}
TEMPLATE[""] = {t: round((TEMPLATE["Female"][t] + TEMPLATE["Male"][t]) / 2, 3) for t in TYPES}
_REG = None


def registry():
    global _REG
    if _REG is None:
        try: _REG = json.load(open(os.path.join(HERE, "acne_registry.json")))
        except Exception: _REG = {"patients": [], "note": "registry missing"}
    return _REG


def registry_person(rid): return next((p for p in registry()["patients"] if p["id"] == rid), None)


def totals(views):
    """Sum of the per-view counts: {type: n}."""
    return {t: sum((views.get(v) or {}).get(t, 0) for v in VIEWS) for t in TYPES}


def dominant(counts):
    """Types that make up the acne: share >= 20% and count >= 2, largest first.  If none qualifies, the single largest type."""
    counts = {t: counts.get(t, 0) for t in TYPES}; n = sum(counts.values())
    if n <= 0: return []
    d = [t for t in sorted(TYPES, key=lambda t: -counts[t]) if counts[t] >= MIN_COUNT and counts[t] / n >= MIN_SHARE]
    return d or [max(TYPES, key=lambda t: counts[t])]


def profile(counts):
    """{'counts', 'total', 'shares', 'dominant' (largest first), 'set' (canonical order, the questionnaire key), 'text'} or None when there are no lesions."""
    counts = {t: counts.get(t, 0) for t in TYPES}; n = sum(counts.values())
    if n <= 0: return None
    d = dominant(counts); shares = {t: round(counts[t] / n, 3) for t in TYPES}
    if len(d) == 1: text = f"Almost all {SHORT[d[0]]} ({round(100 * shares[d[0]])}%)" if shares[d[0]] >= 0.75 else f"Mostly {SHORT[d[0]]} ({round(100 * shares[d[0]])}%)"
    else: text = "Mostly " + ", ".join(f"{SHORT[t]} ({round(100 * shares[t])}%)" for t in d[:-1]) + f" and {SHORT[d[-1]]} ({round(100 * shares[d[-1]])}%)"
    return {"counts": dict(counts), "total": n, "shares": shares, "dominant": d, "set": [t for t in TYPES if t in d], "text": text}


def split(total, mix):
    """Largest-remainder split of `total` spots by `mix` (shares) into whole numbers."""
    raw = {t: total * mix[t] for t in TYPES}; out = {t: int(raw[t]) for t in TYPES}
    for t in sorted(TYPES, key=lambda t: -(raw[t] - out[t]))[:total - sum(out.values())]: out[t] += 1
    return out


def assign(sex, total_by_view):
    """Hard-coded types for a person who is not in the registry: each view's detected spot total split by the gender template.  total_by_view: {'front': n, ...}."""
    mix = TEMPLATE.get(sex if sex in ("Female", "Male") else "")
    return {v: split(n, mix) for v, n in total_by_view.items() if n}


def scale(views, total):
    """Scale a person's registry counts (all views and types together) to `total` spots, keeping the left/front/right and type pattern (largest-remainder rounding)."""
    cells = [(v, t) for v in VIEWS for t in TYPES]; n = sum((views.get(v) or {}).get(t, 0) for v, t in cells)
    if n <= 0 or total <= 0: return {}
    raw = {c: total * (views.get(c[0]) or {}).get(c[1], 0) / n for c in cells}; out = {c: int(raw[c]) for c in cells}
    for c in sorted(cells, key=lambda c: -(raw[c] - out[c]))[:total - sum(out.values())]: out[c] += 1
    return {v: {t: out[(v, t)] for t in TYPES} for v in VIEWS}


def for_scan(sex, rep, registry_id=None):
    """The 'acne_types' block of a scan report: per-view counts, the overall profile, and where the numbers came from.
    Registry people keep their hard-coded left/front/right type pattern, scaled to this scan's detected total so the numbers agree with the spot count."""
    p = registry_person(registry_id) if registry_id else None
    if p:
        views = scale(p["views"], rep.get("total_spots", 0)); src = {"kind": "registry", "id": p["id"], "estimated_views": p.get("estimated_views", []),
                                                                       "note": "Hard-coded from this person's hand-annotated photos (no type classifier exists yet), scaled to this scan's spot count; sides marked estimated were not photographed and are inferred."}
    else:
        tv = {v: (rep.get("view_totals") or {}).get(v) for v in VIEWS}
        if not any(tv.values()): tv = {"front": rep.get("total_spots", 0)}
        mc, mix, views, by_model, by_template = rep.get("type_counts") or {}, TEMPLATE.get(sex if sex in ("Female", "Male") else ""), {}, [], []
        for v, n in tv.items():                                       # new scans: each photo's counted spots are split by the type mix the RF-DETR detector found in that photo
            if not n: continue
            c = mc.get(v) or {}; k = sum(c.get(t, 0) for t in TYPES)
            if k: views[v] = split(n, {t: c.get(t, 0) / k for t in TYPES}); by_model.append(v)
            else: views[v] = split(n, mix); by_template.append(v)      # no detector, or it found nothing in this photo: the gender template fills in
        if by_model: src = {"kind": "model", "model": "RF-DETR small, 5 classes", "photos_by_model": by_model, "photos_by_template": by_template, "sex": sex or "unknown",
                            "note": "The type mix comes from an RF-DETR acne-type detector run on each photo; the spot count and zones come from the main scan. On 70 held-out patient-style photos it named the main type correctly about 6 times in 10 (the fixed gender mix: 3 in 10)." + (f" Photos where it found nothing ({', '.join(by_template)}) use the gender template." if by_template else "")}
        else: src = {"kind": "template", "sex": sex or "unknown", "note": "Hard-coded placeholder: the detected spot count split by a fixed mix for this gender. The type detector was not available for this scan."}
    prof = profile(totals(views)) if views else None
    return {"views": views, "profile": prof, "source": src} if prof else None
