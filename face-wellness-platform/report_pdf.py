"""The patient's downloadable report (PDF): summary, acne types, likely reasons, their answers, where on the face, and progress.
Built from the data the app already stores for the latest scan; nothing here is new analysis.  Needs reportlab."""
import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DEEP, ACCENT, INK, SOFT, HAIR = colors.HexColor("#0d3b52"), colors.HexColor("#1f7a5c"), colors.HexColor("#14283d"), colors.HexColor("#44546a"), colors.HexColor("#c9c4b8")
ZONES = [("forehead", "Forehead"), ("left_cheek", "Left cheek"), ("right_cheek", "Right cheek"), ("nose", "Nose"), ("chin", "Chin and jaw")]
TYPES = [("comedone", "Comedones (blackheads, whiteheads)"), ("papule", "Papules (red bumps)"), ("pustule", "Pustules (pus-filled)"), ("nodule", "Nodules (deep, hard lumps)"), ("cyst", "Cysts (deep, pus-filled)")]
LEVEL = {"likely": "Likely", "possible": "Possible"}


def _t(s):
    """Safe for a built-in PDF font (Latin-1 range) and for Paragraph markup."""
    return escape(str(s if s is not None else "").encode("cp1252", "replace").decode("cp1252"))


def _styles():
    b = dict(fontName="Helvetica", fontSize=9.5, leading=14, textColor=INK, alignment=TA_LEFT)
    return {"body": ParagraphStyle("body", **b), "small": ParagraphStyle("small", **{**b, "fontSize": 8.5, "leading": 12, "textColor": SOFT}),
            "h1": ParagraphStyle("h1", fontName="Times-Bold", fontSize=26, leading=30, textColor=DEEP, spaceAfter=2),
            "h2": ParagraphStyle("h2", fontName="Times-Bold", fontSize=15, leading=19, textColor=DEEP, spaceBefore=16, spaceAfter=6),
            "h3": ParagraphStyle("h3", **{**b, "fontName": "Helvetica-Bold", "fontSize": 10.5, "spaceBefore": 8, "spaceAfter": 2}),
            "quote": ParagraphStyle("quote", fontName="Times-Italic", fontSize=12.5, leading=17, textColor=INK, leftIndent=10, borderPadding=(0, 0, 0, 0)),
            "big": ParagraphStyle("big", fontName="Times-Bold", fontSize=40, leading=42, textColor=DEEP), "cell": ParagraphStyle("cell", **{**b, "fontSize": 9, "leading": 12.5})}


def _table(rows, widths, head=True):
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0, hAlign="LEFT")
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, HAIR), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 0)]
    if head: st += [("LINEBELOW", (0, 0), (-1, 0), 0.9, DEEP)]
    t.setStyle(TableStyle(st)); return t


