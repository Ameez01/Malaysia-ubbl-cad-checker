"""Visual Map, 0-100% Scorecard Dashboard, Excel Register & A3 Landscape PDF Generator."""

import math
import os
from typing import Any, Dict, List

import fitz  # PyMuPDF
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from PIL import Image, ImageDraw, ImageFont


def _load_fonts():
    try:
        return (
            ImageFont.truetype("arial.ttf", 13),
            ImageFont.truetype("arial.ttf", 15),
            ImageFont.truetype("arialbd.ttf", 15),
            ImageFont.truetype("arialbd.ttf", 19),
            ImageFont.truetype("arialbd.ttf", 25),
            ImageFont.truetype("arialbd.ttf", 52),
        )
    except Exception:
        d = ImageFont.load_default()
        return d, d, d, d, d, d


def render_audit_map(result: Dict[str, Any], out_png: str) -> str:
    """Render annotated CAD visual compliance map with 15m/30m/45m reach rings and block diagnostics."""
    F_XS, F_SM, F_SM_B, F_MD, F_LG, _ = _load_fonts()
    segs = result["all_segs_m"]
    xs = [x for a, b, c, d, _ in segs for x in (a, c)]
    ys = [y for a, b, c, d, _ in segs for y in (b, d)]
    if not xs:
        xs, ys = [0.0, 100.0], [0.0, 80.0]

    pad = max(12.0, 0.12 * max(max(xs) - min(xs), max(ys) - min(ys)))
    x0, x1 = min(xs) - pad, max(xs) + pad
    y0, y1 = min(ys) - pad, max(ys) + pad

    W, TB, BB = 2000, 74, 52
    sc = W / max(1.0, x1 - x0)
    MH = max(900, min(1450, int((y1 - y0) * sc)))
    H = MH + TB + BB
    sc = min((W - 40) / max(1.0, x1 - x0), (MH - 40) / max(1.0, y1 - y0))
    ox = (W - (x1 - x0) * sc) / 2.0
    oy = TB + (MH - (y1 - y0) * sc) / 2.0

    img = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    od = ImageDraw.Draw(ov)

    def px(x, y):
        return ox + (x - x0) * sc, oy + (y1 - y) * sc

    # Base CAD linework
    for a, b, c, e, lay in segs:
        lu = lay.upper()
        if "SITE" in lu or "BOUND" in lu:
            col, w = (220, 38, 38, 255), 3
        elif "PARK" in lu or "BAY" in lu:
            col, w = (148, 163, 184, 255), 1
        else:
            col, w = (30, 41, 59, 255), 2
        d.line([px(a, b), px(c, e)], fill=col, width=w)

    # Active & Escape Rings around detected cores (15m dead-end, 30m Hose Reel, 45m Dry Riser/UG)
    for cx, cy, cname in result["core_pts"]:
        pt = px(cx, cy)
        for rad_m, fill_c, out_c, lw in [
            (45.0, (22, 163, 74, 18), (22, 163, 74, 180), 2),
            (30.0, (37, 99, 235, 22), (37, 99, 235, 195), 2),
            (15.0, (234, 88, 12, 26), (234, 88, 12, 210), 2),
        ]:
            r = rad_m * sc
            od.ellipse([pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r], fill=fill_c, outline=out_c, width=lw)
        od.ellipse([pt[0] - 8, pt[1] - 8, pt[0] + 8, pt[1] + 8], fill=(15, 23, 42, 255), outline=(255, 255, 255, 255), width=2)
        od.text((pt[0] + 10, pt[1] - 8), cname, fill=(15, 23, 42, 255), font=F_XS)

    # Block Status Cards right at block centroids
    for br in result["block_results"]:
        poly = br["poly"]
        mx = sum(p[0] for p in poly) / len(poly)
        my = sum(p[1] for p in poly) / len(poly)
        pt = px(mx, my)
        bad = (br["n_stairs"] < 2 and result["top_floor_m"] > 6.0) or br["pct_travel_ok"] < 95.0
        hcol = (185, 28, 28, 238) if bad else (21, 128, 61, 238)
        lines = [
            f"{br['block']} ({br['area_m2']:.0f} m2) | Stairs: {br['n_stairs']}",
            f"Max Walk: {br['max_walk_m']:.1f}m (Lim {br['travel_limit_m']:.0f}m) | OK: {br['pct_travel_ok']:.0f}%",
            f"HR 30m: {br['pct_hr_30m_ok']:.0f}% | DR 45m: {br['pct_dr_45m_ok']:.0f}%",
        ]
        if br["min_setback_m"] is not None:
            lines.append(f"Min Setback: {br['min_setback_m']:.2f} m")
        bw = 315
        bh = 16 + len(lines) * 20
        bx, by = pt[0] - bw / 2, pt[1] - bh / 2
        od.rounded_rectangle([bx, by, bx + bw, by + bh], radius=7, fill=(255, 255, 255, 240), outline=hcol, width=3)
        od.rounded_rectangle([bx, by, bx + bw, by + 24], radius=6, fill=hcol)
        od.text((bx + 8, by + 4), lines[0], fill=(255, 255, 255, 255), font=F_XS)
        for i, ln in enumerate(lines[1:], start=1):
            od.text((bx + 8, by + 8 + i * 20), ln, fill=(15, 23, 42, 255), font=F_XS)

    # Top Banner
    od.rectangle([0, 0, W, TB], fill=(15, 23, 42, 248))
    badge = f"SCORE: {result['compliant_pct']:.1f}%"
    bcol = (21, 128, 61, 255) if result["compliant_pct"] >= 85 else ((217, 119, 6, 255) if result["compliant_pct"] >= 50 else (185, 28, 28, 255))
    tb = od.textbbox((0, 0), badge, font=F_MD)
    bw = max(165, (tb[2] - tb[0]) + 28)
    od.rounded_rectangle([18, 14, 18 + bw, TB - 14], radius=6, fill=bcol)
    od.text((32, 24), badge, fill=(255, 255, 255, 255), font=F_MD)
    od.text((18 + bw + 18, 12), f"MALAYSIA UBBL 2021 / BOMBA VISUAL AUDIT — {result['project_name']}", fill=(255, 255, 255, 255), font=F_LG)
    od.text((18 + bw + 18, 44), f"State: {result['state'].title()} | {result['pbt_info']['building_code']} | Top Floor: +{result['top_floor_m']:.1f} m", fill=(203, 213, 225, 255), font=F_SM)

    # Legend Bar
    od.rectangle([0, H - BB, W, H], fill=(241, 245, 249, 250))
    od.line([(0, H - BB), (W, H - BB)], fill=(148, 163, 184, 255), width=2)
    lx = 20
    for col, txt in [
        ((234, 88, 12, 220), "15m Max Dead-End Ring"),
        ((37, 99, 235, 220), "30m Hose Reel Reach"),
        ((22, 163, 74, 220), "45m Dry Riser / UG Carpark Limit"),
        ((220, 38, 38, 220), "Site Boundary / Non-Compliant Block"),
    ]:
        od.rectangle([lx, H - BB + 16, lx + 18, H - BB + 34], fill=col, outline=(15, 23, 42, 200))
        od.text((lx + 26, H - BB + 17), txt, fill=(15, 23, 42, 255), font=F_SM_B)
        lb = od.textbbox((0, 0), txt, font=F_SM_B)
        lx += 26 + (lb[2] - lb[0]) + 26

    Image.alpha_composite(img, ov).convert("RGB").save(out_png)
    return out_png


