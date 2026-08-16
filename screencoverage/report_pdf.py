"""Render a coverage report dict into the branded PDF."""

from __future__ import annotations

from datetime import datetime

from .pdfwriter import (PDFWriter, PAGE_W, PAGE_H, HELV, HELV_BOLD,
                        COURIER, save)

INK = (0.13, 0.14, 0.16)
MUTED = (0.45, 0.47, 0.50)
ACCENT = (0.85, 0.33, 0.15)     # burnt orange
WARN = (0.75, 0.55, 0.10)
OK = (0.10, 0.50, 0.28)
BG = (0.965, 0.965, 0.96)

M = 54          # left/right margin
CW = PAGE_W - 2 * M  # content width
SEV_COLOR = {"warning": WARN, "info": MUTED}


def _header_footer(pdf: PDFWriter, project: str, page_no: int) -> None:
    if page_no > 0:
        pdf.text(M, PAGE_H - 32, "SCREENCOVERAGE", HELV_BOLD, 9, ACCENT)
        pdf.text(PAGE_W - M, PAGE_H - 32, project, HELV, 9, MUTED,
                 align="right", paginate=False)
        pdf.rule(M, PAGE_H - 40, CW, 0.7, (0.85, 0.85, 0.85))
    pdf.text(M, 28, f"{project} - Coverage Report", HELV, 8, MUTED,
             paginate=False)
    pdf.text(PAGE_W - M, 28, f"Page {page_no + 1}", HELV, 8, MUTED,
             align="right", paginate=False)


def _ensure_room(pdf: PDFWriter, y: float, needed: float) -> float:
    if y - needed < 60:
        pdf._new_page()  # hook draws header/footer on the new page
        return PAGE_H - 60
    return y


