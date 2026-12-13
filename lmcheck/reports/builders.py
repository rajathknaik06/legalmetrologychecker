"""PDF (ReportLab) and DOCX (python-docx) compliance reports."""
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, KeepTogether

DISCLAIMER = ("This report is produced by an automated pre-screening tool (OCR + rule engine) and does not by itself constitute a legal finding. "
              "Declarations, measurements and verdicts must be verified by an authorised Legal Metrology Officer against the physical package "
              "and the current Gazette text of the Legal Metrology (Packaged Commodities) Rules, 2011.")
STATUS_TXT = {"PASS": "PASS", "FAIL": "FAIL", "WARN": "WARNING", "REVIEW": "REVIEW", "NA": "N/A"}
VERDICT_TXT = {"COMPLIANT": "COMPLIANT", "NON_COMPLIANT": "NON-COMPLIANT", "NEEDS_REVIEW": "NEEDS REVIEW"}
RL_COL = {"PASS": colors.HexColor("#1e8449"), "FAIL": colors.HexColor("#c0392b"), "WARN": colors.HexColor("#d68910"),
          "REVIEW": colors.HexColor("#2874a6"), "NA": colors.HexColor("#7f8c8d"),
          "COMPLIANT": colors.HexColor("#1e8449"), "NON_COMPLIANT": colors.HexColor("#c0392b"), "NEEDS_REVIEW": colors.HexColor("#d68910")}


def safe(s):
    return str(s or "").replace("\u20b9", "Rs.").encode("latin-1", "replace").decode("latin-1")


def summary_rows(scan):
    ex = scan.extracted or {}
    mrp, nq, dt, mf, care = ex.get("mrp", {}), ex.get("net_quantity", {}), ex.get("dates", {}), ex.get("manufacturer", {}), ex.get("care", {})
    return [
        ("MRP", (f"Rs. {mrp.get('amount')}" if mrp.get("found") else "not found")),
        ("Net quantity", (f"{nq.get('value_str')} {nq.get('unit_raw')}" if nq.get("found") else "not found")),
        ("Month/year of manufacture", dt.get("mfg", {}).get("date") or "not found"),
        ("Manufacturer / packer / importer", (mf.get("block") or "not found")[:140]),
        ("Consumer care", ", ".join((care.get("phones") or [])[:1] + (care.get("emails") or [])[:1]) or "not found"),
        ("Country of origin", ex.get("country_of_origin", {}).get("value") or "-"),
    ]


def detail_rows(scan):
    return [("Report reference", scan.reference), ("Date / time", scan.created_at.strftime("%d %b %Y, %H:%M")),
            ("Product", scan.product.name), ("Brand", scan.product.brand or "-"), ("Category", scan.product.get_category_display()),
            ("Inspection location", scan.location or "-"), ("Inspector", scan.inspector.get_full_name() or scan.inspector.username if scan.inspector else "-"),
            ("Source", scan.get_source_type_display()), ("Imported / perishable", f"{'Yes' if scan.is_imported else 'No'} / {'Yes' if scan.perishable else 'No'}"),
            ("OCR engine / mean confidence", f"{scan.ocr_backend or '-'} / {scan.ocr_confidence:.0f}%")]


