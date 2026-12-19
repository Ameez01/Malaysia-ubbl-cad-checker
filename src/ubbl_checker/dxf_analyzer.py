"""Generic DXF/DWG CAD Analyzer for Malaysian UBBL 2021, BOMBA, MS 1184 & Carpark Compliance."""

import math
import os
import shutil
import subprocess
import tempfile
from typing import Any, Dict, List, Optional, Tuple

import ezdxf
import numpy as np
from ezdxf.math import Vec3

from .rules_malaysia import (
    AuditFinding,
    ScoreItem,
    UBBL_THRESHOLDS as T,
    eurocode2_column_sizing,
    resolve_pbt_info,
)


def convert_dwg_to_dxf(dwg_path: str, out_dxf: str) -> str:
    """Convert a .dwg file to .dxf (read-only) using local AutoCAD accoreconsole.exe if installed."""
    candidates = [
        r"C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe",
        r"C:\Program Files\Autodesk\AutoCAD 2026\accoreconsole.exe",
        r"C:\Program Files\Autodesk\AutoCAD 2025\accoreconsole.exe",
        r"C:\Program Files\Autodesk\AutoCAD 2024\accoreconsole.exe",
    ]
    acore = next((p for p in candidates if os.path.exists(p)), None)
    if not acore:
        raise RuntimeError(
            "AutoCAD accoreconsole.exe not found. Please export your drawing to .DXF "
            "(AutoCAD / Revit / Rhino / ODA File Converter) and pass the .dxf file directly."
        )
    with tempfile.TemporaryDirectory() as td:
        tmp_dwg = os.path.join(td, "copy.dwg")
        shutil.copy2(dwg_path, tmp_dwg)
        scr = os.path.join(td, "export.scr")
        with open(scr, "w", encoding="utf-8") as f:
            f.write(f'_.DXFOUT\n"{out_dxf}"\n16\n')
        res = subprocess.run([acore, "/i", tmp_dwg, "/s", scr], capture_output=True, text=True, timeout=180)
        if not os.path.exists(out_dxf):
            raise RuntimeError(f"AutoCAD DXF export failed (code {res.returncode}).")
    return out_dxf


def _extract_segments(doc: ezdxf.document.Drawing, skip_blocks: Optional[set] = None) -> List[Tuple[float, float, float, float, str]]:
    """Recursively extract LINE/LWPOLYLINE/ARC geometry with exact Matrix44 transforms (handles mirrored blocks)."""
    msp = doc.modelspace()
    skip = skip_blocks or set()
    segs: List[Tuple[float, float, float, float, str]] = []

    def rec(ents, pm=None, depth=0):
        if depth > 4:
            return
        for e in ents:
            et = e.dxftype()
            if et == "INSERT":
                bn = e.dxf.name
                if bn in skip or bn not in doc.blocks:
                    continue
                nm = e.matrix44()
                if pm is not None:
                    nm = nm @ pm
                rec(doc.blocks[bn], nm, depth + 1)
            elif et == "LINE":
                p1, p2 = e.dxf.start, e.dxf.end
                if pm is not None:
                    p1, p2 = pm.transform(p1), pm.transform(p2)
                segs.append((p1.x, p1.y, p2.x, p2.y, e.dxf.layer))
            elif et == "LWPOLYLINE":
                pts = [Vec3(x, y, 0) for x, y in e.get_points("xy")]
                if pm is not None:
                    pts = [pm.transform(p) for p in pts]
                if e.closed and len(pts) > 2:
                    pts.append(pts[0])
                for a, b in zip(pts, pts[1:]):
                    segs.append((a.x, a.y, b.x, b.y, e.dxf.layer))
            elif et == "ARC":
                c, r = e.dxf.center, e.dxf.radius
                sa, ea = math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle)
                if ea <= sa:
                    ea += 2 * math.pi
                steps = max(8, int((ea - sa) / 0.3))
                pts = [Vec3(c.x + r * math.cos(sa + (ea - sa) * k / steps),
                            c.y + r * math.sin(sa + (ea - sa) * k / steps), 0) for k in range(steps + 1)]
                if pm is not None:
                    pts = [pm.transform(p) for p in pts]
                for a, b in zip(pts, pts[1:]):
                    segs.append((a.x, a.y, b.x, b.y, e.dxf.layer))

    rec(msp)
    return segs


