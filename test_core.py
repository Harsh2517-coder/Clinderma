"""Core rules of the platform. Run: python3 -m pytest -q test_core.py   (uses a throw-away database)"""
import json, os, tempfile
os.environ["WELLNESS_DB"] = os.path.join(tempfile.mkdtemp(), "t.db"); os.environ["WELLNESS_DEV"] = "1"; os.environ.pop("SMTP_HOST", None)
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import app as A
import insights

PW = "test-password-1"


def client(): return TestClient(A.app)


def login(email, pw=PW):
    c = client(); r = c.post("/api/login", json={"email": email, "password": pw}); assert r.status_code == 200, r.text; return c


@pytest.fixture(scope="module")
def world():
    db = A.connect()
    def user(role, name, email):
        return db.execute("INSERT INTO users(role,name,email,pw_hash,created) VALUES(?,?,?,?,'now')", (role, name, email, A.hash_pw(PW))).lastrowid
    admin = user("admin", "Admin", "admin@t.io")
    d1, d2 = user("doctor", "Dr One", "d1@t.io"), user("doctor", "Dr Two", "d2@t.io")
    for d in (d1, d2):
        db.execute("INSERT INTO doctors(user_id, specialization, focus) VALUES(?,?,?)", (d, "Ayurveda", '["digestive"]' if d == d1 else '["endocrine"]'))
        for wd in range(7): db.execute("INSERT INTO availability(doctor_id,weekday,start,end,slot_minutes) VALUES(?,?,?,?,?)", (d, wd, "00:00", "23:00", 60))
    db.commit(); db.close()
    return {"d1": d1, "d2": d2}


def new_patient(name, email):
    c = client(); assert c.post("/api/register", json={"name": name, "email": email, "password": PW}).status_code == 200; return c


def pick(c, did, zones=None):
    """first scan, then choose a doctor (the order the platform enforces)"""
    assert c.post("/api/patient/scan-result", json={"zone_counts": zones or {"forehead": 6, "chin": 1}}).status_code == 200
    r = c.post("/api/patient/doctor", json={"doctor_id": did}); assert r.status_code == 200, r.text


def first_slot(c):
    s = c.get("/api/slots").json(); day = sorted(s)[0]; return f"{day} {s[day][0]}"


def test_auth_and_roles(world):
    assert client().get("/api/me").status_code == 401
    assert client().post("/api/login", json={"email": "admin@t.io", "password": "wrong"}).status_code == 401
    p = new_patient("Pat", "pat@t.io")
    assert p.get("/api/me").json()["onboarding"] == {"needs_intake": True, "needs_scan": True, "needs_doctor": True, "doctor_id": None}
    assert p.get("/api/admin/doctors").status_code == 403 and p.get("/api/doctor/summary").status_code == 403
    assert login("d1@t.io").get("/api/admin/stats").status_code == 403
    assert login("admin@t.io").get("/api/admin/stats").status_code == 200
    assert client().post("/api/register", json={"name": "x", "email": "pat@t.io", "password": PW}).status_code == 409
    assert client().post("/api/register", json={"name": "x", "email": "short@t.io", "password": "short"}).status_code == 422


def test_onboarding_order_scan_before_doctor_and_intake(world):
    p = new_patient("Ona", "ona@t.io")
    assert p.get("/api/me").json()["onboarding"] == {"needs_intake": True, "needs_scan": True, "needs_doctor": True, "doctor_id": None}
    assert p.post("/api/patient/doctor", json={"doctor_id": world["d1"]}).status_code == 409          # scan first
    assert p.get("/api/patient/recommended-doctors").status_code == 409 and p.get("/api/slots").status_code == 409
    r = p.put("/api/patient/intake", json={"height_cm": 170, "weight_kg": 72.25, "conditions": ["digestive"]}); assert r.status_code == 200 and r.json()["bmi"] == 25.0
    assert p.put("/api/patient/intake", json={"conditions": ["not-a-system"]}).status_code == 422
    p.post("/api/patient/scan-result", json={"zone_counts": {"forehead": 9, "chin": 1}})
    rec = p.get("/api/patient/recommended-doctors").json()
    assert rec[0]["id"] == world["d1"] and rec[0]["recommended"] and rec[0]["why"] and rec[1]["score"] == 0       # digestive doctor first for a forehead scan + digestive history
    assert p.post("/api/patient/doctor", json={"doctor_id": 9999}).status_code == 404
    assert p.post("/api/patient/doctor", json={"doctor_id": world["d1"]}).status_code == 200
    assert p.post("/api/patient/doctor", json={"doctor_id": world["d2"]}).status_code == 409          # later changes go through switch-doctor
    assert p.get("/api/me").json()["onboarding"] == {"needs_intake": False, "needs_scan": False, "needs_doctor": False, "doctor_id": world["d1"]}


def test_switch_doctor_keeps_history_visible_to_both(world):
    p = new_patient("Swi", "swi@t.io"); pick(p, world["d1"]); pid = p.get("/api/me").json()["id"]
    slot = first_slot(p); old = p.post("/api/appointments", json={"start": slot, "reason": "forehead"}).json()["id"]
    d1, d2 = login("d1@t.io"), login("d2@t.io")
    assert d1.post(f"/api/doctor/appointments/{old}/note", json={"summary": "Digestive advice given."}).status_code == 200
    upcoming = p.post("/api/appointments", json={"start": [f"{d} {t[1]}" for d, t in sorted(p.get("/api/slots").json().items())][0]}).json()["id"]
    assert p.post("/api/patient/switch-doctor", json={"doctor_id": world["d1"]}).status_code == 409        # same doctor
    assert p.post("/api/patient/switch-doctor", json={"doctor_id": world["d2"], "reason": "new hormonal concern"}).status_code == 200
    assert upcoming not in [a["id"] for a in p.get("/api/patient/appointments").json() if a["status"] == "booked"]   # old doctor's upcoming booking cancelled
    new = d2.get(f"/api/doctor/patients/{pid}").json()                                                     # new doctor sees the old doctor's note
    assert new["is_current_doctor"] and any(a["note"] == "Digestive advice given." for a in new["appointments"]) and len(new["assignments"]) == 2
    prev = d1.get(f"/api/doctor/patients/{pid}").json()                                                    # previous doctor can still read, but is no longer current
    assert not prev["is_current_doctor"] and prev["scans"] and prev["appointments"]
    assert pid in [x["id"] for x in d1.get("/api/doctor/summary").json()["former_patients"]] and pid not in [x["id"] for x in d1.get("/api/doctor/summary").json()["patients"]]
    assert d1.post(f"/api/doctor/appointments/{old}/note", json={"summary": "late edit"}).status_code == 200  # own past appointment note stays editable by its author
    s = p.get("/api/slots").json(); day = sorted(s)[0]                                                          # the patient already holds the first hour; take another
    assert p.post("/api/appointments", json={"start": f"{day} {s[day][-1]}"}).status_code == 200                    # bookings now go to the new doctor
    assert [h["doctor"] for h in p.get("/api/patient/doctors-history").json()] == ["Dr Two", "Dr One"]
    stranger = login("d2@t.io"); other = new_patient("Zed", "zed@t.io"); pick(other, world["d1"])
    assert stranger.get(f"/api/doctor/patients/{other.get('/api/me').json()['id']}").status_code == 404          # no link, no access
    a = login("admin@t.io").get(f"/api/admin/patients/{pid}").json(); assert len(a["assignments"]) == 2 and a["current_doctor_id"] == world["d2"]


def test_booking_blocks_double_booking_and_frees_on_cancel(world):
    a, b = new_patient("A", "a@t.io"), new_patient("B", "b@t.io")
    for c in (a, b): pick(c, world["d1"])
    slot = first_slot(a); day, hhmm = slot.split()
    r = a.post("/api/appointments", json={"start": slot, "reason": "acne"}); assert r.status_code == 200
    assert hhmm not in b.get("/api/slots").json().get(day, [])                      # hidden from the next patient
    assert b.post("/api/appointments", json={"start": slot}).status_code == 409     # and refused if forced
    assert a.post("/api/appointments", json={"start": slot}).status_code == 409
    assert a.delete(f"/api/appointments/{r.json()['id']}").status_code == 200
    assert b.post("/api/appointments", json={"start": slot}).status_code == 200      # cancelled slot is free again


