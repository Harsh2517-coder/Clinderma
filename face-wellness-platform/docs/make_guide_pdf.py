"""Builds docs/FaceVeda_Screen_Guide.pdf: every screen with a screenshot and a plain explanation, for teammates to review.  python3 docs/make_guide_pdf.py
Needs docs/screenshots/*.png (demo data) and reads the real accuracy / simulation numbers from models/ and results/."""
import datetime, json, os
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); SHOTS = os.path.join(HERE, "screenshots"); OUT = os.path.join(HERE, "FaceVeda_Screen_Guide.pdf")
W, H = landscape(A4); M = 28
NAVY, ORANGE, INK, MUTED, LINE, SOFT = colors.HexColor("#325385"), colors.HexColor("#b84a16"), colors.HexColor("#1c1c1c"), colors.HexColor("#5f6d7a"), colors.HexColor("#d9d9d9"), colors.HexColor("#eaf0f8")
F = "/System/Library/Fonts/Supplemental/"
if os.path.exists(F + "Arial.ttf"):
    pdfmetrics.registerFont(TTFont("A", F + "Arial.ttf")); pdfmetrics.registerFont(TTFont("A-B", F + "Arial Bold.ttf")); pdfmetrics.registerFont(TTFont("A-I", F + "Arial Italic.ttf"))
    pdfmetrics.registerFontFamily("A", normal="A", bold="A-B", italic="A-I", boldItalic="A-B"); REG, BOLD = "A", "A-B"
else: REG, BOLD = "Helvetica", "Helvetica-Bold"
P = lambda size, lead=None, color=INK, **k: ParagraphStyle("p", fontName=REG, fontSize=size, leading=lead or size * 1.38, textColor=color, **k)


def jload(rel, default):
    p = os.path.join(ROOT, rel); return json.load(open(p)) if os.path.exists(p) else default


ACC, SIM = jload("models/spot_filter_metrics.json", {}), jload("results/simulation_results.json", {})
pct = lambda x: f"{round(100 * x)}%"
fa, ua = ACC.get("filtered", {}), ACC.get("unfiltered", {})
gain = lambda sc: (sum(v["gain"] for v in SIM["auc"][sc].values()) / 8) if SIM else 0

