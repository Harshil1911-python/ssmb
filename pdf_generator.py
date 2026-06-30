"""
pdf_generator.py – ReportLab PDF Biodata
Marriage Bureau Management Software | Serenia Tech
"""

import io, os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, Image as RLImage
)
from reportlab.pdfgen import canvas
from database import get_setting
from utils import cm_to_ft, calc_age

UPLOAD_ROOT = os.path.join(os.path.dirname(__file__), "uploads")


def _brand_color():
    hex_c = get_setting("primary_color", "#c0392b").lstrip("#")
    r, g, b = [int(hex_c[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return colors.Color(r, g, b)


class _WatermarkCanvas(canvas.Canvas):
    def __init__(self, *args, bureau_name="", **kwargs):
        super().__init__(*args, **kwargs)
        self._bureau = bureau_name

    def showPage(self):
        self._watermark()
        self._footer()
        super().showPage()

    def _watermark(self):
        self.saveState()
        self.setFont("Helvetica", 48)
        self.setFillGray(0.93)
        self.translate(A4[0] / 2, A4[1] / 2)
        self.rotate(45)
        self.drawCentredString(0, 0, self._bureau)
        self.restoreState()

    def _footer(self):
        self.saveState()
        self.setFont("Helvetica", 7)
        self.setFillGray(0.5)
        txt = f"{self._bureau}  •  Generated {datetime.now().strftime('%d %b %Y')}  •  Powered by Serenia Tech"
        self.drawCentredString(A4[0] / 2, 16, txt)
        self.restoreState()


def generate_biodata_pdf(profile: dict) -> bytes:
    bureau  = get_setting("bureau_name", "Citylight Sindhi Samaj")
    address = get_setting("bureau_address", "Surat, Gujarat")
    phone   = get_setting("bureau_phone", "")
    email_s = get_setting("bureau_email", "")
    brand   = _brand_color()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            rightMargin=1.8*cm, leftMargin=1.8*cm,
                            topMargin=2.5*cm, bottomMargin=2*cm)

    title_s = ParagraphStyle("T", fontSize=20, fontName="Helvetica-Bold",
                              textColor=brand, alignment=TA_CENTER, spaceAfter=2)
    sub_s   = ParagraphStyle("S", fontSize=10, fontName="Helvetica",
                              textColor=colors.HexColor("#555555"), alignment=TA_CENTER, spaceAfter=4)
    sec_s   = ParagraphStyle("Sec", fontSize=10, fontName="Helvetica-Bold",
                              textColor=colors.white, spaceAfter=2, spaceBefore=8)
    lbl_s   = ParagraphStyle("L", fontSize=9, fontName="Helvetica-Bold",
                              textColor=colors.HexColor("#444444"))
    val_s   = ParagraphStyle("V", fontSize=9, fontName="Helvetica",
                              textColor=colors.HexColor("#222222"))
    note_s  = ParagraphStyle("N", fontSize=8, fontName="Helvetica-Oblique",
                              textColor=colors.HexColor("#666666"), alignment=TA_CENTER)

    def sec_hdr(text):
        t = Table([[Paragraph(f"  {text}", sec_s)]], colWidths=[doc.width])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0,0),(-1,-1), brand),
            ("BOTTOMPADDING", (0,0),(-1,-1), 5),
            ("TOPPADDING", (0,0),(-1,-1), 5),
        ]))
        return t

    def row(label, value):
        if not value:
            return None
        return [Paragraph(label, lbl_s), Paragraph(str(value), val_s)]

    def info_tbl(rows):
        data = [r for r in rows if r]
        if not data:
            return Spacer(1, 0.1*cm)
        t = Table(data, colWidths=[5*cm, doc.width-5*cm])
        t.setStyle(TableStyle([
            ("VALIGN", (0,0),(-1,-1), "TOP"),
            ("BOTTOMPADDING", (0,0),(-1,-1), 4),
            ("TOPPADDING", (0,0),(-1,-1), 2),
            ("LINEBELOW", (0,0),(-1,-1), 0.25, colors.HexColor("#EEEEEE")),
        ]))
        return t

    story = []

    # ── Header ────────────────────────────────────────────────
    logo_name = get_setting("bureau_logo", "")
    logo_path = os.path.join(UPLOAD_ROOT, "logos", logo_name) if logo_name else None
    if logo_path and os.path.isfile(logo_path):
        try:
            story.append(RLImage(logo_path, width=2.2*cm, height=2.2*cm))
        except Exception:
            pass
    story.append(Paragraph(bureau, title_s))
    story.append(Paragraph(address, sub_s))
    if phone:
        story.append(Paragraph(f"Ph: {phone}  |  Email: {email_s}", sub_s))
    story.append(HRFlowable(width="100%", thickness=2, color=brand, spaceAfter=6))

    gender_label = "GROOM" if profile.get("gender") == "Male" else "BRIDE"
    story.append(Paragraph(f"Matrimonial Biodata — {gender_label}", title_s))
    story.append(Paragraph(f"Profile ID: {profile.get('profile_id','')}", sub_s))
    story.append(Spacer(1, 0.3*cm))

    # ── Photo ─────────────────────────────────────────────────
    photo_file = profile.get("profile_photo")
    if photo_file:
        photo_path = os.path.join(UPLOAD_ROOT, "photos", photo_file)
        if os.path.exists(photo_path):
            try:
                img = RLImage(photo_path, width=4*cm, height=5*cm)
                story.append(Table([[img, ""]], colWidths=[4.5*cm, doc.width-4.5*cm]))
            except Exception:
                pass

    # ── Personal ──────────────────────────────────────────────
    full_name = f"{profile.get('first_name','')} {profile.get('last_name','')}".strip()
    age = calc_age(profile.get("birth_date",""), profile.get("birth_year"))
    height_disp = f"{cm_to_ft(profile.get('height_cm'))} ({profile.get('height_cm')} cm)" if profile.get("height_cm") else None

    story.append(sec_hdr("Personal Details"))
    story.append(info_tbl([
        row("Full Name",      full_name),
        row("Date of Birth",  profile.get("birth_date")),
        row("Age",            f"{age} Years" if age else None),
        row("Birth Place",    profile.get("birth_place")),
        row("Birth Time",     profile.get("birth_time")),
        row("Marital Status", profile.get("marital_status")),
        row("Height",         height_disp),
        row("Weight",         f"{profile.get('weight_kg')} Kg" if profile.get("weight_kg") else None),
        row("Blood Group",    profile.get("blood_group")),
        row("Complexion",     profile.get("complexion")),
        row("Diet",           profile.get("diet")),
    ]))

    # ── Religion ──────────────────────────────────────────────
    story.append(sec_hdr("Religion & Astrology"))
    story.append(info_tbl([
        row("Religion",   profile.get("religion")),
        row("Caste",      profile.get("caste")),
        row("Sub-Caste",  profile.get("sub_caste")),
        row("Gotra",      profile.get("gotra")),
        row("Rashi",      profile.get("rashi")),
        row("Nakshatra",  profile.get("nakshatra")),
        row("Manglik",    profile.get("manglik")),
    ]))

    # ── Education ─────────────────────────────────────────────
    story.append(sec_hdr("Education & Career"))
    story.append(info_tbl([
        row("Education",       profile.get("education")),
        row("Specialization",  profile.get("education_detail")),
        row("Institution",     profile.get("institution")),
        row("Occupation",      profile.get("occupation")),
        row("Designation",     profile.get("occupation_detail")),
        row("Employer",        profile.get("employer")),
        row("Annual Income",   profile.get("annual_income")),
        row("Business Type",   profile.get("business_type")),
    ]))

    # ── Family ────────────────────────────────────────────────
    story.append(sec_hdr("Family Details"))
    story.append(info_tbl([
        row("Father's Name",       profile.get("father_name")),
        row("Father's Occupation", profile.get("father_occupation")),
        row("Mother's Name",       profile.get("mother_name")),
        row("Brothers",            f"{profile.get('brothers',0)} ({profile.get('brothers_married',0)} Married)"),
        row("Sisters",             f"{profile.get('sisters',0)} ({profile.get('sisters_married',0)} Married)"),
        row("Family Type",         profile.get("family_type")),
        row("Family Values",       profile.get("family_values")),
        row("Native Place",        profile.get("native_place")),
    ]))

    # ── Contact ───────────────────────────────────────────────
    story.append(sec_hdr("Contact & Address"))
    story.append(info_tbl([
        row("Mobile",   profile.get("mobile")),
        row("WhatsApp", profile.get("whatsapp")),
        row("City",     profile.get("city")),
        row("State",    profile.get("state")),
        row("Address",  profile.get("address")),
    ]))

    # ── Expectations ──────────────────────────────────────────
    exp_parts = []
    if profile.get("expected_age_min") and profile.get("expected_age_max"):
        exp_parts.append(f"Age: {profile['expected_age_min']}–{profile['expected_age_max']} Yrs")
    if profile.get("expected_education"):
        exp_parts.append(f"Education: {profile['expected_education']}")
    if profile.get("expected_city"):
        exp_parts.append(f"City: {profile['expected_city']}")
    if profile.get("partner_expectations"):
        exp_parts.append(profile["partner_expectations"])
    if exp_parts:
        story.append(sec_hdr("Partner Expectations"))
        story.append(Paragraph("  •  ".join(exp_parts), val_s))

    # ── About ─────────────────────────────────────────────────
    if profile.get("about_me"):
        story.append(sec_hdr("About Me"))
        story.append(Paragraph(profile["about_me"], val_s))

    # ── Footer ────────────────────────────────────────────────
    story.append(Spacer(1, 0.4*cm))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#DDDDDD"), spaceAfter=4))
    story.append(Paragraph(
        f"This biodata is confidential and for matrimonial purposes only. Contact {bureau} for details.",
        note_s))
    story.append(Paragraph("Powered by Serenia Tech | www.sereniatech.com", note_s))

    def canvas_maker(filename, **kwargs):
        return _WatermarkCanvas(filename, pagesize=A4, bureau_name=bureau)

    doc.build(story, canvasmaker=canvas_maker)
    buf.seek(0)
    return buf.read()