def test_cannot_book_outside_template_or_in_past(world):
    p = new_patient("C", "c@t.io"); pick(p, world["d2"])
    assert p.post("/api/appointments", json={"start": "2020-01-06 10:00"}).status_code == 409                     # past
    tomorrow = datetime.now() + timedelta(days=1)
    assert p.post("/api/appointments", json={"start": tomorrow.strftime("%Y-%m-%d") + " 23:30"}).status_code == 409   # outside 00:00-23:00 chart
    assert p.post("/api/appointments", json={"start": "garbage"}).status_code == 422


def test_weekday_only_chart(world):
    d = login("d2@t.io"); assert d.put("/api/doctor/availability", json=[{"weekday": wd, "start": "09:00", "end": "12:00", "slot_minutes": 30} for wd in range(5)]).status_code == 200
    p = new_patient("W", "w@t.io"); pick(p, world["d2"]); s = p.get("/api/slots?days=21").json()
    assert s and all(datetime.strptime(day, "%Y-%m-%d").weekday() < 5 for day in s)                                # no weekend slots
    assert all(t in ("09:00", "09:30", "10:00", "10:30", "11:00", "11:30") for ts in s.values() for t in ts)       # 30-min slots inside the hours
    assert d.put("/api/doctor/availability", json=[{"weekday": 9, "start": "09:00", "end": "12:00"}]).status_code == 422
    assert d.put("/api/doctor/availability", json=[{"weekday": 1, "start": "12:00", "end": "09:00"}]).status_code == 422


def test_doctor_sees_only_own_patients_and_notes_reach_patient(world):
    p = new_patient("N", "n@t.io"); pick(p, world["d1"]); slot = first_slot(p)
    aid = p.post("/api/appointments", json={"start": slot, "reason": "forehead spots"}).json()["id"]
    d1, d2 = login("d1@t.io"), login("d2@t.io"); pid = p.get("/api/me").json()["id"]
    s = d1.get("/api/doctor/summary").json(); assert any(x["id"] == pid for x in s["patients"]) and any(a["id"] == aid for a in s["upcoming"])
    assert not any(x["id"] == pid for x in d2.get("/api/doctor/summary").json()["patients"])
    assert d2.get(f"/api/doctor/patients/{pid}").status_code == 404                                                  # another doctor's patient
    assert d2.post(f"/api/doctor/appointments/{aid}/note", json={"summary": "x"}).status_code == 404
    assert d1.post(f"/api/doctor/appointments/{aid}/note", json={"summary": "Advised diet change; review in 2 weeks."}).status_code == 200
    mine = [a for a in p.get("/api/patient/appointments").json() if a["id"] == aid][0]
    assert mine["note"].startswith("Advised") and mine["status"] == "completed"                                       # patient sees the doctor's note
    assert any(a["id"] == aid for a in d1.get("/api/doctor/summary").json()["previous"])


def test_admin_sees_everything(world):
    ad = login("admin@t.io"); docs = ad.get("/api/admin/doctors").json(); assert {d["id"] for d in docs} >= {world["d1"], world["d2"]}
    assert len(ad.get(f"/api/admin/doctors/{world['d1']}/patients").json()) >= 1
    cal = ad.get("/api/admin/calendar", params={"start": "2000-01-01 00:00", "end": "2100-01-01 00:00"}).json(); assert cal and {"doctor", "patient"} <= set(cal[0])
    assert ad.post("/api/admin/doctors", json={"name": "Dr New", "email": "new@t.io", "password": PW, "specialization": "TCM"}).status_code == 200
    assert login("new@t.io").get("/api/doctor/availability").json()                                                  # default weekday chart created


def test_scan_insights_combine_zones_with_history(world):
    p = new_patient("S", "s@t.io"); pick(p, world["d1"])
    fit = p.post("/api/patient/scan-result", json={"zone_counts": {"forehead": 9, "chin": 1}}).json()
    assert fit["findings"][0]["zone"] == "forehead" and not fit["findings"][0]["matches_reported_conditions"] and "did not report" in fit["findings"][0]["personal_note"]
    p.put("/api/patient/intake", json={"conditions": ["digestive"]})
    sick = p.post("/api/patient/scan-result", json={"zone_counts": {"forehead": 9, "chin": 1}}).json()
    f = sick["findings"][0]; assert f["matches_reported_conditions"] and "already told us" in f["personal_note"] and sick["suggest_appointment"]
    assert f["evidence"] == "traditional" and "not a medical diagnosis" in sick["disclaimer"]
    assert insights.analyse_zones({"nose": 1})["findings"] == []                                                       # too few spots: no pattern
    assert p.post("/api/patient/scan-result", json={"zone_counts": {"elbow": 3}}).status_code == 422
    assert len(p.get("/api/patient/scans").json()) == 3                                                  # pick() scan + 2 above


def _img_b64():
    import base64, cv2, numpy as np
    return base64.b64encode(cv2.imencode(".jpg", np.full((60, 60, 3), 128, np.uint8))[1].tobytes()).decode()


def _fake_scan(img, side=None):
    import numpy as np
    return {"status": "ok", "zone_counts": {"forehead": 8, "left_cheek": 2, "right_cheek": 2, "nose": 1, "chin": 1}, "zone_area": {z: 100000 for z in insights.ZONES}, "total_spots": 14, "preview": np.zeros((50, 50, 3), np.uint8)}


def test_scan_endpoint_validation_and_no_face(world):
    import base64
    p = new_patient("Scn", "scn@t.io"); img = _img_b64()
    assert p.post("/api/patient/scan", json={}).status_code == 422                                   # front photo required
    assert p.post("/api/patient/scan", json={"front": base64.b64encode(b"not an image").decode()}).status_code == 422
    r = p.post("/api/patient/scan", json={"front": img, "left": img, "right": img}); assert r.status_code == 422 and "front photo" in r.json()["detail"]   # blank image: no face found
    assert p.get("/api/patient/scans").json() == []                                                      # failed scans store nothing


def test_first_scan_needs_three_angles_later_scans_do_not(world, monkeypatch):
    import scan as scan_mod
    monkeypatch.setattr(scan_mod, "scan_image", _fake_scan); p = new_patient("Ang", "ang@t.io"); img = _img_b64()
    for views in ({"front": img}, {"front": img, "left": img}, {"front": img, "right": img}):
        r = p.post("/api/patient/scan", json=views); assert r.status_code == 422 and "all three angles" in r.json()["detail"]
    r = p.post("/api/patient/scan", json={"front": img, "left": img, "right": img}); assert r.status_code == 200 and r.json()["report"]["views"] == ["front", "left", "right"]
    assert "accuracy" in r.json()["report"] and r.json()["report"]["accuracy"]["photos"] > 100                 # measured accuracy travels with every result
    assert all(f["reliability"] is not None for f in r.json()["report"]["findings"])
    assert p.post("/api/patient/scan", json={"front": img}).status_code == 200                            # a later quick scan may be front only
    assert len(p.get("/api/patient/scans").json()) == 2


def test_raw_counts_endpoint_is_off_outside_dev_mode(world, monkeypatch):
    monkeypatch.setattr(A, "DEV", False); p = new_patient("Dev", "dev@t.io")
    assert p.post("/api/patient/scan-result", json={"zone_counts": {"forehead": 9}}).status_code == 404       # patients cannot inject fake counts


def _add_scan(pid, days_ago, total):
    db = A.connect(); rep = insights.analyse_zones({"forehead": total, "chin": 1}); rep["total_spots"] = total + 1
    db.execute("INSERT INTO scans(patient_id, created, report_json) VALUES(?,?,?)", (pid, (datetime.now() - timedelta(days=days_ago)).isoformat(timespec="seconds"), __import__("json").dumps(rep))); db.commit(); db.close()