SCREENS = [  # (section, file, title, who, [what it does])
    ("Patient", "01_login", "Sign in", "Everyone", ["One sign-in page for all three roles. After signing in, each person sees only their own menu.",
        "Patients can create their own account from the link under the button.", "Doctors and admins cannot register here; the admin creates doctor accounts."]),
    ("Patient", "20_register", "Create a patient account", "New patients", ["Name, email and a password of at least 8 characters.", "New accounts are always patient accounts.",
        "After registering, the patient goes straight into the three-step setup."]),
    ("Patient", "02_setup_health_form", "Setup step 1: health form", "Patient (first login)", ["Height, weight (BMI is worked out automatically), age and sex.",
        "History by body system: digestive, hormonal/metabolic, respiratory, liver, heart, reproductive, kidneys, stress and sleep.", "Medicines, allergies, family history, and lifestyle (sleep, diet, exercise, stress, smoking, alcohol).",
        "Everything here personalises the insights and is visible to the patient's doctor. The sidebar stays hidden until the three steps are done."]),
    ("Patient", "03_setup_scan_three_angles", "Setup step 2: first face scan, three angles", "Patient (first login)", ["The first scan needs all three photos: front, left side, right side. The Analyse button stays disabled until all three are added.",
        "Each slot accepts an uploaded photo or a live camera capture.", "Photos are analysed in memory and are not stored. Only the zone counts and the written report are kept.",
        "When the analysis finishes, the result appears under the photos with a Continue button."]),
    ("Patient", "04_setup_choose_doctor", "Setup step 3: choose a doctor", "Patient (first login)", ["Doctors are ranked by how well their focus areas match the scan and the health form.",
        "A recommended doctor shows which of the patient's areas matched. General physicians are listed after matching specialists.", "A doctor can only be chosen after the first scan. Later changes use the My doctor screen."]),
    ("Patient", "05_patient_home", "Home", "Patient", ["A banner appears when the weekly scan is due (7 or more days since the last scan).", "Tiles: current doctor, next appointment, date of the last scan, number of spots found.",
        "The doctor's latest note, then the latest scan report.", "Buttons for a new scan and for booking."]),
    ("Patient", "06_scan_zones_and_findings", "Scan result: zones and findings", "Patient, doctor, admin", ["The face is split into five zones: forehead, left cheek, right cheek, nose, chin and jaw.",
        "Bars show each zone's share of spot density (spots per area, so large zones do not win by size).", "A finding card appears for each zone with a large share: the Chinese-medicine view, the Ayurvedic view and the modern view side by side.",
        "A personal note combines the zone with what the patient reported, for example an existing digestive issue.", "A line under each card says how reliable the scan is in that zone."]),
    ("Patient", "07_if_not_addressed", "Scan result: if this is not addressed", "Patient, doctor, admin", ["For each affected body area: conditions doctors watch for if a real imbalance is left untreated.",
        "Each item is tagged: Traditional link, Traditional + partial modern support, or Well established.", "Factors the patient reported (stress, sleep, BMI, family history, smoking, alcohol) are listed when relevant.",
        "A separate block covers what untreated acne-type spots lead to: scarring, dark marks, infection, low mood (well established)."]),
    ("Patient", "08_simulated_outlook", "Scan result: simulated future outlook", "Patient, doctor, admin", ["A research prototype. A model trained on a synthetic (simulated) population gives each body system a tier: Higher attention, Typical or Lower attention.",
        "The warning at the top says it is a simulation and not a medical prediction. Tiers are relative, never probabilities."]),
    ("Patient", "09_scan_accuracy", "Scan result: how accurate is this scan?", "Patient, doctor, admin", ["Shows the measured accuracy of the scan: how many real lesions it finds, how many flagged spots are real, and how often it names the right most-affected zone.",
        "Measured on expert-labelled photos of different people. Zones where the scan is weak are flagged as low reliability."]),
    ("Patient", "21_scan_page_returning_patient", "Face scan (repeat scans)", "Patient", ["A patient can scan again at any time. After the first scan only the front photo is required; left and right are recommended.",
        "The same weekly-due banner shows here. Results appear below the photos and are saved to the patient's history.", "A table of past scans sits underneath."]),
    ("Patient", "10_progress_dashboard", "My progress", "Patient (doctors see the same view in the patient record)", ["Tiles: scans taken, last scan, next scan due (one week after the last), and change since the first scan.",
        "A status badge: On track, Due now or Overdue, plus the weekly streak.", "A line chart of total spots found at each scan."]),
    ("Patient", "11_progress_zones", "My progress: spots by face zone", "Patient", ["One line per face zone across all scans, so changes in a specific area are visible.",
        "Below it, a bar shows how many of the last 8 weeks contained a scan."]),
    ("Patient", "22_progress_bottom", "My progress: scanning habit and every scan", "Patient", ["A table of every scan with its date, spot count, change versus the previous scan and the most affected zone.",
        "A reminder that counts depend on lighting, distance and camera, so changes are a guide only.", "Below this view: the Email reminders switch (weekly scan reminder and appointment reminders; no health findings are ever included in emails)."]),
    ("Patient", "12_appointments_booking", "Appointments: booking", "Patient", ["Free slots come from the patient's doctor's weekly availability chart. Past and already-booked slots are never shown.",
        "Pick a day, a time and optionally a reason, then book. A slot cannot be double booked, even if two patients try at the same moment.", "A confirmation email is recorded (or sent, when email is set up)."]),
    ("Patient", "23_appointments_list", "Appointments: visits and the doctor's notes", "Patient", ["All the patient's appointments with status: booked, completed or cancelled.",
        "The summary note written by the doctor appears next to the visit, so the patient can read it.", "A booked appointment can be cancelled, which frees the slot."]),
    ("Patient", "24_my_doctor_top", "My doctor", "Patient", ["The current doctor and their focus.", "Doctor history: every doctor the patient has had, with dates and the reason for each change."]),
    ("Patient", "13_my_doctor_switch", "My doctor: switching doctors", "Patient", ["The patient can switch to another doctor at any time, for example after a new health concern, and gives a reason.",
        "The previous doctor keeps read access. The new doctor sees the whole record, including the earlier doctor's notes.", "Upcoming bookings with the previous doctor are cancelled."]),
    ("Patient", "25_health_form_page", "My health form", "Patient", ["The same form as setup step 1, editable at any time.", "Changes shape the next scan's insights and are visible to the doctor."]),
    ("Doctor", "14_doctor_dashboard", "Doctor dashboard", "Doctor", ["Tiles: number of patients, upcoming appointments, today's appointments, former patients.", "Upcoming appointments list.",
        "Patients table: whether the health form is done, a one-line summary of the latest scan, a Review suggested badge when the scan matches something the patient reported, and the next visit.",
        "Former patients (who moved to another doctor) are listed with read-only access."]),
    ("Doctor", "15_doctor_patient_record", "Doctor: patient record", "Doctor, admin (read-only)", ["Scan progress at the top: the same trend charts the patient sees.", "Then the health form, the latest face scan with all findings, the doctors the patient has had, and all appointments with notes from every doctor.",
        "A former patient's record opens read-only."]),
    ("Doctor", "27_doctor_record_notes", "Doctor: appointments and notes in the record", "Doctor", ["Every appointment of the patient across all doctors, with the notes each doctor wrote.",
        "Add note or Edit note appears on the appointments that belong to the signed-in doctor."]),
    ("Doctor", "28_doctor_note_dialog", "Doctor: summary note", "Doctor", ["A dialog for the summary note on one appointment. The patient can read it.", "Saving a note marks the appointment as completed."]),
    ("Doctor", "26_doctor_appointments", "Doctor: appointments", "Doctor", ["Upcoming and previous appointments in two tables.", "Each row links to the patient's record and has the note button."]),
    ("Doctor", "16_doctor_availability", "Doctor: weekly availability", "Doctor", ["The doctor's weekly chart: one or more time windows per weekday, with a start, an end and a slot length (10 to 60 minutes).",
        "Patients can only book inside these windows. Changing the chart never cancels existing bookings."]),
    ("Admin", "17_admin_overview", "Admin: overview", "Admin", ["Tiles: doctors, patients (and how many are not yet assigned to a doctor), face scans, booked appointments.", "A table of all doctors with patient and upcoming-visit counts; View patients opens a doctor's list."]),
    ("Admin", "29_admin_doctor_patients", "Admin: a doctor's patients", "Admin", ["All patients under one doctor, whether their health form is done, and how many scans they have.", "Open record shows the patient's full record."]),
    ("Admin", "30_admin_patient_record", "Admin: patient record", "Admin", ["The complete record of any patient: scan progress, health form, scans, every doctor they have had, and all notes.", "Read-only."]),
    ("Admin", "18_admin_master_calendar", "Admin: master calendar", "Admin", ["One week at a time across all doctors, with a colour per doctor.", "Each entry shows the time, doctor, patient and reason; a tick marks completed visits.",
        "Buttons move to the previous, current or next week."]),
    ("Admin", "19_admin_email_log", "Admin: email log", "Admin", ["Every email the platform sends or would send: weekly scan reminders, appointment reminders, booking confirmations.",
        "Status shows dry run (recorded only), sent or failed. Until real email is set up the platform stays in test mode and nothing is actually sent.", "Run reminders now triggers the check manually; the same reminder is never sent twice."]),
    ("Admin", "31_admin_add_doctor", "Admin: add a doctor", "Admin", ["Name, email, a temporary password and a specialization.", "Focus areas decide which patients the doctor is recommended to.",
        "New doctors get a default Monday to Friday 10:00 to 13:00 chart that they can change."]),
]
SECTION_BLURB = {"Patient": "Screens a patient uses, from the first login onward.", "Doctor": "Screens a doctor uses to manage their patients and time.", "Admin": "Screens the platform admin uses to oversee everything."}