def _poly_area_perimeter(pts: List[Tuple[float, float]]) -> Tuple[float, float]:
    if len(pts) < 3:
        return 0.0, 0.0
    xs = np.array([p[0] for p in pts])
    ys = np.array([p[1] for p in pts])
    area = 0.5 * abs(float(np.dot(xs, np.roll(ys, -1)) - np.dot(ys, np.roll(xs, -1))))
    perim = float(np.sum(np.hypot(np.roll(xs, -1) - xs, np.roll(ys, -1) - ys)))
    return area, perim


def _points_in_poly(pts_xy: np.ndarray, poly: List[Tuple[float, float]]) -> np.ndarray:
    """Vectorized ray-casting point-in-polygon check."""
    x, y = pts_xy[:, 0], pts_xy[:, 1]
    n = len(poly)
    inside = np.zeros(len(pts_xy), dtype=bool)
    p1x, p1y = poly[0]
    for i in range(1, n + 1):
        p2x, p2y = poly[i % n]
        cond = ((p1y > y) != (p2y > y)) & (x < (p2x - p1x) * (y - p1y) / ((p2y - p1y) + 1e-12) + p1x)
        inside ^= cond
        p1x, p1y = p2x, p2y
    return inside


def _min_dist_point_to_segments(px: float, py: float, segs: List[Tuple[float, float, float, float]]) -> float:
    best = 1e18
    for x1, y1, x2, y2 in segs:
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 < 1e-9:
            d = math.hypot(px - x1, py - y1)
        else:
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
            d = math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
        if d < best:
            best = d
    return best