def test_progress_trend_and_weekly_due_status(world):
    p = new_patient("Prg", "prg@t.io"); pick(p, world["d1"]); pid = p.get("/api/me").json()["id"]
    db = A.connect(); db.execute("DELETE FROM scans WHERE patient_id=?", (pid,)); db.commit(); db.close()
    assert p.get("/api/patient/progress").json()["status"] == "no_scan"
    _add_scan(pid, 22, 30); _add_scan(pid, 15, 24); _add_scan(pid, 9, 20)
    pr = p.get("/api/patient/progress").json()
    assert pr["n"] == 3 and pr["due"] and pr["status"] == "due" and pr["days_since"] == 9 and pr["change_vs_first_pct"] < 0 and [s["total"] for s in pr["series"]] == [31, 25, 21]
    assert p.get("/api/me").json()["scan_status"]["due"] is True                                                   # shown as a banner after login
    p.post("/api/patient/scan-result", json={"zone_counts": {"forehead": 5}}); assert p.get("/api/patient/progress").json()["due"] is False
    assert login("d1@t.io").get(f"/api/doctor/patients/{pid}").json()["progress"]["n"] == 4                         # the doctor sees the same trend


def test_reminders_once_per_week_respect_opt_out_and_retry_failures(world, monkeypatch):
    import mailer, reminders
    p = new_patient("Rem", "rem@t.io"); pick(p, world["d1"]); pid = p.get("/api/me").json()["id"]
    db = A.connect(); db.execute("DELETE FROM scans WHERE patient_id=?", (pid,)); db.commit(); db.close()
    _add_scan(pid, 9, 10); slot = first_slot(p); p.post("/api/appointments", json={"start": slot})
    db = A.connect(); now = datetime.strptime(slot, "%Y-%m-%d %H:%M") - timedelta(hours=5)                            # 5 hours before the appointment
    out = reminders.run_reminders(db, now); kinds = sorted(k for k, to, st in out if to == "rem@t.io"); assert kinds == ["appt_reminder", "scan_reminder"] and all(st == "dry_run" for _, _, st in out)
    assert all(st == "duplicate" for k, to, st in reminders.run_reminders(db, now) if to == "rem@t.io")               # never repeated
    log = db.execute("SELECT subject, body FROM email_log WHERE to_addr='rem@t.io'").fetchall(); assert len(log) >= 2 and not any("forehead" in (r["body"] or "") for r in log)   # no health findings in emails
    p.put("/api/patient/reminders", json={"enabled": False}); nxt = now + timedelta(days=8)
    assert [x for x in reminders.run_reminders(db, nxt) if x[1] == "rem@t.io"] == []                                  # opted out: nothing sent
    p.put("/api/patient/reminders", json={"enabled": True})
    class Broken:                                                                                                    # SMTP server that fails: logged as failed, then retried next run
        def __init__(self, *a, **k): raise OSError("smtp down")
    monkeypatch.setenv("SMTP_HOST", "smtp.invalid"); monkeypatch.setenv("SMTP_USER", "x"); monkeypatch.setenv("SMTP_PASSWORD", "y"); monkeypatch.setattr(mailer.smtplib, "SMTP", Broken)
    st = [x[2] for x in reminders.run_reminders(db, nxt) if x[1] == "rem@t.io"]; assert st and set(st) == {"failed"}
    sent = []
    class Good:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): pass
        def login(self, u, p): pass
        def send_message(self, m): sent.append((m["To"], m["Subject"]))
    monkeypatch.setattr(mailer.smtplib, "SMTP", Good); st2 = [x[2] for x in reminders.run_reminders(db, nxt) if x[1] == "rem@t.io"]
    assert set(st2) == {"sent"} and any(to == "rem@t.io" for to, _ in sent); db.close()


def test_booking_logs_a_confirmation_email_and_admin_can_see_it(world):
    p = new_patient("Cnf", "cnf@t.io"); pick(p, world["d1"]); p.post("/api/appointments", json={"start": first_slot(p)})
    rows = login("admin@t.io").get("/api/admin/emails").json()["rows"]; assert any(r["to_addr"] == "cnf@t.io" and r["kind"] == "appt_confirm" for r in rows)
    assert p.get("/api/admin/emails").status_code == 403


def test_even_spread_gives_no_regional_finding_instead_of_crashing():
    r = insights.analyse_zones({"forehead": 6, "left_cheek": 6, "right_cheek": 6, "nose": 6, "chin": 6}, None, {z: 100000 for z in insights.ZONES})
    assert r["findings"] == [] and "evenly" in r["summary"] and r["suggest_appointment"] is False
    r2 = insights.analyse_zones({"forehead": 6, "left_cheek": 6, "right_cheek": 6, "nose": 6, "chin": 6})            # same without area weighting
    assert r2["findings"] == []


def test_generalist_ranks_between_matching_and_non_matching_specialists():
    docs = [{"id": 1, "name": "Digestive", "specialization": "", "focus": ["digestive"]}, {"id": 2, "name": "Hormonal", "specialization": "", "focus": ["endocrine"]}, {"id": 3, "name": "General", "specialization": "", "focus": []}]
    rep = insights.analyse_zones({"forehead": 9, "chin": 1})
    r = insights.recommend_doctors(docs, rep, None)
    assert [d["name"] for d in r] == ["Digestive", "General", "Hormonal"] and r[0]["recommended"] and r[1]["recommended"] and not r[2]["recommended"]


def test_outlook_lists_conditions_with_evidence_tiers_and_personal_risk_factors():
    it = {"conditions": ["digestive"], "bmi": 27.1, "family_history": "Father has diabetes", "lifestyle": {"stress": "High", "sleep_hours": 5}}
    r = insights.analyse_zones({"forehead": 9, "chin": 8, "nose": 1}, it); f = {x["zone"]: x for x in r["findings"]}
    fo = f["forehead"]["outlook"][0]; assert fo["already_reported"] and fo["evidence"] == "traditional" and "high stress level" in fo["risk_factors"] and fo["watch_for"]
    ch = f["chin"]["outlook"][0]; assert "partial modern" in ch["evidence"] and any("BMI" in x for x in ch["risk_factors"]) and any("diabetes" in x for x in ch["risk_factors"])
    assert r["skin_outlook"]["evidence"] == "established" and len(r["skin_outlook"]["watch_for"]) == 3
    assert insights.analyse_zones({"forehead": 9})["findings"][0]["outlook"][0]["risk_factors"] == []                       # no intake form: no personal factors, no crash
    assert all(o["system"] and o["watch_for"] for x in r["findings"] for o in x["outlook"])


def test_detector_parsers_nms_and_config():
    import numpy as np, detectors as D
    dets = np.array([[[0.5, 0.5, 0.2, 0.2], [0.1, 0.1, 0.1, 0.1]]]); lab = np.full((1, 2, 3), -8.0); lab[0, 0, 1] = 4.0
    r = D.parse_rfdetr(dets, lab, 1000, 800, 0.3, ["comedone", "papule", "pustule"]); assert len(r) == 1 and r[0]["cls"] == "papule" and r[0]["box"][:2] == (400.0, 320.0)
    y = np.zeros((1, 6, 2100)); y[0, :4, 0] = [256, 256, 100, 100]; y[0, 4, 0] = 0.9; y[0, :4, 1:] = 10; y[0, 4:, 1:] = 0.05
    r2 = D.parse_yolo_onnx(y, 1024, 512, 512, 0.25, ["a", "b"]); assert len(r2) == 1 and r2[0]["box"][0] == 412.0
    assert len(D.nms([{"box": (0, 0, 10, 10), "conf": .9, "cls": "a"}, {"box": (1, 1, 11, 11), "conf": .8, "cls": "a"}, {"box": (50, 50, 60, 60), "conf": .7, "cls": "a"}])) == 2


