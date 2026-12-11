# FaceVeda: face wellness platform (research prototype)

> **This branch is part of the Clinderma repository** (`Harsh2517-coder/Clinderma`). It holds the FaceVeda platform, `training/` (local RF-DETR retrain and class-wise scoring) and `face_fusion/` (3D face map from three views). The other Clinderma modules are on the branches listed at the end of this file.

Three-level SaaS (admin -> doctor -> patient). Patients scan their face (front, left, right) weekly; the scan splits the face into five zones and counts spots per zone; zones are linked to body areas using
**Ayurveda and Traditional Chinese Medicine face maps, shown as traditional and unproven, never as a diagnosis**. Doctors get weekly availability charts, patient records and notes; admins get everything plus a master calendar.

**3D face map (three photos on one face):** see [face_fusion/README.md](face_fusion/README.md). Needs a small extra Python environment for MediaPipe (see its Setup); without it scans still work and are counted per photo.

**Integrating the friend's acne detector:** see [HANDOFF_TANAYA.md](HANDOFF_TANAYA.md) and [DETECTOR_INTEGRATION.md](DETECTOR_INTEGRATION.md).

**Watch the overview:** [docs/faceveda_overview.mp4](docs/faceveda_overview.mp4) (about 3 minutes, captioned) | narration script: [docs/video_script.md](docs/video_script.md) | screenshots: [docs/screenshots/](docs/screenshots/)

**Quick start**
```
pip install fastapi uvicorn opencv-python numpy scikit-learn scipy joblib onnxruntime ultralytics pillow
python3 demo_data.py build ~/Downloads/patients_part1 ~/Downloads/patients_part2   # once: scans real photos into data/demo_cache (slow)
python3 seed.py          # large demo: 8 doctors, 36 patients, ~300 scans with stored photos, full calendar (python3 seed.py --quick = small demo without photos)
python3 app.py           # http://127.0.0.1:7890
python3 -m pytest -q     # 21 tests
```
The scan needs the Clinderma V_3 pipeline and its two model files (set `CLINDERMA_V3` to its folder, default `../Clinderma/V_3`).

**Appointments**: patients and doctors can reschedule an upcoming appointment to any free slot of that doctor (the doctor can do it at the last moment if unavailable; the patient is emailed with the reason).
Every move is logged (`appointment_changes`). A booked appointment whose time has passed without being completed shows as **missed** (derived, no extra status). The admin **Analytics** page shows appointments by outcome and week,
attendance, doctor utilisation, patient recovery (from scan trends, aggregate only) and rescheduling.

**Privacy rules (enforced by the server, with tests)**
- Face photos are stored. Only the patient and every doctor that patient has ever had can see them. Admins cannot, including when an admin uses *Change view* to preview a doctor's or patient's screens
  (that preview is read-only and hides photos). Admins see only the number of scans.
- Photos are stored on disk under `data/scan_photos` with owner-only file permissions and served only through an access-checked endpoint. They are **not encrypted at rest** (that needs the `cryptography` package); `data/` is git-ignored.
- The demo uses real patient photos from a local folder. Never commit `data/`; never publish screenshots that show those faces.

**What is measured, what is simulated, what is not proven**
- Measured: scan accuracy per face zone on expert-labelled photos (`models/spot_filter_metrics.json`, `results/spot_filter_cv.json`).
- Simulated: the "future outlook" tiers come from a synthetic population with an assumed face-map link (`risk_sim.py`, `SIMULATION.md`). They describe a method, not reality.
- Not proven: any link between face zones and body organs or later disease.

**Notices**
- `static/css/` (design tokens, layout, components) is adapted from the Satkaam TAP three-level SaaS web UI, an internship project. Confirm you may reuse it before sharing this beyond the team.
- `models/spot_filter.joblib` was trained on the Clinderma labelled acne photos. No photos or patient identifiers are in this repository. Never commit `.env`, `data/` or `results/` logs (they can contain patient filenames).
- Not ready for real patients: needs HTTPS, audit logging, consent and retention rules, and clinician review of the wording.