def header(c, section, page):
    c.setFillColor(NAVY); c.rect(0, H - 34, W, 34, fill=1, stroke=0)
    lm = os.path.join(ROOT, "static", "logo-mark.png")
    if os.path.exists(lm): c.setFillColor(colors.white); c.roundRect(M, H - 31, 26, 26, 5, fill=1, stroke=0); c.drawImage(lm, M + 1, H - 30, 24, 24, mask="auto")
    c.setFillColor(colors.white); c.setFont(BOLD, 11); c.drawString(M + 34, H - 22, "FaceVeda  |  Screen guide"); c.setFont(REG, 9.5); c.drawRightString(W - M, H - 22, f"{section}    {page}")


def paras(c, items, x, ytop, w, size=9.6, bullet=True):
    y = ytop
    for t in items:
        p = Paragraph(t, P(size), ) if not bullet else Paragraph(t, P(size, leftIndent=11, bulletIndent=0), bulletText="•")
        _, h = p.wrap(w, 1000); y -= h; p.drawOn(c, x, y); y -= 5
    return y


def chip(c, text, x, y, fill=ORANGE, size=8):
    w = c.stringWidth(text, BOLD, size) + 14; c.setFillColor(fill); c.roundRect(x, y - 4, w, 15, 7, fill=1, stroke=0); c.setFillColor(colors.white); c.setFont(BOLD, size); c.drawString(x + 7, y, text); return w