def test_simulated_outlook_ranks_obvious_risk_higher_and_is_labelled_simulated():
    import risk_sim
    sick = {"conditions": ["digestive"], "age": 35, "sex": "Female", "bmi": 28, "family_history": "mother had a stomach ulcer", "lifestyle": {"stress": "High", "sleep_hours": 4.5}}
    well = {"conditions": [], "age": 24, "sex": "Female", "bmi": 22, "family_history": "", "lifestyle": {"stress": "Low", "sleep_hours": 8}}
    a = risk_sim.simulated_outlook(sick, {"forehead": 9, "left_cheek": 2, "right_cheek": 2, "nose": 1, "chin": 1}); b = risk_sim.simulated_outlook(well, {"forehead": 1, "left_cheek": 2, "right_cheek": 2, "nose": 0, "chin": 1})
    ta = {x["system"]: x["tier"] for x in a["tiers"]}; tb = {x["system"]: x["tier"] for x in b["tiers"]}
    assert a["simulated"] is True and "SYNTHETIC" in a["note"] and ta["digestive"] == "higher" and tb["digestive"] != "higher" and ta["stress_sleep"] == "higher"
    assert risk_sim.simulated_outlook(None, {})["tiers"]                                       # no intake form and no spots: still works with defaults
    d = risk_sim.generate(2000, 0.0, 5); assert d["future"].shape == (2000, 8) and 0.03 < d["future"].mean() < 0.3                  # cohort generator sanity


def test_scan_report_carries_simulated_outlook(world, monkeypatch):
    import scan as scan_mod
    monkeypatch.setattr(scan_mod, "scan_image", _fake_scan); p = new_patient("Sim", "sim@t.io"); img = _img_b64()
    r = p.post("/api/patient/scan", json={"front": img, "left": img, "right": img}).json()["report"]; assert r["simulated_outlook"]["simulated"] is True and len(r["simulated_outlook"]["tiers"]) == 8


def _scan_with_photos(client_, monkeypatch):
    import scan as scan_mod
    monkeypatch.setattr(scan_mod, "scan_image", _fake_scan); img = _img_b64()
    r = client_.post("/api/patient/scan", json={"front": img, "left": img, "right": img}); assert r.status_code == 200, r.text; return r.json()["scan_id"]


def test_scan_photos_visible_only_to_the_patient_and_every_doctor_they_have_had(world, monkeypatch):
    p = new_patient("Pho", "pho@t.io"); pick(p, world["d1"]); sid = _scan_with_photos(p, monkeypatch); pid = p.get("/api/me").json()["id"]
    url = f"/api/scans/{sid}/photo/front/original"
    r = p.get(url); assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.headers["cache-control"] == "private, no-store" and r.content[:2] == b"\xff\xd8"
    assert p.get(f"/api/scans/{sid}/photo/left/annotated").status_code == 200
    d1, d2, ad = login("d1@t.io"), login("d2@t.io"), login("admin@t.io")
    assert d1.get(url).status_code == 200                                                       # the patient's doctor
    assert d2.get(url).status_code == 404                                                       # a doctor with no link
    assert ad.get(url).status_code == 403                                                       # admins never see face photos
    assert client().get(url).status_code == 401 and new_patient("Oth", "oth@t.io").get(url).status_code == 404
    assert p.get(f"/api/scans/{sid}/photo/front/nothing").status_code == 404
    assert p.post("/api/patient/switch-doctor", json={"doctor_id": world["d2"]}).status_code == 200
    assert d1.get(url).status_code == 200 and d2.get(url).status_code == 200                    # former AND current doctor can see the photos
    scans_d2 = d2.get(f"/api/doctor/patients/{pid}").json()["scans"]; assert scans_d2[0]["id"] == sid and scans_d2[0]["photos"] == ["front", "left", "right"]
    assert p.get("/api/patient/scans").json()[0]["photos"] == ["front", "left", "right"]
    a = ad.get(f"/api/admin/patients/{pid}").json(); assert "scans" not in a and "progress" not in a and a["scan_summary"]["count"] >= 1 and a["scan_summary"]["private"] is True


def test_admin_has_no_access_to_other_accounts(world, monkeypatch):
    p = new_patient("Vas", "vas@t.io"); pick(p, world["d1"]); sid = _scan_with_photos(p, monkeypatch)
    ad = login("admin@t.io")
    assert ad.get("/api/admin/users").status_code == 404                                           # the view-as feature no longer exists
    assert ad.post("/api/admin/view-as", json={"user_id": world["d1"]}).status_code == 404
    assert ad.post("/api/view-as/exit").status_code == 404
    assert ad.get("/api/doctor/summary").status_code == 403                                        # admin cannot act as a doctor
    assert ad.get("/api/patient/scans").status_code == 403                                         # or as a patient
    assert ad.get(f"/api/scans/{sid}/photo/front/original").status_code == 403                     # photos stay hidden from admin


def test_sign_up_and_health_form_reject_bad_input(world):
    c = client()
    for body in ({"name": "", "email": "a@b.io"}, {"name": "   ", "email": "a@b.io"}, {"name": "A", "email": "not-an-email"}, {"name": "A", "email": "a@b"}, {"name": "A" * 101, "email": "a@b.io"}):
        assert c.post("/api/register", json={**body, "password": PW}).status_code == 422, body                # blank name, bad email, over-long name
    assert login("admin@t.io").post("/api/admin/doctors", json={"name": "", "email": "dd@t.io", "password": PW}).status_code == 422
    p = new_patient("Rng", "rng@t.io")
    for body in ({"height_cm": -5}, {"height_cm": 9999}, {"weight_kg": 0}, {"age": 400}, {"age": 0}, {"cycle_days": 5}):
        assert p.put("/api/patient/intake", json=body).status_code == 422, body                               # same limits as the form's min/max
    assert p.put("/api/patient/intake", json={"height_cm": 172, "weight_kg": 68, "age": 21}).status_code == 200
    ok = "data:image/jpeg;base64," + "x" * 7                                                                     # not valid base64 (bad padding): a clean 422, never a 500
    assert p.post("/api/patient/scan", json={"front": ok, "left": ok, "right": ok}).status_code == 422


def test_cancelling_emails_the_other_side_only(world):
    p = new_patient("Cn1", "cn1@t.io"); aid, _ = _booked(p, world["d1"], world)
    assert p.delete(f"/api/appointments/{aid}").status_code == 200
    kinds = lambda: {(x["to_addr"], x["kind"]) for x in login("admin@t.io").get("/api/admin/emails").json()["rows"]}
    assert ("d1@t.io", "appt_cancel_doctor") in kinds() and ("cn1@t.io", "appt_cancel") not in kinds()                       # the patient cancelled: the doctor hears, the patient does not
    q = new_patient("Cn2", "cn2@t.io"); aid2, _ = _booked(q, world["d1"], world)
    assert login("d1@t.io").delete(f"/api/appointments/{aid2}").status_code == 200
    assert ("cn2@t.io", "appt_cancel") in kinds()                                                                              # the doctor cancelled: the patient hears
    assert p.delete(f"/api/appointments/{aid}").status_code == 409                                                             # already cancelled: refused, no second email


def test_change_password():
    c = new_patient("Pwd", "pwd@t.io"); assert c.get("/api/me").json()["email"] == "pwd@t.io"
    assert c.put("/api/me/password", json={"current": "wrong-password", "new": "new-password-1"}).status_code == 403
    assert c.put("/api/me/password", json={"current": PW, "new": "short"}).status_code == 422
    assert c.put("/api/me/password", json={"current": PW, "new": PW}).status_code == 422
    assert c.put("/api/me/password", json={"current": PW, "new": "new-password-1"}).status_code == 200
    assert client().post("/api/login", json={"email": "pwd@t.io", "password": PW}).status_code == 401 and client().post("/api/login", json={"email": "pwd@t.io", "password": "new-password-1"}).status_code == 200


