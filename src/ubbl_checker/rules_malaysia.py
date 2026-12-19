"""Malaysian Statutory Building Code Rules (UBBL 1984 / 2021, JBPM/BOMBA, MS 1184, MS 1525, Eurocode 2)."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# =========================================================================
# 1. MALAYSIAN STATE / PBT REGULATORY BASIS RESOLVER
# =========================================================================
PBT_CODES: Dict[str, Dict[str, str]] = {
    "selangor": {
        "building_code": "Selangor UBBL (Sel. P.U. 26/1985) + UBBL Amendment 2021",
        "planning_act": "Town and Country Planning Act 1976 (Act 172)",
        "planning_guideline": "MGPPPNS Edisi Keempat (GP Selangor)",
        "spah_mandate": "Mandatory Selangor SPAH Rainwater Harvesting (Sel. P.U. 40/2012)",
        "example_pbts": "MPKL, MBPJ, MBSA, MBSJ, MPKj, MBDK, MPAJ, MPS",
    },
    "kuala_lumpur": {
        "building_code": "FTKL Building By-Laws 1985 + UBBL Amendment 2021",
        "planning_act": "Federal Territory (Planning) Act 1982 (Act 267)",
        "planning_guideline": "KL City Plan (PTKL 2040) & DBKL Guidelines",
        "spah_mandate": "DBKL SPAH / Rainwater Harvesting Requirement",
        "example_pbts": "DBKL",
    },
    "penang": {
        "building_code": "Penang UBBL (Pg. P.U.) + UBBL Amendment 2021",
        "planning_act": "Town and Country Planning Act 1976 (Act 172)",
        "planning_guideline": "MBPP / MBSP Planning & Carpark Guidelines",
        "spah_mandate": "Penang Rainwater Harvesting & Green Building Guidelines",
        "example_pbts": "MBPP, MBSP",
    },
    "johor": {
        "building_code": "Johor UBBL (J. P.U.) + UBBL Amendment 2021",
        "planning_act": "Town and Country Planning Act 1976 (Act 172)",
        "planning_guideline": "PLANMalaysia Johor / MBJB / MBIP Guidelines",
        "spah_mandate": "Johor SPAH Rainwater Harvesting Mandate",
        "example_pbts": "MBJB, MBIP, MBPG",
    },
    "other_peninsular": {
        "building_code": "State-gazetted UBBL 1984 + UBBL Amendment 2021",
        "planning_act": "Town and Country Planning Act 1976 (Act 172)",
        "planning_guideline": "PLANMalaysia GP & Local PBT Rancangan Tempatan",
        "spah_mandate": "Check State UBBL Cl. 115 SPAH gazettement",
        "example_pbts": "Local PBT (Majlis Bandaraya / Perbandaran / Daerah)",
    },
}


# =========================================================================
# 2. CORE UBBL 2021 / JBPM / MS 1184 STATUTORY THRESHOLDS
# =========================================================================
UBBL_THRESHOLDS = {
    # Means of escape & travel distances (UBBL 2021 Cl. 165, 166, 194, 7th Sch.)
    "single_stair_max_height_m": 6.0,          # Cl. 194(b)
    "dead_end_max_m": 15.0,                    # 7th Schedule
    "travel_unsprinklered_max_m": 45.0,        # 7th Schedule (commercial/office)
    "travel_sprinklered_max_m": 60.0,          # 7th Schedule (sprinklered, 2-way)
    "travel_underground_carpark_max_m": 45.0,  # 7th Schedule Footnote x (strict 45m cap!)
    "walking_path_factor": 1.25,               # Orthogonal walk vs Euclidean direct
    # Staircase & Core Geometry (UBBL 2021 Cl. 106, 168, 173, 196, 197A/B)
    "stair_min_width_mm": 1100.0,              # Commercial / public min flight width
    "stair_min_tread_mm": 275.0,               # UBBL 2021 Cl. 106(1) (raised from 255mm!)
    "stair_max_riser_mm": 180.0,               # UBBL Cl. 106(1)
    "stair_min_landing_mm": 1100.0,            # Cl. 106(2) >= stair width
    "exit_door_min_clear_mm": 1100.0,          # Must not narrow stair width
    "ff_shaft_trigger_height_m": 18.0,         # Cl. 197A / 197B (>18m topmost floor)
    "ff_access_lobby_min_m2": 6.0,             # Cl. 197B
    "compartment_floor_trigger_m": 9.0,        # Cl. 137 (>9m above ground)
    # Active Fire & Perimeter Access (Cl. 140, 144, 226A, 230)
    "hose_reel_max_reach_m": 30.0,             # MS 1489 / Cl. 226A
    "dry_riser_max_reach_m": 45.0,             # Cl. 230
    "island_site_volume_m3": 112000.0,         # Cl. 140 (>112,000 m3 -> full perimeter 6m road)
    "fire_road_min_width_m": 6.0,              # Cl. 140 (30-tonne BOMBA aerial ladder)
    "cladding_boundary_m": 2.0,                # Cl. 144 (<2.0m or >18m -> BS 8414 non-comb.)
    # Carpark, Ramps & Headroom (GP Selangor / MPKL / DBKL)
    "car_stall_min_w_m": 2.4,
    "car_stall_min_l_m": 4.8,
    "car_aisle_min_m": 6.0,                    # 90-degree two-way aisle
    "car_ramp_max_gradient": 1.0 / 8.0,        # 1:8 (12.5%) max
    "car_sloped_parking_max_gradient": 1.0 / 20.0,  # 1:20 (5%) max for parked stalls
    "car_min_clear_headroom_mm": 2200.0,
    "oku_van_clear_headroom_mm": 2400.0,
    # OKU / Universal Design (MS 1184:2014 / UBBL Cl. 34A)
    "oku_ramp_max_gradient": 1.0 / 12.0,       # 1:12 max
    "oku_parking_min_ratio": 0.02,             # >= 2% of total bays
    "oku_stall_min_w_m": 3.6,
    "oku_stall_min_l_m": 4.8,
    # Energy Efficiency (MS 1525:2019 / UBBL Cl. 38A)
    "ms1525_gfa_trigger_m2": 4000.0,
    "ms1525_max_ottv": 50.0,
    "ms1525_max_rttv": 25.0,
}


@dataclass
class AuditFinding:
    id: str
    domain: str
    severity: str       # CRITICAL, HIGH, MEDIUM, PASS
    title: str
    clause: str
    measured: str
    required: str
    remediation: str
    status: str = "OPEN"


@dataclass
class ScoreItem:
    code: str
    domain: str
    criterion: str
    max_pts: float
    earned_pts: float
    basis: str
    next_action: str


def eurocode2_column_sizing(
    trib_area_m2: float,
    n_suspended_floors: int,
    gk_kn_m2: float = 10.0,
    qk_kn_m2: float = 4.0,
    is_carpark: bool = False,
    blade_width_mm: int = 500,
) -> Dict[str, object]:
    """Preliminary Eurocode 2 (MS EN 1992-1-1) gravity load takedown & RC blade column sizer."""
    if is_carpark:
        gk_kn_m2 = 9.2
        qk_kn_m2 = 2.5
    alpha_n = 0.72 if n_suspended_floors >= 5 else (0.85 if n_suspended_floors >= 3 else 1.0)
    w_ult = 1.35 * gk_kn_m2 + 1.50 * (qk_kn_m2 * alpha_n)
    n_ed = w_ult * trib_area_m2 * n_suspended_floors + 250.0  # kN incl. col self-weight

    # Choose concrete grade C40/50 or C50/60 based on load magnitude
    f_ck = 50.0 if n_ed > 9500.0 else 40.0
    grade = "C50/60" if f_ck == 50.0 else "C40/50"
    f_cd = 0.85 * f_ck / 1.5  # MPa
    f_yd = 500.0 / 1.15       # MPa (Grade 500B rebar)

    # Target axial concrete ratio nu <= 0.75 (ductile Eurocode column)
    req_ac_mm2 = (n_ed * 1000.0) / (0.72 * f_cd)
    depth_mm = max(600, int(((req_ac_mm2 / blade_width_mm) + 99) // 100) * 100)
    ac_mm2 = blade_width_mm * depth_mm
    nu = (n_ed * 1000.0) / (ac_mm2 * f_cd)
    n_rd = (ac_mm2 * f_cd + 0.025 * ac_mm2 * f_yd) / 1000.0  # kN @ 2.5% rebar
    util_pct = (n_ed / n_rd) * 100.0

    return {
        "trib_area_m2": round(trib_area_m2, 1),
        "n_floors": n_suspended_floors,
        "n_ed_kN": round(n_ed, 0),
        "grade_base": grade,
        "size_base_mm": f"{blade_width_mm} x {depth_mm}",
        "size_upper_mm": "400 x 800 (C35/45)" if n_suspended_floors >= 5 else f"{blade_width_mm} x {max(500, depth_mm - 200)} (C35/45)",
        "n_rd_kN": round(n_rd, 0),
        "util_pct": round(util_pct, 1),
        "nu_concrete": round(nu, 2),
        "fire_rating": "REI 120 (2-Hr, cover 40mm, MS EN 1992-1-2)",
    }


def resolve_pbt_info(state_key: str) -> Dict[str, str]:
    key = (state_key or "selangor").strip().lower().replace(" ", "_")
    if "kl" in key or "kuala" in key or "dbkl" in key:
        return PBT_CODES["kuala_lumpur"]
    if "penang" in key or "pulau" in key:
        return PBT_CODES["penang"]
    if "johor" in key:
        return PBT_CODES["johor"]
    if "selangor" in key or "mpkl" in key or "mbpj" in key or "mbsa" in key:
        return PBT_CODES["selangor"]
    return PBT_CODES["other_peninsular"]