def screen_page(c, n, total, section, fn, title, who, what):
    header(c, section, f"{n} / {total}"); c.setFillColor(INK); c.setFont(BOLD, 17); c.drawString(M, H - 62, title)
    iw = 530; ih = iw * 810 / 1440; ix, iy = M, H - 74 - ih; c.setFillColor(colors.HexColor("#c8cdd4")); c.rect(ix - 1.5, iy - 1.5, iw + 3, ih + 3, fill=1, stroke=0); c.drawImage(os.path.join(SHOTS, fn + ".png"), ix, iy, iw, ih)
    rx, rw = M + iw + 22, W - 2 * M - iw - 22; w = chip(c, "WHO SEES IT", rx, H - 66); c.setFillColor(MUTED); c.setFont(REG, 9.2); c.drawString(rx + w + 8, H - 65, who[:44])
    c.setFillColor(NAVY); c.setFont(BOLD, 10.5); c.drawString(rx, H - 92, "What this screen does"); paras(c, what, rx, H - 100, rw)
    by = 40; bh = iy - 14 - by; c.setStrokeColor(LINE); c.setFillColor(colors.HexColor("#fcfcfc")); c.roundRect(M, by, iw, bh, 5, fill=1, stroke=1)
    c.setFillColor(MUTED); c.setFont(BOLD, 8.5); c.drawString(M + 10, by + bh - 14, "COMMENTS AND SUGGESTIONS FROM TEAMMATES")
    c.setStrokeColor(colors.HexColor("#e6e6e6"))
    for k in range(1, int((bh - 26) // 22) + 1): c.line(M + 10, by + bh - 20 - 22 * k, M + iw - 10, by + bh - 20 - 22 * k)
    c.showPage()


def cover(c, total):
    c.setFillColor(NAVY); c.rect(0, H - 120, W, 120, fill=1, stroke=0); lg = os.path.join(ROOT, "static", "logo.png")
    if os.path.exists(lg): c.setFillColor(colors.white); c.roundRect(W / 2 - 95, H - 200, 190, 190, 14, fill=1, stroke=0); c.drawImage(lg, W / 2 - 88, H - 193, 176, 176, mask="auto")
    c.setFillColor(colors.white); c.setFont(BOLD, 30); c.drawCentredString(W / 2, H - 78, "FaceVeda") if not os.path.exists(lg) else None
    c.setFillColor(INK); c.setFont(BOLD, 26); c.drawCentredString(W / 2, H - 250, "Screen guide"); c.setFont(REG, 14); c.setFillColor(MUTED); c.drawCentredString(W / 2, H - 274, "What the platform does today, screen by screen")
    para = Paragraph("FaceVeda is a three-level web platform (admin, doctor, patient). Patients scan their face from three angles each week. The scan splits the face into five zones and counts spots in each. "
                     "The zones are linked to body areas using <b>Ayurveda and Traditional Chinese Medicine face maps, shown as traditional and unproven, never as a diagnosis</b>. "
                     "Doctors get patient records, availability charts and notes; admins get an overview and a master calendar. It is a college research prototype.", P(11.5, 17, INK, alignment=1))
    w, h = para.wrap(560, 400); para.drawOn(c, (W - 560) / 2, H - 300 - h)
    c.setFont(REG, 10); c.setFillColor(MUTED); c.drawCentredString(W / 2, 70, f"{total - 3} screens  |  screenshots use demo data (no real patients)  |  prepared {datetime.date.today():%d %b %Y}")
    c.drawCentredString(W / 2, 54, "Please write comments in the box on each page and send the document back."); c.showPage()


def overview(c, n, total):
    header(c, "Overview", f"{n} / {total}"); c.setFillColor(INK); c.setFont(BOLD, 17); c.drawString(M, H - 62, "The platform at a glance")
    colw = (W - 2 * M - 24) / 2; x1, x2 = M, M + colw + 24; y = H - 84
    c.setFillColor(NAVY); c.setFont(BOLD, 11); c.drawString(x1, y, "Who uses it"); rows = [["Role", "What they can do"],
        [Paragraph("<b>Patient</b>", P(9)), Paragraph("Registers, fills a health form, scans their face (front, left, right), sees zone insights and progress, books visits, reads doctor notes, can switch doctor.", P(9))],
        [Paragraph("<b>Doctor</b>", P(9)), Paragraph("Sets weekly availability, sees their patients' full records, scan trends and appointments, writes notes the patient can read.", P(9))],
        [Paragraph("<b>Admin</b>", P(9)), Paragraph("Creates doctors, sees every doctor, patient and appointment, the master calendar and the email log.", P(9))]]
    t = Table(rows, colWidths=[50, colw - 50]); t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTNAME", (0, 0), (-1, 0), BOLD), ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)])); _, th = t.wrap(colw, 400); t.drawOn(c, x1, y - 8 - th); y2 = y - 8 - th - 22
    c.setFillColor(NAVY); c.setFont(BOLD, 11); c.drawString(x1, y2, "Patient journey")
    steps = ["Register", "Health form", "First scan: front + left + right", "Pick a doctor (ranked from the scan)", "Weekly scans, progress dashboard, reminders", "Book visits; read the doctor's notes; switch doctor if needed"]
    yy = y2 - 12
    for i, s in enumerate(steps, 1):
        c.setFillColor(ORANGE); c.circle(x1 + 8, yy - 4, 8, fill=1, stroke=0); c.setFillColor(colors.white); c.setFont(BOLD, 9); c.drawCentredString(x1 + 8, yy - 7, str(i)); c.setFillColor(INK); c.setFont(REG, 10); c.drawString(x1 + 24, yy - 7, s); yy -= 24
    c.setFillColor(NAVY); c.setFont(BOLD, 11); c.drawString(x2, y, "Labels you will see in the app")
    leg = [["Traditional link", "From Ayurveda / TCM face maps. Not confirmed by clinical studies."], ["Traditional + partial modern support", "Traditional link that also has some clinical support (chin and jaw with hormonal health)."],
           ["Well established", "Supported by dermatology, for example scarring from untreated acne."], ["Simulated", "Comes from a synthetic population, not from real patients."],
           ["Low reliability in this zone", "The scan finds few real lesions in that zone (the nose)."], ["On track / Due now / Overdue", "Weekly scan status (due at 7 days, overdue after 10)."], ["Test mode", "Emails are recorded but not sent until real email is configured."]]
    t2 = Table([[Paragraph(f"<b>{a}</b>", P(8.6)), Paragraph(b, P(8.6))] for a, b in leg], colWidths=[112, colw - 112]); t2.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (0, -1), SOFT), ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]))
    _, h2 = t2.wrap(colw, 400); t2.drawOn(c, x2, y - 8 - h2); y3 = y - 8 - h2 - 22
    c.setFillColor(NAVY); c.setFont(BOLD, 11); c.drawString(x2, y3, "How the scan works"); steps2 = ["Photo is cut to the face; the face is parsed into skin, nose, brows, eyes, lips, hair.", "Spots are proposed, then a trained filter keeps only those that look like real acne-type lesions.",
        "Spots are counted per zone and compared by density; the result is matched with the health form."]
    paras(c, steps2, x2, y3 - 8, colw, 9.2); c.showPage()