def test_detect_view_from_cheek_areas():
    import numpy as np, scan as S
    m = lambda n: np.ones((10, max(1, n)), bool)
    assert S.detect_view({"left_cheek": m(100), "right_cheek": m(90)}) == "front"
    assert S.detect_view({"left_cheek": m(300), "right_cheek": m(20)}) == "left"          # the person's left cheek is the visible one
    assert S.detect_view({"left_cheek": m(15), "right_cheek": m(200)}) == "right"
    assert S.detect_view({"left_cheek": m(1), "right_cheek": m(1)}) == "front"


def _booked(p, did, world):
    pick(p, did); slot = first_slot(p); return p.post("/api/appointments", json={"start": slot, "reason": "visit"}).json()["id"], slot


def _free_slot_for(c, aid, last=True):
    s = c.get(f"/api/appointments/{aid}/slots").json(); day = sorted(s)[0]; return f"{day} {s[day][-1 if last else 0]}"


def test_patient_reschedules_to_a_free_slot_old_slot_is_freed_and_both_are_emailed(world):
    p = new_patient("Rs1", "rs1@t.io"); aid, slot = _booked(p, world["d1"], world); new = _free_slot_for(p, aid)
    r = p.post(f"/api/appointments/{aid}/reschedule", json={"start": new, "reason": "clash with work"}); assert r.status_code == 200, r.text
    a = [x for x in p.get("/api/patient/appointments").json() if x["id"] == aid][0]
    assert a["start_ts"] == new and a["reschedule_count"] == 1 and a["rescheduled_from"] == slot and a["rescheduled_by"] == "patient" and a["display_status"] == "booked"
    other = new_patient("Rs2", "rs2@t.io"); pick(other, world["d1"]); day, hhmm = slot.split(); assert hhmm in other.get("/api/slots").json().get(day, [])      # the old slot is bookable again
    rows = login("admin@t.io").get("/api/admin/emails").json()["rows"]; kinds = {(x["to_addr"], x["kind"]) for x in rows}
    assert ("rs1@t.io", "appt_resched") in kinds and ("d1@t.io", "appt_resched_doctor") in kinds
    assert not any("clash with work" in x.get("subject", "") for x in rows)                                                      # a patient's reason is never put in an email


def test_reschedule_rules_validation_and_ownership(world):
    p = new_patient("Rs3", "rs3@t.io"); aid, slot = _booked(p, world["d1"], world); q = new_patient("Rs4", "rs4@t.io"); qid, qslot = _booked(q, world["d1"], world)
    url = f"/api/appointments/{aid}/reschedule"
    assert p.post(url, json={"start": qslot}).status_code == 409                    # someone else holds that slot
    assert p.post(url, json={"start": slot}).status_code == 409                     # already the current time
    assert p.post(url, json={"start": "2020-01-06 10:00"}).status_code == 409       # the past
    assert p.post(url, json={"start": "garbage"}).status_code == 422
    assert q.post(url, json={"start": _free_slot_for(p, aid)}).status_code == 404   # not their appointment
    assert login("d2@t.io").post(url, json={"start": _free_slot_for(p, aid)}).status_code == 404       # another doctor's patient
    assert login("admin@t.io").post(url, json={"start": _free_slot_for(p, aid)}).status_code == 404    # admins cannot move appointments
    assert client().post(url, json={"start": slot}).status_code == 401
    assert login("d1@t.io").get(f"/api/appointments/{aid}/slots").status_code == 200 and login("d2@t.io").get(f"/api/appointments/{aid}/slots").status_code == 404
    assert p.delete(f"/api/appointments/{aid}").status_code == 200
    assert p.post(url, json={"start": _free_slot_for(q, qid)}).status_code == 409   # a cancelled appointment cannot be rescheduled


def test_doctor_reschedules_at_the_last_moment_and_patient_is_told(world):
    p = new_patient("Rs5", "rs5@t.io"); aid, slot = _booked(p, world["d1"], world); d1 = login("d1@t.io"); new = _free_slot_for(d1.__class__ and p, aid)
    r = d1.post(f"/api/appointments/{aid}/reschedule", json={"start": new, "reason": "Doctor unavailable"}); assert r.status_code == 200 and r.json()["rescheduled_by"] == "doctor"
    a = [x for x in p.get("/api/patient/appointments").json() if x["id"] == aid][0]; assert a["rescheduled_by"] == "doctor" and a["reschedule_reason"] == "Doctor unavailable" and a["start_ts"] == new
    assert any(x["id"] == aid and x["start_ts"] == new for x in d1.get("/api/doctor/summary").json()["upcoming"])
    mail = [x for x in login("admin@t.io").get("/api/admin/emails").json()["rows"] if x["to_addr"] == "rs5@t.io" and x["kind"] == "appt_resched"]; assert mail
    db = A.connect(); body = db.execute("SELECT body FROM email_log WHERE to_addr='rs5@t.io' AND kind='appt_resched'").fetchone()["body"]; db.close(); assert "Doctor unavailable" in body and "Was:" in body
    assert db is not None and d1.post(f"/api/appointments/{aid}/reschedule", json={"start": new}).status_code == 409           # same time as now


def test_missed_status_is_derived_and_missed_appointments_cannot_be_rescheduled(world):
    p = new_patient("Mis", "mis@t.io"); pick(p, world["d1"]); pid = p.get("/api/me").json()["id"]; db = A.connect()
    past = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d %H:%M"); end = (datetime.now() - timedelta(days=2) + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M")
    aid = db.execute("INSERT INTO appointments(doctor_id,patient_id,start_ts,end_ts,status,reason) VALUES(?,?,?,?,'booked','old')", (world["d1"], pid, past, end)).lastrowid; db.commit(); db.close()
    mine = [x for x in p.get("/api/patient/appointments").json() if x["id"] == aid][0]; assert mine["status"] == "booked" and mine["display_status"] == "missed"
    prev = [x for x in login("d1@t.io").get("/api/doctor/summary").json()["previous"] if x["id"] == aid][0]; assert prev["display_status"] == "missed"
    assert p.post(f"/api/appointments/{aid}/reschedule", json={"start": _free_slot_for(p, aid)}).status_code == 409


def test_reminder_is_sent_again_for_the_new_time_after_a_reschedule(world):
    import reminders
    p = new_patient("Rrm", "rrm@t.io"); aid, slot = _booked(p, world["d1"], world); db = A.connect(); t0 = datetime.strptime(slot, "%Y-%m-%d %H:%M") - timedelta(hours=3)
    assert any(k == "appt_reminder" and to == "rrm@t.io" for k, to, st in reminders.run_reminders(db, t0))
    new = _free_slot_for(p, aid, last=False); p.post(f"/api/appointments/{aid}/reschedule", json={"start": new})
    again = [st for k, to, st in reminders.run_reminders(db, datetime.strptime(new, "%Y-%m-%d %H:%M") - timedelta(hours=3)) if k == "appt_reminder" and to == "rrm@t.io"]; db.close()
    assert again == ["dry_run"]


