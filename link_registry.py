"""Demo database only: python3 link_registry.py
Gives every scan of every demo account (patientNN@faceveda.local) an 'acne_types' block from the hard-coded registry person that account is linked to (see app._registry_id),
scaled to that scan's own spot total.  Other accounts are untouched: they get the sex template when they scan, or on first view.  Safe to re-run; it also clears saved questionnaire answers
only if you pass --reset."""
import json, sys

import acne_types, app as A

db = A.connect(); n = 0
for r in db.execute("SELECT id FROM users WHERE email LIKE 'patient%@faceveda.local' ORDER BY id").fetchall():
    pid = r["id"]; rid = A._registry_id(db, pid); sex = (A._intake(db, pid) or {}).get("sex") or ""
    for s in db.execute("SELECT id, report_json FROM scans WHERE patient_id=?", (pid,)).fetchall():
        rep = json.loads(s["report_json"]); at = acne_types.for_scan(sex, rep, rid)
        if at: rep["acne_types"] = at
        else: rep.pop("acne_types", None)
        if "--reset" in sys.argv: rep.pop("acne_why", None)
        db.execute("UPDATE scans SET report_json=? WHERE id=?", (json.dumps(rep), s["id"])); n += 1
db.commit(); print("updated", n, "scans")