def build(name, rep, why, series, intake=None):
    """Returns the PDF as bytes.  rep: the latest scan report; why: its saved questionnaire result (or None); series: progress series (oldest first)."""
    S = _styles(); P = lambda text, s="body": Paragraph(text, S[s]); out = []
    when = datetime.fromisoformat(series[-1]["date"]) if series else datetime.now()
    out += [P("FaceVeda", "small"), P("Your skin report", "h1"), P(f"{_t(name)} &nbsp;·&nbsp; scan of {when:%d %B %Y} &nbsp;·&nbsp; downloaded {datetime.now():%d %B %Y}", "small"), Spacer(1, 4), HRFlowable(width="100%", thickness=1.2, color=DEEP, spaceAfter=6)]

    # 1. summary
    prof = (rep.get("acne_types") or {}).get("profile") or {}; ch = None
    if len(series) > 1 and series[-2]["total"]: ch = round(100 * (series[-1]["total"] - series[-2]["total"]) / series[-2]["total"])
    delta = "This is your starting point." if ch is None else f"{abs(ch)}% {'fewer' if ch < 0 else 'more'} than your previous scan." if ch else "The same as your previous scan."
    out += [P("1. Summary", "h2"), Table([[P(str(rep.get("total_spots", 0)), "big"), [P("<b>spots found</b>"), P(_t(delta), "small"), P(_t(prof.get("text", "")) + ("." if prof.get("text") else ""), "body")]]], colWidths=[34 * mm, None], hAlign="LEFT", style=[("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)])]
    if why and why.get("summary"): out += [Spacer(1, 6), P(_t(why["summary"]), "quote")]
    out += [Spacer(1, 4), P(_t(rep.get("summary", "")), "small")]
    if rep.get("suggest_appointment"): out += [Spacer(1, 4), P("<b>We suggest a doctor looks at this scan.</b> You can book a visit in the Visits section of FaceVeda.")]

    # 2. kind of acne
    at = rep.get("acne_types")
    if at and prof:
        c, sh = prof["counts"], prof["shares"]; rows = [[P("<b>Type</b>", "cell"), P("<b>Spots</b>", "cell"), P("<b>Share</b>", "cell")]] + [[P(_t(l), "cell"), P(str(c[k]), "cell"), P(f"{round(sh[k] * 100)}%", "cell")] for k, l in TYPES]
        out += [P("2. What kind of acne it is", "h2"), _table(rows, [95 * mm, 25 * mm, 25 * mm])]
        vrows = [[P("<b>Side of face</b>", "cell")] + [P(f"<b>{_t(l.split(' ')[0])}</b>", "cell") for _, l in TYPES]] + [[P(lbl, "cell")] + [P(str((at["views"].get(v) or {}).get(k, 0)), "cell") for k, _ in TYPES] for v, lbl in (("left", "Left"), ("front", "Front"), ("right", "Right"))]
        out += [Spacer(1, 8), _table(vrows, [34 * mm] + [22 * mm] * 5)]
        out += [P("The mix of types comes from an automatic detector that looks at your photos. In our check on held-out photos it named the main type correctly about 6 times in 10, so treat the split as a guide." if (at.get("source") or {}).get("kind") == "model"
                else "The type of each spot comes from fixed reference tables for now, not from a classifier that looks at your photos. Treat the split as a guide.", "small")]

    # 3. reasons
    out.append(P("3. Why it may be happening", "h2"))
    if why:
        out.append(P(_t(why.get("headline", ""))))
        for n in why.get("notes", []): out.append(P(f"<b>{'Important: ' if n.get('kind') == 'urgent' else 'Note: '}</b>{_t(n['text'])}"))
        for i, d in enumerate(why.get("drivers", []), 1):
            bl = "".join(f"<br/>&bull; {_t(b['text'])}" for b in d.get("because", []))
            out.append(KeepTogether([P(f"{i}. {_t(d['label'])} &nbsp;<font color='#1f7a5c'>{LEVEL.get(d['level'], _t(d['level']))}</font>", "h3"), P(f"<font color='#44546a'>Why:</font>{bl}", "cell"), Spacer(1, 2),
                                     P(f"<b>How to check:</b> {_t(d.get('how_to_check', ''))}", "cell"), P(f"Evidence: {_t(d.get('evidence', ''))}", "small")]))
        if why.get("body_systems"): out += [P("Body areas a doctor may look at", "h3")] + [P(f"&bull; <b>{_t(b['system'])}</b> ({_t(b['evidence'])})", "cell") for b in why["body_systems"]]
    else: out.append(P("The questions have not been answered for this scan yet. Answer them in the Results section of FaceVeda to see the likely reasons here."))

    # 4. answers
    if why and why.get("answer_list"):
        rows = [[P("<b>Question</b>", "cell"), P("<b>Your answer</b>", "cell")]] + [[P(_t(x["q"]), "cell"), P(_t(x["a"]), "cell")] for x in why["answer_list"]]
        out += [P("4. What you answered", "h2"), _table(rows, [95 * mm, 70 * mm])]

    # 5. where on the face
    zs, zc = rep.get("zone_share") or {}, rep.get("zone_counts") or {}
    rows = [[P("<b>Zone</b>", "cell"), P("<b>Spots</b>", "cell"), P("<b>Share of spot density</b>", "cell")]] + [[P(l, "cell"), P(str(zc.get(k, 0)), "cell"), P(f"{round(zs.get(k, 0) * 100)}%", "cell")] for k, l in ZONES]
    out += [P("5. Where on your face", "h2"), _table(rows, [60 * mm, 30 * mm, 50 * mm])]
    fs = rep.get("findings") or []
    if fs: out += [P("Traditional face map", "h3"), P("Traditional medicine links face zones to body areas. This is not proven by modern studies. It is listed so you can discuss it with a doctor.", "small")] + [P(f"&bull; <b>{_t(f['label'])}</b> ({f['spots']} spots): {_t(f.get('modern', ''))}", "cell") for f in fs]

    # 6. progress
    if len(series) > 1:
        rows = [[P("<b>Date</b>", "cell"), P("<b>Spots</b>", "cell"), P("<b>Change</b>", "cell")]]
        for i in range(len(series) - 1, max(-1, len(series) - 9), -1):
            p, q = series[i], series[i - 1] if i else None; d = round(100 * (p["total"] - q["total"]) / q["total"]) if q and q["total"] else None
            rows.append([P(f"{datetime.fromisoformat(p['date']):%d %b %Y}", "cell"), P(str(p["total"]), "cell"), P("-" if d is None else f"{d:+d}%", "cell")])
        out += [P("6. Your last scans", "h2"), _table(rows, [50 * mm, 30 * mm, 30 * mm]), P("Spot counts depend on light, distance and camera. Compare scans taken in similar conditions.", "small")]

    # 7. limits
    out += [P("7. What this report cannot tell you", "h2"), P(_t((why or {}).get("caveat") or "Acne usually has several causes at once."), "small"), Spacer(1, 3),
            P(_t(rep.get("disclaimer", "")) or "This is a screening aid, not a diagnosis. Please talk to a doctor about what it means for you.", "small")]

    buf = io.BytesIO()
    def foot(c, d):
        c.saveState(); c.setFont("Helvetica", 8); c.setFillColor(SOFT); c.drawString(18 * mm, 10 * mm, f"FaceVeda  ·  {name}"); c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {d.page}"); c.restoreState()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm, title=f"FaceVeda skin report: {name}", author="FaceVeda").build(out, onFirstPage=foot, onLaterPages=foot)
    return buf.getvalue()