def test_admin_analytics_is_correct_aggregate_only_and_admin_only(world):
    ad = login("admin@t.io"); r = ad.get("/api/admin/analytics"); assert r.status_code == 200; d = r.json(); db = A.connect()
    n = lambda q: db.execute(q).fetchone()[0]; now = datetime.now().strftime("%Y-%m-%d %H:%M")
    assert d["totals"]["doctors"] == n("select count(*) from doctors") and d["totals"]["patients"] == n("select count(*) from patients") and d["appointments"]["cancelled"] == n("select count(*) from appointments where status='cancelled'")
    assert d["appointments"]["completed"] == n("select count(*) from appointments where status='completed'")
    assert d["appointments"]["missed"] == n(f"select count(*) from appointments where status='booked' and end_ts < '{now}'") and sum(d["appointments"][k] for k in ("completed", "upcoming", "missed", "cancelled")) == d["totals"]["appointments"]
    rec = d["recovery"]; assert rec["improved"] + rec["stable"] + rec["worsened"] + rec["insufficient"] == d["totals"]["patients"] and sum(rec["histogram"]["counts"]) == rec["improved"] + rec["stable"] + rec["worsened"]
    assert len(d["weekly"]) == 12 and len(d["by_weekday"]) == 7 and {x["name"] for x in d["doctors"]} >= {"Dr One", "Dr Two"}
    names = {r_["name"] for r_ in db.execute("select name from users where role='patient'")} | {r_["email"] for r_ in db.execute("select email from users where role='patient'")}; db.close()
    def strings(o):
        if isinstance(o, str): yield o
        elif isinstance(o, dict): yield from (s_ for k, v in o.items() for s_ in (*strings(k), *strings(v)))
        elif isinstance(o, list): yield from (s_ for v in o for s_ in strings(v))
    vals = set(strings(d)); blob = json.dumps(d)
    assert names.isdisjoint(vals) and "report" not in blob and "photo" not in blob and "zone" not in blob      # aggregates only: no patient names/emails, no scan results or photos
    assert login("d1@t.io").get("/api/admin/analytics").status_code == 403 and new_patient("An", "an@t.io").get("/api/admin/analytics").status_code == 403 and client().get("/api/admin/analytics").status_code == 401


# ---- face fusion: the same spot seen from two angles is one spot ----
def _synthetic_view(m, name, yaw_deg, W=1600, H=2000):
    """A photo of the canonical face turned by yaw_deg, made with the pipeline's own projection (so the test checks the maths, not a detector)."""
    import numpy as np
    from face_fusion import fuse as F
    a = np.radians(-yaw_deg); R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]]); s = 900.0; t = np.array([W / 2, H / 2, 0.0])
    P = s * m["C"] @ R.T + t; lm = P.copy(); lm[:, 0] /= W; lm[:, 1] /= H; lm[:, 2] /= W
    return F.fit_view(m, name, lm, W, H), (s, R, t)


def _spot_on_face(m, tri, proj, bary=(0.3, 0.3, 0.4)):
    import numpy as np
    pos = np.array(bary) @ m["C"][m["tris"][tri]]; s, R, t = proj; return pos, (s * pos @ R.T + t)[:2]


def test_fusion_merges_one_spot_seen_in_two_photos_and_keeps_distinct_spots_apart():
    import numpy as np
    from face_fusion import model as M, fuse as F
    m = M.load(); front, pf = _synthetic_view(m, "front", 0); left, pl = _synthetic_view(m, "left", -35); assert abs(left.yaw - (-35)) < 3 and abs(front.yaw) < 3
    cand = [i for i in range(len(m["tris"])) if m["tri_zone"][i] == "left_cheek" and m["tri_skin"][i] and front.vis[i] > 0.6 and left.vis[i] > 0.6]; cheek = []
    for i in cand:                                                                                  # well separated spots (a spot's neighbours within 0.04 would merge by design)
        if all(np.linalg.norm(m["C"][m["tris"][i]].mean(0) - m["C"][m["tris"][j]].mean(0)) > 0.1 for j in cheek): cheek.append(i)
    assert len(cheek) >= 4
    for k, ti in enumerate(cheek):
        pos, xf = _spot_on_face(m, ti, pf); _, xl = _spot_on_face(m, ti, pl)
        front.spots.append({"x": xf[0], "y": xf[1], "zone": "left_cheek"}); left.spots.append({"x": xl[0], "y": xl[1], "zone": "left_cheek"})
    front.spots.append({"x": front.P[1][0], "y": front.P[1][1] - 400, "zone": "forehead"})                  # a spot only the front photo can see
    res = F.fuse(m, [front, left]); assert res["raw_total"] == 2 * len(cheek) + 1 and res["unique_total"] == len(cheek) + 1 and res["merged"] == len(cheek)
    assert sum(1 for s in res["spots"] if s["n_views"] == 2) == len(cheek)
    for s in res["spots"]:
        if s["n_views"] == 2: assert s["zone"] == "left_cheek"
    # two different spots in the two photos stay two spots
    left.spots = [{"x": left.spots[0]["x"] + 0.0, "y": left.spots[0]["y"] + 0.0}]; front.spots = [front.spots[-1]]                                                              # the forehead spot
    assert F.fuse(m, [front, left])["unique_total"] == 2
    # views with no spots, and a single view, do not crash
    front.spots = []; left.spots = []; assert F.fuse(m, [front, left])["unique_total"] == 0 and F.fuse(m, [front])["unique_total"] == 0


def test_fusion_coverage_says_which_zones_the_photos_did_not_see():
    from face_fusion import model as M, fuse as F
    m = M.load(); front, _ = _synthetic_view(m, "front", 0); left, _ = _synthetic_view(m, "left", -50)
    one = F.fuse(m, [front])["coverage_one_view"]; two = F.fuse(m, [front, left])
    assert one["forehead"] > 0.9 and two["coverage_one_view"]["left_cheek"] >= one["left_cheek"] and two["coverage_two_views"]["left_cheek"] > 0.2


def test_scan_falls_back_to_summed_counts_when_fusion_is_unavailable(world, monkeypatch):
    p = new_patient("Fb", "fb@t.io"); sid = _scan_with_photos(p, monkeypatch); monkeypatch.setattr(A, "fuse_views", lambda images, spots: None)
    rep = p.get("/api/patient/scans").json()[0]["report"]; assert rep["fusion"] == {"used": False} and not A.has_face3d(sid)


def test_3d_face_map_follows_the_photo_privacy_rules(world, monkeypatch):
    import numpy as np
    p = new_patient("F3d", "f3d@t.io"); pick(p, world["d1"]); sid = _scan_with_photos(p, monkeypatch); pid = p.get("/api/me").json()["id"]
    A.save_face3d(sid, {"data": {"vertices": [0, 0, 0], "tris": [], "uv": [0, 0], "spots": [], "summary": {"used": True}}, "atlas": np.full((8, 8, 3), 120, np.uint8)})
    url, aurl = f"/api/scans/{sid}/face3d", f"/api/scans/{sid}/face3d/atlas"
    r = p.get(url); assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store" and r.json()["summary"]["used"] is True
    assert p.get(aurl).status_code == 200 and p.get(aurl).content[:2] == b"\xff\xd8" and oct(os.stat(os.path.join(A.FACE3D_DIR, f"{sid}.jpg")).st_mode)[-3:] == "600"
    d1, d2, ad = login("d1@t.io"), login("d2@t.io"), login("admin@t.io")
    assert d1.get(url).status_code == 200 and d2.get(url).status_code == 404 and ad.get(url).status_code == 403 and ad.get(aurl).status_code == 403
    assert client().get(url).status_code == 401 and new_patient("O3", "o3@t.io").get(url).status_code == 404 and p.get(f"/api/scans/{sid + 999}/face3d").status_code == 404
    assert p.get("/api/patient/scans").json()[0]["face3d"] is True and d1.get(f"/api/doctor/patients/{pid}").json()["scans"][0]["face3d"] is True