def status_page(c, n, total):
    header(c, "Status", f"{n} / {total}"); c.setFillColor(INK); c.setFont(BOLD, 17); c.drawString(M, H - 62, "What is measured, simulated and not proven today"); colw = (W - 2 * M - 40) / 3; y = H - 92
    cols = [("Measured", colors.HexColor("#1f6b24"), [f"Scan accuracy was measured on {ACC.get('photos', 555)} expert-labelled photos of different people (person-grouped cross-validation).",
            f"Before filtering: found {pct(ua.get('recall', .86))} of real lesions, but only {pct(ua.get('precision', .06))} of spots were real; right most-affected zone in {pct(ua.get('agree', .28))} of photos.",
            f"After the trained filter: {pct(fa.get('recall', .53))} found, {pct(fa.get('precision', .34))} of spots real, right most-affected zone in {pct(fa.get('agree', .48))} (guessing: 20%).", "Weakest zone: the nose (about 11% of lesions found), flagged in the app.",
            "21 automated tests cover roles and access, booking without double bookings, doctor switching, reminders, progress and the insight rules."]),
            ("Simulated", colors.HexColor("#8a5a00"), ["No real dataset links face patterns to later disease, so a synthetic population was generated from stated assumptions, using the scan's measured noise.",
            f"If the face map had no effect, zone data added {gain('null'):+.3f} AUC. With an assumed moderate effect it added only {gain('moderate'):+.3f}.", "A real study would need about 3,000 people to detect a moderate link for digestive or stress outcomes.",
            "The in-app Simulated future outlook comes from this and is labelled as a simulation."]),
            ("Not proven", colors.HexColor("#a82e22"), ["That face zones relate to body organs or to later disease. Everything linking zones to organs is traditional (Ayurveda / TCM) and shown as such.", "The conditions listed under If this is not addressed are real conditions of that body area, listed so a doctor can check; the link from facial spots is unproven.",
            "Not a medical device: it needs HTTPS, audit logging, consent and retention rules and clinician review of the wording before real patients."])]
    for i, (h, col, items) in enumerate(cols):
        x = M + i * (colw + 20); c.setFillColor(col); c.roundRect(x, y - 4, colw, 22, 5, fill=1, stroke=0); c.setFillColor(colors.white); c.setFont(BOLD, 11); c.drawString(x + 10, y + 3, h); paras(c, items, x, y - 14, colw, 9.4)
    c.setFillColor(MUTED); c.setFont(REG, 9); c.drawString(M, 48, "About the screenshots: they use fictional demo patients and doctors. Photos of faces are not shown, so the annotated scan photos that appear under a real scan are not pictured here.")
    c.drawString(M, 36, "Email is in test mode in these screenshots, so reminders are recorded in the email log but not actually sent."); c.showPage()


def main():
    total = len(SCREENS) + 3; c = canvas.Canvas(OUT, pagesize=landscape(A4)); c.setTitle("FaceVeda Screen Guide"); c.setAuthor("FaceVeda team"); cover(c, total); overview(c, 2, total); n = 3; last = None
    for sec, fn, title, who, what in SCREENS:
        screen_page(c, n, total, sec, fn, title, who, what); n += 1
    status_page(c, n, total); c.save(); print("wrote", OUT, "pages", total, "size KB", os.path.getsize(OUT) // 1024)


if __name__ == "__main__":
    main()