def render_scorecard_dashboard(result: Dict[str, Any], out_png: str) -> str:
    """Render 0-100% Statutory Compliance Scorecard PNG (MSCI-100)."""
    F_XS, F_SM, F_SM_B, F_MD, F_LG, F_XL = _load_fonts()
    W, H = 1900, 820
    img = Image.new("RGBA", (W, H), (248, 250, 252, 255))
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, 80], fill=(15, 23, 42, 255))
    d.text((30, 14), f"STATUTORY COMPLIANCE SCORECARD (0-100%) — {result['project_name']}", fill=(255, 255, 255, 255), font=F_LG)
    d.text((30, 48), f"MSCI-100 Weighted Index: Fire Safety (60%) + Carpark/Headroom (18%) + OKU (10%) + Utilities (7%) + Jurisdiction (5%)", fill=(203, 213, 225, 255), font=F_SM)

    # Left Donut Card
    cx0, cy0, cw, ch = 30, 105, 580, 680
    d.rounded_rectangle([cx0, cy0, cx0 + cw, cy0 + ch], radius=14, fill=(255, 255, 255, 255), outline=(203, 213, 225, 255), width=2)
    d.text((cx0 + 24, cy0 + 20), "OVERALL COMPLIANCE SCORE", fill=(15, 23, 42, 255), font=F_MD)
    gx, gy, ro, ri = cx0 + cw // 2, cy0 + 290, 165, 108
    comp = result["compliant_pct"]
    deg = 360.0 * (comp / 100.0)
    d.pieslice([gx - ro, gy - ro, gx + ro, gy + ro], start=-90 + deg, end=270, fill=(220, 38, 38, 255))
    d.pieslice([gx - ro, gy - ro, gx + ro, gy + ro], start=-90, end=-90 + deg, fill=(14, 165, 233, 255))
    d.ellipse([gx - ri, gy - ri, gx + ri, gy + ri], fill=(255, 255, 255, 255))
    ptxt = f"{comp:.1f}%"
    tb = d.textbbox((0, 0), ptxt, font=F_XL)
    d.text((gx - (tb[2] - tb[0]) / 2, gy - 38), ptxt, fill=(15, 23, 42, 255), font=F_XL)
    d.text((gx - 48, gy + 26), "COMPLIANT", fill=(3, 105, 161, 255), font=F_SM_B)

    ec2 = result["eurocode2"]
    d.rounded_rectangle([cx0 + 24, cy0 + 505, cx0 + cw - 24, cy0 + 655], radius=10, fill=(241, 245, 249, 255), outline=(148, 163, 184, 255), width=2)
    d.text((cx0 + 38, cy0 + 518), "PRELIMINARY EUROCODE 2 COLUMN SIZING (MS EN 1992-1-1)", fill=(15, 23, 42, 255), font=F_SM_B)
    d.text((cx0 + 38, cy0 + 546), f"Trib. Area: {ec2['trib_area_m2']} m2 ({ec2['n_floors']} floors) | N_Ed = {ec2['n_ed_kN']:.0f} kN", fill=(51, 65, 85, 255), font=F_SM)
    d.text((cx0 + 38, cy0 + 572), f"Base Blade Col: {ec2['size_base_mm']} mm ({ec2['grade_base']}) | Util: {ec2['util_pct']}%", fill=(3, 105, 161, 255), font=F_SM_B)
    d.text((cx0 + 38, cy0 + 598), f"Upper Floors: {ec2['size_upper_mm']} | {ec2['fire_rating']}", fill=(51, 65, 85, 255), font=F_XS)

    # Right Domain Bars Card
    rx0, ry0, rw, rh = 638, 105, 1232, 680
    d.rounded_rectangle([rx0, ry0, rx0 + rw, ry0 + rh], radius=14, fill=(255, 255, 255, 255), outline=(203, 213, 225, 255), width=2)
    d.text((rx0 + 26, ry0 + 20), "WEIGHTED BREAKDOWN BY CRITERION (EARNED vs. MAX WEIGHT)", fill=(15, 23, 42, 255), font=F_MD)
    ycur = ry0 + 68
    bx0, bmax = rx0 + 430, 560
    for it in result["score_items"]:
        ratio = it.earned_pts / it.max_pts if it.max_pts else 0.0
        col = (21, 128, 61, 255) if ratio >= 0.8 else ((217, 119, 6, 255) if ratio >= 0.45 else (220, 38, 38, 255))
        d.text((rx0 + 26, ycur + 2), f"{it.code} | {it.domain}", fill=(15, 23, 42, 255), font=F_SM_B)
        d.text((rx0 + 26, ycur + 22), it.criterion[:52], fill=(100, 116, 139, 255), font=F_XS)
        d.rounded_rectangle([bx0, ycur + 6, bx0 + bmax, ycur + 32], radius=7, fill=(226, 232, 240, 255))
        fw = int(bmax * ratio)
        if fw > 4:
            d.rounded_rectangle([bx0, ycur + 6, bx0 + fw, ycur + 32], radius=7, fill=col)
        d.text((bx0 + bmax + 16, ycur + 8), f"{it.earned_pts:4.1f} / {it.max_pts:4.1f} pts ({ratio*100:4.0f}%)", fill=(15, 23, 42, 255), font=F_SM_B)
        ycur += 64

    img.convert("RGB").save(out_png)
    return out_png