# ------------------------------------------------------------------ PDF
def build_pdf(scan):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=16 * mm,
                            title=f"Compliance report {scan.reference}")
    ss = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=ss["BodyText"], fontSize=8, leading=10)
    cell = ParagraphStyle("cell", parent=ss["BodyText"], fontSize=8, leading=10)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=colors.HexColor("#0b3c5d"), spaceBefore=8, spaceAfter=4)
    story = [Paragraph("Legal Metrology (Packaged Commodities) Rules, 2011", ParagraphStyle("t0", parent=ss["Normal"], fontSize=9, textColor=colors.grey)),
             Paragraph("Label Compliance Report", ParagraphStyle("t1", parent=ss["Title"], alignment=0, textColor=colors.HexColor("#0b3c5d"), fontSize=22, spaceAfter=6))]
    vt = Table([[Paragraph(f"<b>VERDICT: {VERDICT_TXT[scan.status]}</b>", ParagraphStyle("v", parent=ss["Normal"], textColor=colors.white, fontSize=13)),
                 Paragraph(f"Compliance score {scan.score}% &nbsp;|&nbsp; {scan.fail_count} violation(s) &nbsp;|&nbsp; {scan.warn_count} to review",
                           ParagraphStyle("v2", parent=ss["Normal"], textColor=colors.white, fontSize=9))]], colWidths=[75 * mm, 105 * mm])
    vt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), RL_COL[scan.status]), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story += [vt, Spacer(1, 6)]

    t = Table([[Paragraph(f"<b>{safe(k)}</b>", cell), Paragraph(safe(v), cell)] for k, v in detail_rows(scan)], colWidths=[55 * mm, 125 * mm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef3f7"))]))
    story += [Paragraph("Scan details", h2), t]

    fails = [c for c in scan.checks.all() if c.effective_status == "FAIL"]
    story.append(Paragraph("Violation summary", h2))
    if fails:
        for c in fails:
            story.append(Paragraph(f"&bull; <b>{c.rule_id} {safe(c.title)}</b> ({safe(c.ref)}): {safe(c.override_note or c.message)}", small))
    else:
        story.append(Paragraph("No violations detected by the automated checks.", small))

    story.append(Paragraph("Detailed checks", h2))
    rows = [[Paragraph("<b>ID</b>", cell), Paragraph("<b>Requirement</b>", cell), Paragraph("<b>Reference</b>", cell), Paragraph("<b>Result</b>", cell), Paragraph("<b>Finding</b>", cell)]]
    for c in scan.checks.all():
        st = c.effective_status
        msg = safe(c.message) + (f"<br/><i>Inspector ({c.get_override_status_display()}): {safe(c.override_note)}</i>" if c.override_status else "")
        rows.append([Paragraph(c.rule_id, cell), Paragraph(safe(c.title), cell), Paragraph(safe(c.ref), cell),
                     Paragraph(f'<font color="{RL_COL[st].hexval().replace("0x", "#")}"><b>{STATUS_TXT[st]}</b></font>', cell), Paragraph(msg, cell)])
    # header text must be white
    for i in range(5):
        rows[0][i] = Paragraph(f'<font color="white"><b>{["ID", "Requirement", "Reference", "Result", "Finding"][i]}</b></font>', cell)
    ct = Table(rows, colWidths=[15 * mm, 42 * mm, 27 * mm, 20 * mm, 76 * mm], repeatRows=1)
    ct.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3c5d")), ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f8fa")])]))
    story.append(ct)

    story.append(Paragraph("Declarations extracted from the label", h2))
    st = Table([[Paragraph(f"<b>{k}</b>", cell), Paragraph(safe(v), cell)] for k, v in summary_rows(scan)], colWidths=[55 * mm, 125 * mm])
    st.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef3f7"))]))
    story.append(st)

    def img_flow(path, width_mm, caption):
        try:
            from PIL import Image as PILImage
            w, h = PILImage.open(path).size
            wd = width_mm * mm
            return KeepTogether([RLImage(path, width=wd, height=wd * h / w, kind="proportional"), Paragraph(safe(caption), small)])
        except Exception:
            return None

    story.append(Paragraph("Photographic evidence", h2))
    shown = False
    if scan.annotated:
        f = img_flow(scan.annotated.path, 120, "Annotated scan (green = pass, red = fail, amber = warning, blue = review)")
        if f: story.append(f); shown = True
    elif scan.image:
        f = img_flow(scan.image.path, 120, "Submitted label image")
        if f: story.append(f); shown = True
    for ev in scan.evidence.all():
        f = img_flow(ev.image.path, 80, ev.caption or "Supporting evidence")
        if f: story.append(Spacer(1, 4)); story.append(f); shown = True
    if not shown:
        story.append(Paragraph("No images attached.", small))

    if scan.notes:
        story += [Paragraph("Inspector notes", h2), Paragraph(safe(scan.notes).replace("\n", "<br/>"), small)]
    story += [Spacer(1, 14), Table([[Paragraph("Inspector signature: ______________________", small), Paragraph("Date: ______________", small)]], colWidths=[110 * mm, 70 * mm]),
              Spacer(1, 8), Paragraph(f"<i>{DISCLAIMER}</i>", small)]

    def footer(canvas, d):
        canvas.saveState(); canvas.setFont("Helvetica", 7.5); canvas.setFillColor(colors.grey)
        canvas.drawString(15 * mm, 9 * mm, f"{scan.reference}  |  Legal Metrology Compliance Checker")
        canvas.drawRightString(195 * mm, 9 * mm, f"Page {d.page}"); canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