def analyze_dxf(dxf_path: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Run complete Malaysian statutory compliance audit on a DXF using project configuration."""
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    insunits = doc.header.get("$INSUNITS", 4)
    # Unit conversion to metres (4=mm, 5=cm, 6=m)
    unit_to_m = {4: 0.001, 5: 0.01, 6: 1.0}.get(insunits, cfg.get("unit_to_m", 0.001))

    layers_cfg = cfg.get("layers", {})
    b_kw = [k.upper() for k in layers_cfg.get("site_boundary", ["SITE", "BOUNDARY"])]
    c_kw = [k.upper() for k in layers_cfg.get("cores", ["CORE", "STAIR", "ESCAPE"])]
    f_kw = [k.upper() for k in layers_cfg.get("footprint", ["FOOTPRINT", "BUILDING", "WALL", "FLOOR"])]
    p_kw = [k.upper() for k in layers_cfg.get("parking", ["PARK", "CARPARK", "BAY"])]

    all_segs = _extract_segments(doc)

    # 1. Extract closed polygons on boundary & footprint layers + core centers
    site_polys: List[List[Tuple[float, float]]] = []
    bldg_polys: List[List[Tuple[float, float]]] = []
    core_pts: List[Tuple[float, float, str]] = []
    parking_stalls: List[Tuple[float, float]] = []  # (width_m, length_m)

    for e in msp:
        lu = e.dxf.layer.upper()
        et = e.dxftype()
        if et == "LWPOLYLINE" and e.closed:
            pts = [(p[0] * unit_to_m, p[1] * unit_to_m) for p in e.get_points("xy")]
            if any(k in lu for k in b_kw):
                site_polys.append(pts)
            elif any(k in lu for k in f_kw):
                bldg_polys.append(pts)
            elif any(k in lu for k in c_kw):
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                core_pts.append((float(np.mean(xs)), float(np.mean(ys)), f"Core-{len(core_pts)+1}"))
            elif any(k in lu for k in p_kw) and len(pts) >= 4:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                w, l = sorted([max(xs) - min(xs), max(ys) - min(ys)])
                if 1.8 <= w <= 4.5 and 4.0 <= l <= 6.5:
                    parking_stalls.append((w, l))
        elif et in ("CIRCLE", "POINT", "INSERT") and any(k in lu for k in c_kw):
            pt = e.dxf.center if et == "CIRCLE" else (e.dxf.location if et == "POINT" else e.dxf.insert)
            core_pts.append((pt.x * unit_to_m, pt.y * unit_to_m, f"Core-{len(core_pts)+1}"))

    # Fallback: detect cores from named block inserts if none found on core layer
    core_blk_kw = [k.upper() for k in cfg.get("core_block_keywords", ["CORE", "STAIR"])]
    if not core_pts:
        for e in msp:
            if e.dxftype() == "INSERT" and any(k in e.dxf.name.upper() for k in core_blk_kw):
                p = e.dxf.insert
                core_pts.append((p.x * unit_to_m, p.y * unit_to_m, f"{e.dxf.name}-{len(core_pts)+1}"))

    # Site boundary metrics
    site_area_m2, site_perim_m = 0.0, 0.0
    site_segs_m: List[Tuple[float, float, float, float]] = []
    if site_polys:
        # Largest closed boundary polygon
        site_polys.sort(key=lambda pl: _poly_area_perimeter(pl)[0], reverse=True)
        site_area_m2, site_perim_m = _poly_area_perimeter(site_polys[0])
        sp = site_polys[0]
        for a, b in zip(sp, sp[1:] + [sp[0]]):
            site_segs_m.append((a[0], a[1], b[0], b[1]))

    # Vertical levels & statutory height triggers
    levels_m: List[float] = cfg.get("floor_levels_m", [-2.0, 1.0, 5.0, 8.2, 11.4, 14.6, 17.8, 21.0])
    levels_sorted = sorted(levels_m)
    top_floor_m = max(levels_sorted)
    has_basement = min(levels_sorted) < 0.0
    n_storeys_above = sum(1 for lv in levels_sorted if lv >= 0.0)
    gf_level_m = min((lv for lv in levels_sorted if lv >= 0.0), default=0.0)
    subb_f2f_m = (gf_level_m - min(levels_sorted)) if has_basement else 0.0

    # Building footprint GFA, Volume, Setbacks & Travel Distances
    footprint_area_m2 = sum(_poly_area_perimeter(pl)[0] for pl in bldg_polys)
    if footprint_area_m2 == 0.0 and site_area_m2 > 0.0:
        footprint_area_m2 = site_area_m2 * 0.55
    avg_f2f = (top_floor_m - min(levels_sorted)) / max(1, len(levels_sorted) - 1) if len(levels_sorted) > 1 else 3.5
    est_total_gfa_m2 = footprint_area_m2 * len(levels_sorted)
    est_total_vol_m3 = est_total_gfa_m2 * avg_f2f

    # Per-block travel distance, hose reel (30m), dry riser (45m), and boundary setback audit!
    sprinklered = bool(cfg.get("sprinklered", True))
    walk_factor = T["walking_path_factor"]
    block_results = []
    min_setback_m = 999.0
    cores_arr = np.array([[c[0], c[1]] for c in core_pts]) if core_pts else np.zeros((0, 2))

    for b_idx, poly in enumerate(bldg_polys):
        area_b, _ = _poly_area_perimeter(poly)
        if area_b < 25.0:
            continue
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        # Grid sample inside polygon (~1.5m resolution)
        gx, gy = np.meshgrid(np.linspace(min(xs), max(xs), 35), np.linspace(min(ys), max(ys), 35))
        cand = np.stack([gx.ravel(), gy.ravel()], axis=1)
        mask = _points_in_poly(cand, poly)
        pts = cand[mask]
        if len(pts) == 0:
            pts = np.array([[float(np.mean(xs)), float(np.mean(ys))]])

        # Cores inside or within 3m of this block
        local_cores = []
        for cx, cy, cname in core_pts:
            if min(xs) - 3.0 <= cx <= max(xs) + 3.0 and min(ys) - 3.0 <= cy <= max(ys) + 3.0:
                local_cores.append((cx, cy, cname))

        n_stairs = len(local_cores)
        if len(local_cores) > 0:
            lc = np.array([[c[0], c[1]] for c in local_cores])
            d_direct = np.min(np.linalg.norm(pts[:, None, :] - lc[None, :, :], axis=2), axis=1)
        elif len(cores_arr) > 0:
            d_direct = np.min(np.linalg.norm(pts[:, None, :] - cores_arr[None, :, :], axis=2), axis=1)
        else:
            d_direct = np.full(len(pts), 99.0)

        d_walk = d_direct * walk_factor
        max_direct = float(np.max(d_direct))
        max_walk = float(np.max(d_walk))
        limit_m = T["dead_end_max_m"] if n_stairs <= 1 else (
            T["travel_sprinklered_max_m"] if sprinklered else T["travel_unsprinklered_max_m"]
        )
        pct_travel_ok = float(np.mean(d_walk <= limit_m)) * 100.0
        pct_hr_ok = float(np.mean(d_direct <= T["hose_reel_max_reach_m"])) * 100.0
        pct_dr_ok = float(np.mean(d_direct <= T["dry_riser_max_reach_m"])) * 100.0

        # Boundary setback from polygon vertices
        b_setback = 999.0
        if site_segs_m:
            b_setback = min(_min_dist_point_to_segments(vx, vy, site_segs_m) for vx, vy in poly)
            min_setback_m = min(min_setback_m, b_setback)

        block_results.append({
            "block": f"Block-{b_idx+1}",
            "area_m2": round(area_b, 1),
            "n_stairs": n_stairs,
            "max_direct_m": round(max_direct, 1),
            "max_walk_m": round(max_walk, 1),
            "travel_limit_m": limit_m,
            "pct_travel_ok": round(pct_travel_ok, 1),
            "pct_hr_30m_ok": round(pct_hr_ok, 1),
            "pct_dr_45m_ok": round(pct_dr_ok, 1),
            "min_setback_m": round(b_setback, 2) if b_setback < 900 else None,
            "poly": poly,
        })

    # =========================================================================
    # 3. EVALUATE ALL STATUTORY FINDINGS & MSCI-100 SCORE (0 - 100%)
    # =========================================================================
    findings: List[AuditFinding] = []
    score_items: List[ScoreItem] = []

    pbt_info = resolve_pbt_info(cfg.get("state", "selangor"))
    core_spec = cfg.get("core_spec", {})
    tread_mm = float(core_spec.get("tread_mm", 255.0))
    flight_mm = float(core_spec.get("flight_width_mm", 1100.0))
    landing_mm = float(core_spec.get("landing_mm", 1100.0))
    door_mm = float(core_spec.get("exit_door_clear_mm", 950.0))
    door_swings_in = bool(core_spec.get("door_swings_direction_of_escape", False))
    ff_lobby_m2 = float(core_spec.get("ff_access_lobby_m2", 0.0))
    smoke_lobby = bool(core_spec.get("has_smoke_lobby", False))

    car_cfg = cfg.get("carpark", {})
    ramp_run_m = float(car_cfg.get("ramp_straight_run_m", 12.0))
    ramp_rise_m = float(car_cfg.get("ramp_rise_m", 3.0))
    ramp_grad = ramp_rise_m / max(0.1, ramp_run_m)
    aisle_m = float(car_cfg.get("aisle_width_m", 6.0))
    oku_bays = int(car_cfg.get("oku_bays_provided", 0))
    total_bays = max(len(parking_stalls), int(car_cfg.get("total_bays", 100)))
    oku_ramps = bool(cfg.get("oku", {}).get("has_1_12_ramps", False))
    oku_toilets = bool(cfg.get("oku", {}).get("has_oku_toilets", False))
    util_cfg = cfg.get("utilities", {})

    # --- F-01: Dual Staircase Coverage (12 pts) ---
    n_blk = max(1, len(block_results))
    dual_ok = sum(1 for b in block_results if b["n_stairs"] >= 2 or top_floor_m <= T["single_stair_max_height_m"])
    f01_pts = 12.0 * (dual_ok / n_blk)
    score_items.append(ScoreItem("F-01", "Fire: Egress & Cores", "Dual-Staircase Coverage (UBBL Cl. 166, 194(b))",
                                 12.0, f01_pts, f"{dual_ok}/{n_blk} blocks have >=2 stairs (top floor +{top_floor_m:.1f}m)",
                                 "Add 2nd remote protected staircase to single-stair blocks > 6m height"))
    if dual_ok < n_blk:
        findings.append(AuditFinding("FIRE-01", "Fire Safety", "CRITICAL",
                                     f"Single-Staircase Blocks ({n_blk - dual_ok} of {n_blk} blocks)",
                                     "UBBL 2021 Cl. 166 & 194(b)",
                                     f"{n_blk - dual_ok} block(s) rely on <=1 staircase at +{top_floor_m:.1f}m height",
                                     "Min 2 remote staircases where topmost floor > 6.0 m",
                                     "Add a 2nd remote protected staircase per block."))

    # --- F-02: Travel Distance Compliance (13 pts) ---
    mean_trav = float(np.mean([b["pct_travel_ok"] for b in block_results])) if block_results else 0.0
    max_w_all = max((b["max_walk_m"] for b in block_results), default=0.0)
    f02_pts = 13.0 * (mean_trav / 100.0)
    score_items.append(ScoreItem("F-02", "Fire: Egress & Cores", "Escape Travel Distance Compliance (7th Schedule)",
                                 13.0, f02_pts, f"Mean {mean_trav:.1f}% floor area compliant (max walk {max_w_all:.1f}m)",
                                 "Keep dead-ends <=15m, two-way <=45/60m, underground carpark <=45m"))
    if mean_trav < 99.0:
        findings.append(AuditFinding("FIRE-02", "Fire Safety", "CRITICAL" if mean_trav < 80 else "HIGH",
                                     "Escape Travel Distance Exceeds UBBL 7th Schedule",
                                     "UBBL 2021 Cl. 165 & 7th Schedule",
                                     f"Only {mean_trav:.1f}% of footprint compliant; worst walk = {max_w_all:.1f} m",
                                     "<=15m dead-end; <=45m unsprink / UG carpark; <=60m sprink",
                                     "Add remote escape staircases in high-travel wings."))

    # --- F-03: Standard Core & >18m Fire Fighting Shaft (12 pts) ---
    c_checks = [
        1.0 if flight_mm >= T["stair_min_width_mm"] else 0.0,
        1.0 if tread_mm >= T["stair_min_tread_mm"] else 0.0,
        1.0 if landing_mm >= T["stair_min_landing_mm"] else 0.0,
        1.0 if door_mm >= T["exit_door_min_clear_mm"] else 0.0,
        1.0 if door_swings_in else 0.0,
        1.0 if (smoke_lobby or n_storeys_above <= 4) else 0.0,
        1.0 if (ff_lobby_m2 >= T["ff_access_lobby_min_m2"] or top_floor_m <= T["ff_shaft_trigger_height_m"]) else 0.0,
    ]
    f03_pts = 12.0 * (sum(c_checks) / len(c_checks))
    score_items.append(ScoreItem("F-03", "Fire: Egress & Cores", "Core Stair Geometry & >18m Fire Fighting Lobby (Cl. 106, 197B)",
                                 12.0, f03_pts, f"{int(sum(c_checks))}/{len(c_checks)} core checks passed (tread {tread_mm:.0f}mm, door {door_mm:.0f}mm, FF lobby {ff_lobby_m2:.1f}m2)",
                                 "Fix tread >=275mm, landing & door >=1,100mm, inward swing, >=6m2 FF lobby"))
    if sum(c_checks) < len(c_checks):
        findings.append(AuditFinding("FIRE-03", "Fire Safety", "CRITICAL",
                                     "Staircase Core & Fire Fighting Lobby Non-Compliances",
                                     "UBBL 2021 Cl. 106, 168, 173(2), 196, 197A/B",
                                     f"Tread {tread_mm:.0f}mm | Landing {landing_mm:.0f}mm | Door {door_mm:.0f}mm | FF Lobby {ff_lobby_m2:.1f}m2",
                                     "Tread >=275mm, Landing/Door >=1,100mm, swing in escape dir, >=6m2 FF lobby (>18m)",
                                     "Update standard CORE block once to resolve all cores globally."))

    # --- F-04: Active Fire Reach (30m HR, 45m DR) & Plant Rooms (11 pts) ---
    mean_hr = float(np.mean([b["pct_hr_30m_ok"] for b in block_results])) if block_results else 0.0
    mean_dr = float(np.mean([b["pct_dr_45m_ok"] for b in block_results])) if block_results else 0.0
    has_fcc = bool(util_cfg.get("has_fcc", False))
    has_pump = bool(util_cfg.get("has_fire_pump_room", False))
    f04_pts = 4.5 * (mean_hr / 100.0) + 4.5 * (mean_dr / 100.0) + (1.0 if has_fcc else 0.0) + (1.0 if has_pump else 0.0)
    score_items.append(ScoreItem("F-04", "Fire: Active & Passive", "Active Fire Reach (30m HR, 45m DR) & FCC/Pump Rooms (10th Sch.)",
                                 11.0, f04_pts, f"Hose Reel 30m: {mean_hr:.1f}% | Dry Riser 45m: {mean_dr:.1f}% | FCC={has_fcc}, Pump={has_pump}",
                                 "Add hose reel cabinets, dry risers, GF Fire Command Centre & Pump Room"))
    if mean_hr < 95.0 or mean_dr < 95.0 or not (has_fcc and has_pump):
        findings.append(AuditFinding("FIRE-04", "Fire Safety", "CRITICAL",
                                     "Active Fire Coverage Gaps & Missing Fire Plant Rooms",
                                     "UBBL 2021 Cl. 226A, 230, 10th Schedule, MS 1489",
                                     f"HR 30m cov = {mean_hr:.1f}%, DR 45m cov = {mean_dr:.1f}%, FCC={has_fcc}, Pump={has_pump}",
                                     "100% within 30m HR & 45m DR + GF 2-hr FCC & Sprinkler Pump Room",
                                     "Add dry riser shafts, corridor hose reels, GF FCC & Fire Pump Room."))

    # --- F-05: Perimeter Fire Access & Cladding (Cl. 140, 144) (12 pts) ---
    need_island = est_total_vol_m3 > T["island_site_volume_m3"]
    setback_ok = (min_setback_m >= T["fire_road_min_width_m"]) if min_setback_m < 900 else False
    cladding_ok = (min_setback_m >= T["cladding_boundary_m"] and top_floor_m <= 18.0) or bool(cfg.get("bs8414_cladding_specified", False))
    f05_pts = (8.0 if setback_ok else (8.0 * min(1.0, max(0.0, min_setback_m / 6.0)) if min_setback_m < 900 else 2.0)) + (4.0 if cladding_ok else 0.5)
    score_items.append(ScoreItem("F-05", "Fire: Active & Passive", "6.0m Fire Engine Access (Cl. 140) & BS 8414 Cladding (Cl. 144)",
                                 12.0, f05_pts, f"Min setback = {min_setback_m:.2f}m (Vol ~{est_total_vol_m3:,.0f} m3; top +{top_floor_m:.1f}m)",
                                 "Maintain >=6.0m perimeter fire road & specify BS 8414 non-combustible cladding"))
    if not setback_ok or not cladding_ok:
        findings.append(AuditFinding("FIRE-05", "Fire Safety", "CRITICAL" if min_setback_m < 2.0 else "HIGH",
                                     "Perimeter Fire Appliance Setback & External Cladding Trigger",
                                     "UBBL 2021 Cl. 140 & Cl. 144(1)",
                                     f"Min boundary setback = {min_setback_m:.2f} m; Est. Vol = {est_total_vol_m3:,.0f} m3; Top = +{top_floor_m:.1f} m",
                                     f">=6.0m fire road ({'Full Island Site >112k m3' if need_island else 'Perimeter access'}) & BS 8414 cladding (>18m or <2m)",
                                     "Pull building perimeter back >=6.0m & specify BS 8414 cladding."))

    # --- C-01: Carpark Ramps, Headroom & Bays (18 pts) ---
    ramp_ok = ramp_grad <= T["car_ramp_max_gradient"] + 1e-4
    est_clear_mm = (subb_f2f_m * 1000.0 - 1150.0) if has_basement else 3000.0  # Slab+beam+MEP deduction
    headroom_ok = est_clear_mm >= T["car_min_clear_headroom_mm"]
    stall_ok = all(w >= T["car_stall_min_w_m"] - 0.05 and l >= T["car_stall_min_l_m"] - 0.05 for w, l in parking_stalls) if parking_stalls else True
    aisle_ok = aisle_m >= T["car_aisle_min_m"] - 0.05
    c01_pts = (6.0 if ramp_ok else 0.0) + (5.0 if headroom_ok else 1.5) + (4.0 if stall_ok else 1.0) + (3.0 * min(1.0, aisle_m / 6.0))
    score_items.append(ScoreItem("C-01", "Carpark & Headroom", "Vehicular Ramps (<=1:8), Clear Headroom (>=2.2m), Bays & Aisles",
                                 18.0, c01_pts, f"Ramp 1:{1/ramp_grad:.1f} | Est Sub-B clear {est_clear_mm:.0f}mm | Aisle {aisle_m:.2f}m",
                                 "Keep ramps <=1:8 (+1:16 transitions), Sub-B F-to-F >=3.6-3.8m, aisles >=6.0m"))
    if not ramp_ok:
        findings.append(AuditFinding("CAR-01", "Carpark", "CRITICAL",
                                     "Vehicular Ramp Gradient Exceeds 1:8 Maximum",
                                     f"{pbt_info['planning_guideline']}",
                                     f"{ramp_run_m:.1f}m run for {ramp_rise_m:.1f}m rise = 1:{1/ramp_grad:.1f} ({ramp_grad*100:.1f}%)",
                                     "Max 1:8 (12.5%) + 1:16 transition zones",
                                     f"Extend ramp run to >= {ramp_rise_m*8 + 6:.0f} m."))
    if has_basement and not headroom_ok:
        findings.append(AuditFinding("CAR-02", "Carpark", "HIGH",
                                     "Sub-Basement Clear Headroom Deficit",
                                     f"{pbt_info['planning_guideline']} & MS 1184",
                                     f"Sub-B F-to-F = {subb_f2f_m:.2f}m -> est. ~{est_clear_mm:.0f}mm clear under beams & smoke ducts",
                                     ">=2,200 mm clear (2,400 mm OKU van)",
                                     "Lower Sub-Basement FFL by 0.8-1.0m or use shallow PT flat slab."))

    # --- O-01: OKU / Universal Design (10 pts) ---
    req_oku_bays = max(1, math.ceil(total_bays * T["oku_parking_min_ratio"]))
    oku_bay_ratio = min(1.0, oku_bays / req_oku_bays)
    o01_pts = (4.0 if (oku_ramps or gf_level_m <= 0.05) else 0.0) + 3.0 * oku_bay_ratio + (3.0 if oku_toilets else 1.0)
    score_items.append(ScoreItem("O-01", "OKU (MS 1184)", "Barrier-Free 1:12 Ramps, >=2% OKU Bays & Accessible Toilets",
                                 10.0, o01_pts, f"GF +{gf_level_m:.1f}m (1:12 ramps={oku_ramps}) | OKU bays {oku_bays}/{req_oku_bays} | Toilets={oku_toilets}",
                                 "Add 1:12 barrier-free ramps, >=2% (3.6x4.8m) OKU bays & OKU toilets"))
    if (gf_level_m > 0.05 and not oku_ramps) or oku_bays < req_oku_bays:
        findings.append(AuditFinding("OKU-01", "Universal Design", "HIGH",
                                     "Barrier-Free Access / OKU Provisions Incomplete",
                                     "MS 1184:2014 (UBBL Cl. 34A)",
                                     f"GF raised +{gf_level_m:.2f}m (1:12 ramp={oku_ramps}); OKU bays = {oku_bays}/{req_oku_bays}",
                                     f"1:12 ramps (>={gf_level_m*12+1.5:.1f}m) & >={req_oku_bays} OKU bays (3.6x4.8m)",
                                     "Add 1:12 ramps, OKU bays near lifts, OKU toilets & tactile paths."))

    # --- E-01: Statutory Utilities & MS 1525 (7 pts) ---
    u_flags = [
        bool(util_cfg.get("has_tnb_substation", False)),
        bool(util_cfg.get("has_refuse_chamber", False)),
        bool(util_cfg.get("has_spah_tank", False)),
        bool(util_cfg.get("has_osd_tank", False)),
        bool(util_cfg.get("has_ms1525_ottv", False)) or est_total_gfa_m2 < T["ms1525_gfa_trigger_m2"],
    ]
    e01_pts = 7.0 * (sum(u_flags) / len(u_flags))
    score_items.append(ScoreItem("E-01", "Utilities & MS 1525", "TNB Substation, SWCorp Refuse, SPAH, MSMA2 OSD & MS 1525 OTTV",
                                 7.0, e01_pts, f"{sum(u_flags)}/5 utility/sustainability allocations confirmed",
                                 "Allocate TNB PE/PPU, Refuse Chamber, SPAH, OSD & OTTV<=50 calc"))
    if sum(u_flags) < len(u_flags):
        findings.append(AuditFinding("ENV-01", "Utilities & MS 1525", "MEDIUM",
                                     "Missing Statutory Utilities or MS 1525 Envelope Check",
                                     f"UBBL Cl. 38A, MS 1525:2019, {pbt_info['spah_mandate']}",
                                     f"{sum(u_flags)}/5 allocations confirmed (GFA ~{est_total_gfa_m2:,.0f} m2)",
                                     "Dedicated TNB PE/PPU, Refuse, SPAH, OSD & OTTV<=50/RTTV<=25",
                                     "Reserve perimeter GF utility rooms & verify MS 1525 OTTV/RTTV."))

    # --- J-01: Jurisdiction & Code Basis (5 pts) ---
    jur_ok = bool(cfg.get("jurisdiction_verified", True))
    j01_pts = 5.0 if jur_ok else 1.0
    score_items.append(ScoreItem("J-01", "Jurisdiction", f"Governing PBT & Code Alignment ({pbt_info['example_pbts']})",
                                 5.0, j01_pts, f"Mapped to {pbt_info['building_code']} & {pbt_info['planning_act']}",
                                 "Confirm all drawing notes reference the exact local PBT & State UBBL"))

    total_score = round(sum(s.earned_pts for s in score_items), 1)

    # Preliminary Eurocode 2 column recommendation for typical 7.5m x 16.5m PT podium bay
    ec2_typical = eurocode2_column_sizing(
        trib_area_m2=float(cfg.get("structure", {}).get("typical_bay_x_m", 7.5)) *
                     float(cfg.get("structure", {}).get("typical_bay_y_m", 16.5)),
        n_suspended_floors=max(1, len(levels_sorted) - 1),
    )

    # Sort findings: Fire Safety first, then severity CRITICAL -> HIGH -> MEDIUM
    sev_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "PASS": 3}
    findings.sort(key=lambda f: (0 if f.domain == "Fire Safety" else 1, sev_rank.get(f.severity, 9), f.id))

    return {
        "project_name": cfg.get("project_name", os.path.basename(dxf_path)),
        "state": cfg.get("state", "selangor"),
        "pbt_info": pbt_info,
        "unit_to_m": unit_to_m,
        "site_area_m2": round(site_area_m2, 1),
        "site_perim_m": round(site_perim_m, 1),
        "est_total_gfa_m2": round(est_total_gfa_m2, 1),
        "est_total_vol_m3": round(est_total_vol_m3, 1),
        "top_floor_m": top_floor_m,
        "levels_m": levels_sorted,
        "core_pts": core_pts,
        "site_polys": site_polys,
        "block_results": block_results,
        "all_segs_m": [(a * unit_to_m, b * unit_to_m, c * unit_to_m, d * unit_to_m, l) for a, b, c, d, l in all_segs],
        "findings": findings,
        "score_items": score_items,
        "compliant_pct": total_score,
        "non_compliant_pct": round(100.0 - total_score, 1),
        "eurocode2": ec2_typical,
    }