def export_excel_register(result: Dict[str, Any], out_xlsx: str) -> str:
    """Export formula-driven Excel Scorecard + Non-Compliance Register."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Compliance Scorecard (100%)"
    hdr_fill = PatternFill("solid", fgColor="0F172A")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    thin = Side(style="thin", color="CBD5E1")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)

    headers = ["Code", "Domain", "Criterion", "Max Weight (%)", "Earned (%)", "Measurement Basis", "Next Action to Unlock Points"]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(1, c, h)
        cell.fill = hdr_fill; cell.font = hdr_font; cell.border = bdr
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r, it in enumerate(result["score_items"], start=2):
        vals = [it.code, it.domain, it.criterion, round(it.max_pts, 2), round(it.earned_pts, 2), it.basis, it.next_action]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(r, c, v)
            cell.border = bdr
            cell.alignment = Alignment(horizontal="center" if c in (1, 4, 5) else "left", vertical="center", wrap_text=True)
    tr = 2 + len(result["score_items"])
    ws.cell(tr, 3, "TOTAL COMPLIANT %").font = Font(bold=True)
    ws.cell(tr, 4, f"=SUM(D2:D{tr-1})").font = Font(bold=True)
    ws.cell(tr, 5, f"=SUM(E2:E{tr-1})").font = Font(bold=True, color="0369A1")
    ws.cell(tr + 1, 3, "NON-COMPLIANT DEFICIT %").font = Font(bold=True, color="B91C1C")
    ws.cell(tr + 1, 5, f"=100-E{tr}").font = Font(bold=True, color="B91C1C")
    for idx, w in enumerate([10, 22, 40, 14, 14, 44, 44], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

    ws2 = wb.create_sheet("Non-Compliance Register")
    h2 = ["ID", "Domain", "Severity", "Issue", "Clause", "Measured", "Required", "Remediation"]
    for c, h in enumerate(h2, 1):
        cell = ws2.cell(1, c, h)
        cell.fill = hdr_fill; cell.font = hdr_font; cell.border = bdr
    for r, f in enumerate(result["findings"], start=2):
        for c, v in enumerate([f.id, f.domain, f.severity, f.title, f.clause, f.measured, f.required, f.remediation], 1):
            cell = ws2.cell(r, c, v)
            cell.border = bdr
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    for idx, w in enumerate([10, 16, 12, 34, 28, 38, 34, 38], 1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = w

    wb.save(out_xlsx)
    return out_xlsx


def export_pdf_atlas(result: Dict[str, Any], map_png: str, score_png: str, out_pdf: str) -> str:
    """Export clean A3 Landscape PDF Audit Atlas (Scorecard + Annotated Map + Findings Table)."""
    W, H = 1190.55, 841.89
    NAVY = (15 / 255, 23 / 255, 42 / 255)
    WHITE = (1, 1, 1)
    BORDER = (203 / 255, 213 / 255, 225 / 255)
    doc = fitz.open()

    def add_header(pg, title, sub, pno):
        pg.draw_rect(fitz.Rect(0, 0, W, 52), color=None, fill=NAVY)
        pg.insert_text((24, 24), title, fontsize=14, fontname="hebo", color=WHITE)
        pg.insert_text((24, 41), sub, fontsize=9, fontname="helv", color=(0.8, 0.85, 0.9))
        pg.insert_text((W - 86, H - 14), f"Page {pno} of 3", fontsize=8.5, fontname="hebo", color=NAVY)

    # Page 1: Scorecard
    p1 = doc.new_page(width=W, height=H)
    add_header(p1, f"MALAYSIA UBBL 2021 COMPLIANCE AUDIT ATLAS - {result['project_name']}",
               f"{result['pbt_info']['building_code']} | Compliant: {result['compliant_pct']:.1f}% | Non-Compliant: {result['non_compliant_pct']:.1f}%", 1)
    p1.insert_image(fitz.Rect(24, 66, W - 24, H - 36), filename=score_png, keep_proportion=True)

    # Page 2: Visual CAD Map
    p2 = doc.new_page(width=W, height=H)
    add_header(p2, "ANNOTATED CAD VISUAL COMPLIANCE MAP (15m / 30m / 45m REACH & SETBACKS)",
               "Orange = 15m Dead-End | Blue = 30m Hose Reel | Green = 45m Dry Riser / Underground Carpark Limit", 2)
    p2.insert_image(fitz.Rect(24, 66, W - 24, H - 36), filename=map_png, keep_proportion=True)

    # Page 3: Prioritized Findings Register
    p3 = doc.new_page(width=W, height=H)
    add_header(p3, "PRIORITIZED NON-COMPLIANCE REGISTER (FIRE SAFETY FIRST, MOST CRITICAL -> LEAST CRITICAL)",
               "Preliminary design-stage pre-check (does not replace formal PSP / JBPM BOMBA endorsement)", 3)
    cols = [("ID", 64), ("Severity", 74), ("Issue", 250), ("Clause", 210), ("Measured Value", 270), ("Recommended Fix", 274)]
    y = 70
    x = 24
    for h, w in cols:
        p3.draw_rect(fitz.Rect(x, y, x + w, y + 22), color=BORDER, fill=NAVY, width=0.5)
        p3.insert_text((x + 5, y + 14), h, fontsize=8.5, fontname="hebo", color=WHITE)
        x += w
    y += 22
    for f in result["findings"][:16]:
        x = 24
        row = [f.id, f.severity, f.title, f.clause, f.measured, f.remediation]
        for (h, w), val in zip(cols, row):
            p3.draw_rect(fitz.Rect(x, y, x + w, y + 36), color=BORDER, fill=WHITE, width=0.5)
            p3.insert_textbox(fitz.Rect(x + 4, y + 4, x + w - 4, y + 34), val, fontsize=7.8, fontname="helv", color=NAVY)
            x += w
        y += 36

    doc.save(out_pdf, deflate=True)
    doc.close()
    return out_pdf