# ------------------------------------------------------------------ DOCX (editable)
def build_docx(scan):
    d = Document()
    for s in d.sections:
        s.left_margin = s.right_margin = Cm(1.8); s.top_margin = s.bottom_margin = Cm(1.6)
    d.styles["Normal"].font.name = "Calibri"; d.styles["Normal"].font.size = Pt(10)
    d.add_paragraph("Legal Metrology (Packaged Commodities) Rules, 2011").runs[0].font.color.rgb = RGBColor(120, 120, 120)
    d.add_heading("Label Compliance Report", 0)
    p = d.add_paragraph(); r = p.add_run(f"VERDICT: {VERDICT_TXT[scan.status]}"); r.bold = True; r.font.size = Pt(14)
    r.font.color.rgb = {"COMPLIANT": RGBColor(30, 132, 73), "NON_COMPLIANT": RGBColor(192, 57, 43), "NEEDS_REVIEW": RGBColor(214, 137, 16)}[scan.status]
    p.add_run(f"   Score {scan.score}%  |  {scan.fail_count} violation(s)  |  {scan.warn_count} to review")

    d.add_heading("Scan details", 2)
    t = d.add_table(rows=0, cols=2); t.style = "Light Grid Accent 1"
    for k, v in detail_rows(scan):
        c = t.add_row().cells; c[0].text, c[1].text = k, str(v)

    d.add_heading("Violation summary", 2)
    fails = [c for c in scan.checks.all() if c.effective_status == "FAIL"]
    if fails:
        for c in fails:
            d.add_paragraph(f"{c.rule_id} {c.title} ({c.ref}): {c.override_note or c.message}", style="List Bullet")
    else:
        d.add_paragraph("No violations detected by the automated checks.")

    d.add_heading("Detailed checks", 2)
    t = d.add_table(rows=1, cols=5); t.style = "Light Grid Accent 1"
    for i, h in enumerate(["ID", "Requirement", "Reference", "Result", "Finding"]):
        t.rows[0].cells[i].text = h
    for c in scan.checks.all():
        cells = t.add_row().cells
        cells[0].text, cells[1].text, cells[2].text = c.rule_id, c.title, c.ref
        cells[3].text = STATUS_TXT[c.effective_status]
        cells[4].text = c.message + (f" [Inspector: {c.get_override_status_display()} - {c.override_note}]" if c.override_status else "")

    d.add_heading("Declarations extracted from the label", 2)
    t = d.add_table(rows=0, cols=2); t.style = "Light Grid Accent 1"
    for k, v in summary_rows(scan):
        c = t.add_row().cells; c[0].text, c[1].text = k, str(v)

    d.add_heading("Photographic evidence", 2)
    imgs = ([scan.annotated.path] if scan.annotated else [scan.image.path] if scan.image else []) + [e.image.path for e in scan.evidence.all()]
    for i, pth in enumerate(imgs):
        try:
            d.add_picture(pth, width=Cm(11 if i == 0 else 7)); d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.LEFT
        except Exception:
            d.add_paragraph(f"(image could not be embedded: {Path(pth).name})")
    if scan.notes:
        d.add_heading("Inspector notes", 2); d.add_paragraph(scan.notes)
    d.add_paragraph("\nInspector signature: ______________________        Date: ______________")
    p = d.add_paragraph(DISCLAIMER); p.runs[0].italic = True; p.runs[0].font.size = Pt(8)
    out = BytesIO(); d.save(out)
    return out.getvalue()