# ---------------------------------------------------------------- analysis models and explanations
def test_skin_models_and_xai():
    import numpy as np, risk_sim, skin_models as SM, xai
    # severity: Hayashi cut-offs on the corrected half-face estimate
    assert SM.severity_tier({"total_spots": 6, "views": ["front"]})["tier"] == "mild" and SM.severity_tier({"total_spots": 120, "views": ["front"]})["tier"] in ("moderate", "severe")
    # context score is exactly the sum of its listed factors; direction of season depends on climate
    rep = insights.analyse_zones({"forehead": 2, "left_cheek": 2, "right_cheek": 2, "nose": 1, "chin": 8}); rep["views"] = ["front"]
    intake = {"sex": "Female", "age": 26, "skin_tone": "deep", "climate": "hot_humid", "conditions": ["endocrine"]}
    c = SM.context_analysis(intake, rep, datetime(2026, 7, 10)); by = {x["key"]: x for x in c["concerns"]}
    assert all(abs(x["score"] - sum(f["weight"] for f in x["factors"])) < 1e-9 for x in c["concerns"]) and c["season"] == "monsoon"
    assert by["seasonal_flare"]["score"] > 0 and by["dark_marks"]["level"] == "watch" and by["hormonal"]["level"] == "watch"
    assert SM.context_analysis({**intake, "climate": "temperate"}, rep, datetime(2026, 7, 10))["concerns"][2]["score"] == 0          # studies disagree: no effect without a climate link
    assert SM.context_analysis({"sex": "Male", "age": 26}, rep, datetime(2026, 7, 10))["concerns"][1]["score"] < by["hormonal"]["score"]
    # flare watch: a sustained rise is flagged, a flat series is not
    flat = [{"total": t, "zones": {}} for t in (10, 11, 9, 10, 10, 11, 9, 10)]; rise = flat[:5] + [{"total": t, "zones": {"chin": t}} for t in (15, 19, 24)]
    assert SM.flare_watch(flat)["state"] == "stable" and SM.flare_watch(rise)["state"] in ("early_warning", "flare") and SM.flare_watch(flat[:3])["state"] == "too_few_scans"
    # exact Shapley: the group values add up to the prediction, and a model that ignores a group gives that group 0
    f = lambda X: 0.3 * X[:, 0] + 0.2 * X[:, 1] * X[:, 2]; bg = np.random.default_rng(1).normal(size=(40, 3)); x = np.array([1.0, 2.0, 3.0])
    phi, base, fx = xai.shapley(f, x, bg, {"a": [0], "b": [1, 2], "c": []}); assert abs(sum(phi.values()) - (fx - base)) < 1e-9 and abs(phi["c"]) < 1e-12
    # the full explanation of a real scan report: complete, labelled, counterfactual leaves modifiable factors only
    d, area = risk_sim.patient_arrays(intake, rep["zone_counts"]); rep["simulated_outlook"] = risk_sim.simulated_outlook(intake, rep["zone_counts"])
    if rep["simulated_outlook"]:
        e = xai.explain_patient(intake, rep, {z: 0.3 for z in insights.ZONES}); assert e and e["systems"] and all(s["completeness_error"] < 1e-9 for s in e["systems"])
        assert all(0 <= s["established_share_pct"] <= 100 and {p["group"] for p in s["pushes"]} == set(xai.GROUPS) for s in e["systems"])


def test_causes():
    import causes
    rep = insights.analyse_zones({"forehead": 2, "left_cheek": 2, "right_cheek": 1, "nose": 1, "chin": 9}); when = datetime(2026, 7, 10)
    base = {"sex": "Female", "age": 28, "period_regularity": "irregular", "premenstrual_flare": "yes", "skin_notes": "coconut hair oil, helmet", "medications": "prednisolone", "climate": "hot_humid", "lifestyle": {"stress": "High", "sleep_hours": 5}}
    c = causes.analyse(base, rep, when); by = {d["key"]: d for d in c["drivers"]}
    assert all(abs(d["score"] - sum(f["weight"] for f in d["factors"])) < 1e-9 for d in c["drivers"]) and c["drivers"][0]["score"] >= c["drivers"][-1]["score"]
    assert by["hormonal"]["level"] == "likely" and by["medicine"]["level"] == "likely" and by["premenstrual"]["level"] == "likely" and by["climate"]["score"] > 0 and "photo cannot" in c["caveat"].lower()
    even = insights.analyse_zones({"forehead": 3, "left_cheek": 3, "right_cheek": 3, "nose": 3, "chin": 3}); m = causes.analyse({"sex": "Male", "age": 40}, even, when); assert m["drivers"][0]["level"] == "none" and "not enough" in m["headline"]            # nothing known -> no invented reason
    assert not [d for d in m["drivers"] if d["key"] == "premenstrual" and d["factors"]] and causes.analyse({**base, "sex": "Male"}, rep, when)["drivers"] is not None
    # cycle test: a real premenstrual rise is found, flat counts are not, too few scans is reported as such
    lp = datetime(2026, 12, 1); it = {"sex": "Female", "period_regularity": "regular", "last_period": lp.strftime("%Y-%m-%d"), "cycle_days": 28}; ser = []
    for k in range(30):
        d = datetime(2026, 12, 1) - timedelta(weeks=30 - k); cd = (d - lp).days % 28; ser.append({"date": d.isoformat(), "total": 20 if cd >= 21 else 10})
    assert causes.cycle_signal(ser, it)["state"] == "premenstrual_pattern" and causes.cycle_signal([{**s, "total": 10} for s in ser], it)["state"] == "no_clear_pattern"
    assert causes.cycle_signal(ser[:4], it)["state"] == "not_enough_scans" and causes.cycle_signal(ser, {**it, "period_regularity": "irregular"}) is None


def test_weather(monkeypatch):
    import numpy as np, skin_models as SM, weather as W, causes
    # window: averages the days it gets, refuses when too few, and never raises offline
    days = {f"2026-10-{d:02d}": {"t_mean": 30.0, "t_max": 35.0, "rh_mean": 80} for d in range(1, 10)}; monkeypatch.setattr(W, "daily", lambda *a, **k: days)
    w = W.window({"name": "X", "lat": 1.0, "lon": 2.0}, datetime(2026, 10, 9)); assert w["t_mean"] == 30.0 and w["rh_mean"] == 80 and W.label(w) == "hot, humid" and W.window(None) is None
    monkeypatch.setattr(W, "daily", lambda *a, **k: {}); assert W.window({"name": "X", "lat": 1.0, "lon": 2.0}) is None
    monkeypatch.setattr(W.requests, "get", lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))); assert W.geocode("Pune") is None
    # real weather replaces the dropdown/season guess; hot+humid raises the seasonal-flare and climate scores
    rep = insights.analyse_zones({"forehead": 3, "left_cheek": 3, "right_cheek": 3, "nose": 3, "chin": 3}); rep["views"] = ["front"]; rep["weather"] = {"place": "X", "t_mean": 31.0, "rh_mean": 80, "t_max": 36.0, "days": 7}
    c = SM.context_analysis({"climate": "cold"}, rep, datetime(2026, 1, 10)); assert {x["key"]: x for x in c["concerns"]}["seasonal_flare"]["score"] == 0.8
    assert {d["key"]: d for d in causes.analyse({"climate": "cold"}, rep, datetime(2026, 1, 10))["drivers"]}["climate"]["score"] == 0.8
    # the test controls for time: a shared drift in counts and weather is NOT reported, a real effect is
    rng = np.random.default_rng(0); days_ = [datetime(2026, 8, 15) + timedelta(weeks=k) for k in range(20)]; rh = [85 - k * 1.2 + rng.normal(0, 7) for k in range(20)]
    mk = lambda tot: [{"date": d.isoformat(), "total": int(t), "weather": {"rh_mean": r, "t_mean": 28.0 + rng.normal(0, 1)}} for d, t, r in zip(days_, tot, rh)]
    assert SM.weather_signal(mk(np.linspace(30, 8, 20)))["state"] == "no_clear_pattern"                     # pure shared drift
    assert SM.weather_signal(mk([5 + 0.5 * (r - 60) + rng.normal(0, 1) for r in rh]))["state"] == "humidity_pattern"
    assert SM.weather_signal(mk([10] * 5)) ["state"] == "not_enough_scans"