def build_pdf(report: dict, out_path: str) -> str:
    pdf = PDFWriter(report.get("project_name", "Untitled"))
    pdf._cur_project = report.get("project_name", "Untitled Project")
    proj = pdf._cur_project
    # Auto-paginated text lands on continuation pages with header+footer.
    pdf._on_new_page = lambda: _header_footer(
        pdf, proj, len(pdf.pages) - 1)

    # ---- cover block ------------------------------------------------- #
    _header_footer(pdf, proj, 0)
    y = PAGE_H - 110
    pdf.text(M, y, "COVERAGE REPORT", HELV_BOLD, 30, INK); y -= 26
    pdf.text(M, y, proj, HELV, 16, ACCENT); y -= 22
    pdf.text(M, y, f"Generated {datetime.now():%B %d, %Y · %H:%M}  ·  "
                   f"screencoverage v1.0", HELV, 9, MUTED)
    y -= 16
    pdf.rule(M, y, CW, 1.4, ACCENT); y -= 30

    # ---- summary stats ------------------------------------------------ #
    s = report["summary"]
    cards = [
        ("SCENES", f"{s['total_scenes']}"),
        ("PAGES", f"{s['total_pages']:g}"),
        ("LOCATIONS", f"{s['total_locations']}"),
        ("CHARACTERS", f"{s['total_characters']}"),
        ("SHOTS", f"{s['total_shots']}"),
    ]
    card_w = (CW - 4 * 10) / 5
    for i, (label, value) in enumerate(cards):
        x = M + i * (card_w + 10)
        pdf.rect(x, y - 46, card_w, 50, BG)
        pdf.text(x + card_w / 2, y - 14, label, HELV_BOLD, 7.5, MUTED)
        pdf.text(x + card_w / 2, y - 36, value, HELV_BOLD, 17, INK)
    y -= 76

    # ---- scene list ---------------------------------------------------- #
    pdf.text(M, y, "SCENES", HELV_BOLD, 13, INK); y -= 18
    for sc in report["scenes"]:
        y = _ensure_room(pdf, y, 26)
        head = f"{sc['number']:>3}.  {sc['heading']}"
        pdf.text(M, y, head, HELV_BOLD, 10, INK)
        meta = (f"{sc['pages']:g} pg  ·  {len(sc['characters'])} cast  ·  "
                f"{sc['shot_count']} shots")
        pdf.text(PAGE_W - M, y, meta, HELV, 8.5, MUTED, align="right")
        y -= 13
        cast = ", ".join(sc["characters"]) if sc["characters"] else "—"
        y = pdf.text(M + 14, y, f"Cast: {cast}", HELV, 8.5, MUTED,
                     max_width=CW - 14) + 2
        y -= 6
    y -= 8
    pdf.rule(M, y, CW, 0.7); y -= 24

    # ---- shot lists ---------------------------------------------------- #
    pdf.text(M, y, "SHOT LIST", HELV_BOLD, 13, INK); y -= 18
    for sc in report["scenes"]:
        y = _ensure_room(pdf, y, 60)
        pdf.text(M, y, f"Scene {sc['number']} — {sc['heading']}",
                 HELV_BOLD, 10.5, ACCENT); y -= 14
        for sh in sc["shots"]:
            y = _ensure_room(pdf, y, 20)
            num = sh["shot_number"]
            pdf.text(M, y, num, COURIER, 8, MUTED)
            line = f"{sh['shot_type']:<8} {sh['subject']}"
            pdf.text(M + 44, y, line.split()[0], HELV_BOLD, 8.5, INK)
            pdf.text(M + 110, y, " ".join(line.split()[1:]), HELV, 8.5, INK,
                     max_width=220)
            pdf.text(PAGE_W - M - 90, y, f"{sh['camera_move']}", HELV, 8, MUTED)
            pdf.text(PAGE_W - M, y, sh["duration"], HELV, 8, MUTED)
            y -= 12
            if sh.get("notes"):
                y = pdf.text(M + 44, y, sh["notes"], HELV, 7.5, MUTED,
                             max_width=CW - 44) + 4
            y -= 2
        y -= 10
    y = _ensure_room(pdf, y, 40)
    pdf.rule(M, y, CW, 0.7); y -= 24

    # ---- continuity ---------------------------------------------------- #
    issues = report["continuity_issues"]
    pdf.text(M, y, "CONTINUITY CHECK", HELV_BOLD, 13, INK)
    badge = "CLEAN" if not issues else f"{len(issues)} NOTE" + \
        ("S" if len(issues) != 1 else "")
    pdf.text(PAGE_W - M, y, badge, HELV_BOLD, 10,
             OK if not issues else WARN, align="right")
    y -= 18
    if not issues:
        y = pdf.text(M, y, "No continuity issues detected. Locations, "
                     "times of day, and character appearances are "
                     "internally consistent.", HELV, 9.5, INK,
                     max_width=CW) - 6
    else:
        for it in issues:
            y = _ensure_room(pdf, y, 40)
            color = SEV_COLOR.get(it.get("severity", "info"), MUTED)
            tag = it.get("severity", "info").upper()
            pdf.text(M, y, f"[{tag}]", HELV_BOLD, 8, color)
            y = pdf.text(M + 50, y, it["note"], HELV, 9, INK,
                         max_width=CW - 50) - 4
            y -= 8
    y -= 8
    pdf.rule(M, y, CW, 0.7); y -= 24

    # ---- budget --------------------------------------------------------- #
    b = report["budget_estimate"]
    pdf.text(M, y, "BUDGET ESTIMATE", HELV_BOLD, 13, INK); y -= 20
    pdf.text(PAGE_W - M, y, f"${b['estimated_total']:,}", HELV_BOLD, 26,
             ACCENT, align="right")
    y -= 26
    rows = [
        ("Crew", b["cost_breakdown"]["crew"]),
        ("Locations", b["cost_breakdown"]["locations"]),
        ("Equipment", b["cost_breakdown"]["equipment"]),
        ("Post-production", b["cost_breakdown"]["post_production"]),
    ]
    for label, val in rows:
        y = _ensure_room(pdf, y, 22)
        pdf.text(M, y, label, HELV, 9.5, INK)
        pdf.text(PAGE_W - M, y, f"${val:,}", HELV, 9.5, INK, align="right")
        y -= 14
    y -= 6
    pdf.rule(M, y, CW, 0.7); y -= 18
    pdf.text(M, y, "CUT COSTS", HELV_BOLD, 10, INK); y -= 14
    for tip in b["cost_saving_suggestions"]:
        y = _ensure_room(pdf, y, 24)
        y = pdf.text(M, y, f"—  {tip}", HELV, 9, INK, max_width=CW) - 6

    save(pdf, out_path)
    return out_path


# allow header/footer to know project when paginating
PDFWriter._cur_project = "Untitled Project"