---

Three roles: **admin** (all doctors, their patients, master calendar) -> **doctor** (own patients, weekly availability chart, upcoming/previous appointments, notes) -> **patient**
(picks a doctor once, fills the intake form, scans their face, books free slots, reads the doctor's notes).

- `app.py` FastAPI + SQLite API (`python3 app.py` -> http://127.0.0.1:7890), `insights.py` knowledge base + zone/intake logic, `seed.py` demo data, `test_core.py` rules (`python3 -m pytest -q`).
- Double booking is prevented by unique partial indexes in the database, not only by checks in code.
- `scan.py` turns photos into per-zone spot counts using the Clinderma V_3 pipeline (set `CLINDERMA_V3` if the folder moves); `static/` is the UI (vanilla JS, Satkaam-style design tokens).
- Patient flow: register -> health form -> first face scan (front + optional left/right) -> doctors ranked from the scan -> pick one. Later the patient can switch doctor; the
  previous doctor keeps read access, the new doctor sees the whole history, and upcoming bookings with the previous doctor are cancelled.
- Run: `python3 seed.py` (demo data; logins are listed at the top of seed.py) then `python3 app.py` -> http://127.0.0.1:7890. Tests: `python3 -m pytest -q`.

## How the indications are produced
Per-zone spot counts are combined with the patient's intake form. Face-zone -> body-system links come from **Traditional Chinese Medicine face mapping and Ayurveda (mukha pariksha)**;
they are shown as *traditional, not clinically validated*, with the modern view next to each. Only the chin/jaw hormonal-metabolic link has partial modern support
(acne severity vs hyperandrogenism / PCOS / insulin resistance). If the patient already reported an issue in the linked system the wording says so and suggests a doctor review.
Output is never a diagnosis. Each screen must show the disclaimer.

## Before real patients
Prototype security only (scrypt hashes, signed cookie). Needs HTTPS, audit logging, backups, consent and retention rules, and a clinician-approved wording review before real use.


## Email reminders (free)
- Weekly scan reminder: sent when a patient's last scan is 7+ days old (at most once per calendar week). Appointment reminder: 24 hours before. Booking confirmation: immediately.
  Patients can switch reminders off on the My progress page. Emails contain no health findings.
- With no `.env`, the platform is in **test mode**: every email is recorded in the Email log (admin menu) with status `dry_run` and nothing is sent.
- To send real emails for free: copy `.env.example` to `.env`, create a Gmail **app password** (Google account > Security > 2-Step Verification > App passwords), and fill in the values. Restart the app.
  A personal Gmail is fine for a demo (about 500 emails a day); a real product should send from its own verified domain.

## Scan accuracy
`eval_accuracy.py` + `eval_report.py` measure the scan against expert-labelled lesions by face zone (results in `results/accuracy_by_zone.json`). `build_spot_dataset.py` and `train_spot_filter.py` train
the filter that keeps only the proposed spots that look like real acne-type lesions. The training data are the Clinderma labelled images and are read, never copied or modified.

## Logo
The FaceVeda logo is `static/logo.png`; `python3 make_logo_assets.py` rebuilds the small monogram and favicon from it. `python3 docs/make_video.py` rebuilds the overview video from `docs/screenshots/`.

## Branches of the Clinderma repository

| Branch | What it holds |
|---|---|
| `main` | Facial preprocessing (v2): MediaPipe face mesh + face parsing to five zones. Code only, no datasets or model files. |
| `V2` | main + `DATASET_COMBINED/` (labelled acne and pigmentation images) + the first version of the `V_3/` pipeline. |
| `V3-preprocess-training` | V2 + the finished `V_3/` pipeline (CLAHE-first preprocessing, spot candidates, tests) + detector training scripts. |
| `patient-preprocessed-first5` | V3-preprocess-training + `patient_preprocessed/`: V_3 face cutouts for the first 5 patients (24 photos). |
| `patient-preprocessed-all` | Same, for all patients 001 to 050 (a few numbers are absent), with `manifest.csv`. |
| `pigmentation` | Pigmentation detection and segmentation: Mask R-CNN (ResNet-50 + FPN) with a Streamlit app. Trained weights `best_model.pth` (Git LFS). |
| `tanaya_prototype` | The full prototype: FastAPI backend + React front end. MediaPipe five zones, RF-DETR acne detection (hosted on Roboflow), GAGS severity score. |
| **face-wellness-platform** (this branch) | FaceVeda (three-role face-wellness platform) + `training/` (local RF-DETR retrain, class-wise scoring) + `face_fusion/` (3D face map from three views). |

## Skin analysis and explainable AI
- `skin_models.py`: Hayashi-style severity grade; season, climate, sex, age and skin-tone watch-points (knowledge-based additive scores, each factor graded by evidence; seasonal studies disagree, so the direction depends on climate); and a trend alert (EWMA residuals + one-sided CUSUM) that flags a flare early and names the zones driving it.
- `xai.py`: explanation of the simulated outlook, changed from plain SHAP in four ways: exact Shapley values over six patient-readable groups, the face-scan share reduced by the scan's measured reliability for that patient, an evidence split (established risk factors vs the unvalidated face-zone link), and a counterfactual on things the patient can change.
- `python3 eval_xai.py` measures all of it (`results/xai_eval.json`). Weights in `skin_models.py` are written from guidance, not learned, because no labelled data exists for season, climate or sex. The explanation explains the simulated model, not the patient's body.
- Intake has two new optional fields: climate and skin tone. Demo patients got placeholder values.
- `causes.py`: "Why might you have these spots?": a ranked list of contributing factors (hormones and PCOS, menstrual cycle, age, medicines, products and friction, stress and sleep, family tendency, climate and season, traditional body-system link). Additive scores from published evidence, not a trained model; a photo cannot prove a cause. `cycle_signal` tests, on the patient's own weekly scans, whether spots rise before the period. `python3 eval_causes.py` measures ranking stability and the power of the cycle test.

## Acne types, the questionnaire and the reasons

Flow: scan, then the acne **types** (comedone, papule, pustule, nodule, cyst), then 8 questions chosen for that mix, then a ranked list of likely contributing factors with the evidence for each.

- `acne_types.py`: the types and the **hard-coded** classification. No type classifier exists yet, so a person in `acne_registry.json` (85 hand-annotated people, pseudonyms only, left/front/right counts; built by `build_registry.py` from the team's Clinderma labels) uses their own table, scaled to the scan's spot count; anyone else gets the detected spot count split by a fixed mix chosen from their sex (a placeholder). ACNE04 has a single class, so it cannot give types. Demo accounts are linked to registry people by `link_registry.py`.
- `questionnaire.py`: the question bank (29 questions with reasons and sources), the selection for any of the 31 combinations of types, and the scoring. `docs/QUESTIONNAIRE_ALL_COMBINATIONS.md` lists every combination (regenerate with `python3 make_catalogue.py`).
- Pages: patients use **Why my acne?**; doctors and admins have the **Acne registry** page to try the questions on any registry person.
- `eval_why.py` writes `results/why_eval.json`: coverage, hand-written textbook cases, behaviour on the registry with random answers, and stability to the weights. There is no label for the true reason, so accuracy cannot be measured.
- The weights are set by hand from published studies (listed in `questionnaire.REFS`; verify before citing). The output is not a diagnosis.

## Design

The look and the user flow are decided in [DESIGN.md](DESIGN.md) (palette, type, layout rules, copy rules, what to avoid). Change a decision there first, then in `static/css/tokens.css`.