def test_acne_types_and_questionnaire():
    import acne_types as AT, questionnaire as Q
    # types: dominant rule, hard-coded split and scaling keep the totals
    p = AT.profile({"comedone": 1, "papule": 12, "pustule": 6, "nodule": 1, "cyst": 0}); assert p["set"] == ["papule", "pustule"] and p["dominant"][0] == "papule" and AT.profile({t: 0 for t in AT.TYPES}) is None
    assert AT.profile({"comedone": 0, "papule": 1, "pustule": 0, "nodule": 0, "cyst": 0})["set"] == ["papule"]                    # tiny counts: the single largest type
    for sex in ("Female", "Male", ""): assert sum(AT.split(17, AT.TEMPLATE[sex]).values()) == 17 and abs(sum(AT.TEMPLATE[sex].values()) - 1) < 0.01
    v = {"front": {"comedone": 0, "papule": 6, "pustule": 3, "nodule": 0, "cyst": 0}, "left": {"comedone": 1, "papule": 2, "pustule": 1, "nodule": 0, "cyst": 0}, "right": {t: 0 for t in AT.TYPES}}
    assert sum(sum(x.values()) for x in AT.scale(v, 7).values()) == 7 and AT.scale(v, 0) == {}
    # every one of the 31 sets x both sexes: 8 main questions, no repeats, follow-ups point at a question that is asked, every option scores only known drivers
    assert len(Q.ALL_SETS) == 31
    for s in Q.ALL_SETS:
        for sex in ("Female", "Male"):
            qs = Q.build(s, sex); ids = [q["id"] for q in qs]; assert Q.main_count(qs) == 8 and len(set(ids)) == len(ids)
            assert all(q["ask_if"]["q"] in ids for q in qs if q["followup"]) and ("cycle" in ids) == (sex == "Female")
    assert [q["id"] for q in Q.build(["papule"], "")][:2] == ["sex", "cycle"] and Q.build(["papule"], "")[1]["ask_if"] == {"q": "sex", "any": ["Female"]}
    assert all(set(o["e"]) <= set(Q.DRIVERS) for q in Q.BANK for o in q["opts"])
    # reasoning: the textbook cases come out on top, and every result shows where each point came from
    r = Q.explain({"papule": 9, "pustule": 2, "comedone": 1}, "Female", {"cycle": "before", "out": "no"}); assert "cycle" in [d["key"] for d in r["drivers"][:2]] and all(d["because"] for d in r["drivers"])
    assert Q.explain({"comedone": 10, "papule": 2}, "Male", {"products": ["oil", "makeup"]})["drivers"][0]["key"] == "products"
    r = Q.explain({"nodule": 5, "cyst": 3}, "Male", {"meds": ["anabolic"], "pain": "yes", "redflag": "yes"}); assert r["drivers"][0]["key"] == "medicine" and {n["kind"] for n in r["notes"]} >= {"urgent", "doctor"}
    r = Q.explain({"papule": 5, "pustule": 2}, "Female", {"cycle": "late", "preg": "unsure", "hair": "yes"}); assert {n["kind"] for n in r["notes"]} == {"doctor"} and sum("PCOS" in n["text"] or "pregnan" in n["text"] for n in r["notes"]) == 2
    assert Q.explain({t: 0 for t in AT.TYPES}, "Male", {}) is None and "not enough" not in Q.explain({"papule": 4}, "Male", {})["caveat"]
    # real weather counts fully only if the person was outdoors; mostly indoors it counts at 40%
    rep = {"weather": {"t_mean": 33.0, "t_max": 37.0, "rh_mean": 82, "place": "X", "days": 7}}; c = {"pustule": 6, "comedone": 3}
    heat = lambda a: next((d["score"] for d in Q.explain(c, "Male", a, rep)["drivers"] if d["key"] == "heat"), 0)
    assert heat({"out": "yes"}) > 0 and heat({"out": "yes"}) > heat({"out": "no"})          # below 0.9 a driver is hidden, so "no" may be 0
    # hostile input never reaches the scoring
    import app as A2
    assert A2._clean_answers({"nope": "x", "sleep": "bogus", "meds": ["steroid", "evil"], "out": "yes", "sex": "Female"}) == {"meds": ["steroid"], "out": "yes", "sex": "Female"}


def test_acne_api(world):
    p = new_patient("Acne Pat", "acnepat@t.io"); assert p.get("/api/patient/acne").json() == {"types": None} and p.post("/api/patient/acne/why", json={"answers": {}}).status_code == 409
    p.put("/api/patient/intake", json={"age": 24, "sex": "Female", "height_cm": 165, "weight_kg": 58})
    assert p.post("/api/patient/scan-result", json={"zone_counts": {"forehead": 3, "left_cheek": 2, "right_cheek": 2, "nose": 1, "chin": 8}}).status_code == 200
    d = p.get("/api/patient/acne").json(); assert d["types"]["profile"]["total"] == 16 and d["types"]["source"]["kind"] == "template" and len([q for q in d["questions"] if not q["followup"]]) == 8 and d["result"] is None
    r = p.post("/api/patient/acne/why", json={"answers": {"cycle": "before", "sleep": "lt5", "bogus": "x"}}); assert r.status_code == 200 and "bogus" not in r.json()["answers"] and r.json()["drivers"]
    assert p.get("/api/patient/acne").json()["result"]["answers"]["cycle"] == "before" and p.get("/api/patient/scans").json()[0]["report"]["acne_why"]["headline"]
    w = r.json(); assert w["summary"].startswith("Top contributor:") and {"q": "Where are you in your menstrual cycle right now?", "a": "My period is due within the next 7 days", "l": ["My period is due within the next 7 days"]} in w["answer_list"]
    pr = p.get("/api/patient/progress").json()["why"][0]; assert pr["summary"] == w["summary"] and pr["answers"] == w["answer_list"]      # shown straight away on the progress page
    assert p.post("/api/patient/acne/why", json={"answers": {"cycle": "now"}}).status_code == 200 and len(p.get("/api/patient/progress").json()["why"]) == 2 and len(p.get("/api/patient/acne").json()["history"]) == 2     # answering again keeps the first set
    assert p.get("/api/acne/registry").status_code == 403 and client().get("/api/acne/registry").status_code == 401
    d1 = login("d1@t.io"); reg = d1.get("/api/acne/registry"); assert reg.status_code == 200
    if reg.json()["patients"]:
        rid = reg.json()["patients"][0]["id"]; qq = d1.get(f"/api/acne/registry/{rid}/questionnaire?sex=Male"); assert qq.status_code == 200 and len([q for q in qq.json()["questions"] if not q["followup"]]) == 8
        assert d1.post(f"/api/acne/registry/{rid}/explain", json={"sex": "Male", "answers": {"sleep": "lt5"}}).status_code == 200 and d1.get("/api/acne/registry/P999/questionnaire").status_code == 404


def test_new_scan_types_use_detector_mix_and_registry_people_stay_hard_coded():
    import acne_types
    rep = {"total_spots": 10, "view_totals": {"front": 10}, "type_counts": {"front": {"comedone": 1, "nodule": 0, "papule": 3, "pustule": 0, "cyst": 0}}}
    at = acne_types.for_scan("Female", rep)
    assert at["source"]["kind"] == "model" and sum(at["views"]["front"].values()) == 10 and at["views"]["front"]["papule"] == 7     # 25% / 75% of 10 = 2.5 / 7.5: the tie goes to the earlier type, so 3 and 7
    assert acne_types.for_scan("Female", {**rep, "type_counts": {}})["source"]["kind"] == "template"                                 # detector found nothing: fallback
    reg = acne_types.registry()["patients"][0]
    assert acne_types.for_scan("Female", rep, reg["id"])["source"]["kind"] == "registry"                                             # hard-coded people are untouched


def test_login_is_limited_after_repeated_wrong_passwords_and_https_cookie_is_secure(world):
    new_patient("Lock Me", "lock@t.io")
    for _ in range(8): assert client().post("/api/login", json={"email": "lock@t.io", "password": "wrong"}).status_code == 401
    assert client().post("/api/login", json={"email": "lock@t.io", "password": PW}).status_code == 429
    r = TestClient(A.app, base_url="https://testserver").post("/api/login", json={"email": "admin@t.io", "password": PW})
    assert r.status_code == 200 and "secure" in r.headers["set-cookie"].lower()
    assert "secure" not in client().post("/api/login", json={"email": "admin@t.io", "password": PW}).headers["set-cookie"].lower()
