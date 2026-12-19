"""Streamlit Web App — Drag-and-Drop Malaysia UBBL 2021 / BOMBA / MS 1184 CAD Compliance Checker."""

import os
import sys
import tempfile

import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from ubbl_checker.dxf_analyzer import analyze_dxf
from ubbl_checker.visual_reporter import (
    export_excel_register,
    export_pdf_atlas,
    render_audit_map,
    render_scorecard_dashboard,
)

st.set_page_config(page_title="Malaysia UBBL 2021 CAD Checker", layout="wide")
st.title("Malaysia UBBL 2021 / BOMBA / MS 1184 CAD Compliance Checker")
st.caption(
    "Preliminary design-stage pre-check for Malaysian architecture studios & practices. "
    "Upload a DXF (exported from AutoCAD / Revit / Rhino) to compute your 0-100% score, annotated visual maps, A3 PDF Atlas & Excel register."
)

with st.sidebar:
    st.header("1. Project & Site Basis")
    proj_name = st.text_input("Project Name", "Mixed-Use Development")
    state = st.selectbox("Malaysian State / PBT", ["selangor", "kuala_lumpur", "penang", "johor", "other_peninsular"])
    levels_str = st.text_input("Floor Levels FFL (m, comma-separated)", "-2.0, 1.0, 5.0, 8.2, 11.4, 14.6, 17.8, 21.0")
    sprinklered = st.checkbox("Building Fully Sprinklered (UBBL 10th Sch.)", value=True)

    st.header("2. Standard Core & Stair Specs")
    tread_mm = st.number_input("Stair Tread Depth (mm, min 275)", value=255.0, step=5.0)
    flight_mm = st.number_input("Stair Flight Clear Width (mm, min 1100)", value=1100.0, step=50.0)
    landing_mm = st.number_input("Stair Top/Bottom Landing (mm, min 1100)", value=1100.0, step=50.0)
    door_mm = st.number_input("Exit Door Clear Width (mm, min 1100)", value=950.0, step=50.0)
    door_in = st.checkbox("Stair Door Swings in Direction of Escape", value=False)
    smoke_lobby = st.checkbox("Protected Smoke Lobby Provided", value=False)
    ff_lobby = st.number_input("Fire Fighting Access Lobby Area (m2, min 6.0 if >18m)", value=0.0, step=0.5)

    st.header("3. Carpark, OKU & Utilities")
    ramp_run = st.number_input("Vehicular Ramp Straight Run (m)", value=12.0, step=1.0)
    ramp_rise = st.number_input("Vehicular Ramp Vertical Rise/Drop (m)", value=3.0, step=0.5)
    aisle_m = st.number_input("Clear Carpark Aisle Width (m, min 6.0)", value=6.0, step=0.1)
    oku_bays = st.number_input("OKU Parking Bays Provided", value=0, step=1)
    oku_ramps = st.checkbox("1:12 Barrier-Free OKU Ramps Provided", value=False)
    oku_toilets = st.checkbox("OKU Toilets & Tactile Paving Detailed", value=False)
    has_fcc = st.checkbox("GF Fire Command Centre (FCC) Allocated", value=False)
    has_pump = st.checkbox("Fire Pump / Sprinkler Tank Room Allocated", value=False)
    has_tnb = st.checkbox("TNB Substation (PE/PPU) Allocated", value=False)
    has_refuse = st.checkbox("SWCorp Refuse Chamber Allocated", value=False)
    has_spah = st.checkbox("SPAH Rainwater Tank Allocated", value=False)
    has_osd = st.checkbox("MSMA 2 OSD Tank Allocated", value=False)
    has_ottv = st.checkbox("MS 1525 OTTV/RTTV Verified", value=False)

    st.header("4. DXF Layer Keywords")
    lay_site = st.text_input("Site Boundary Layer Keyword", "SITE, BOUNDARY")
    lay_bldg = st.text_input("Building Footprint Layer Keyword", "FOOTPRINT, BUILDING, BLDG")
    lay_core = st.text_input("Stair/Lift Core Layer Keyword", "CORE, STAIR")
    lay_park = st.text_input("Parking Bays Layer Keyword", "PARK, BAY")

uploaded = st.file_uploader("Upload DXF Drawing (.dxf)", type=["dxf"])
use_demo = st.checkbox("Or run on built-in synthetic demo DXF", value=(uploaded is None))

if st.button("Run UBBL Compliance Audit", type="primary"):
    levels = [float(x.strip()) for x in levels_str.split(",") if x.strip()]
    cfg = {
        "project_name": proj_name,
        "state": state,
        "floor_levels_m": levels,
        "sprinklered": sprinklered,
        "layers": {
            "site_boundary": [x.strip() for x in lay_site.split(",") if x.strip()],
            "footprint": [x.strip() for x in lay_bldg.split(",") if x.strip()],
            "cores": [x.strip() for x in lay_core.split(",") if x.strip()],
            "parking": [x.strip() for x in lay_park.split(",") if x.strip()],
        },
        "core_spec": {
            "tread_mm": tread_mm,
            "flight_width_mm": flight_mm,
            "landing_mm": landing_mm,
            "exit_door_clear_mm": door_mm,
            "door_swings_direction_of_escape": door_in,
            "has_smoke_lobby": smoke_lobby,
            "ff_access_lobby_m2": ff_lobby,
        },
        "carpark": {
            "ramp_straight_run_m": ramp_run,
            "ramp_rise_m": ramp_rise,
            "aisle_width_m": aisle_m,
            "oku_bays_provided": oku_bays,
        },
        "oku": {"has_1_12_ramps": oku_ramps, "has_oku_toilets": oku_toilets},
        "utilities": {
            "has_fcc": has_fcc,
            "has_fire_pump_room": has_pump,
            "has_tnb_substation": has_tnb,
            "has_refuse_chamber": has_refuse,
            "has_spah_tank": has_spah,
            "has_osd_tank": has_osd,
            "has_ms1525_ottv": has_ottv,
        },
    }

    with tempfile.TemporaryDirectory() as td:
        if uploaded is not None:
            dxf_path = os.path.join(td, uploaded.name)
            with open(dxf_path, "wb") as f:
                f.write(uploaded.getbuffer())
        else:
            dxf_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples", "sample_mixed_dev.dxf")

        res = analyze_dxf(dxf_path, cfg)
        map_png = render_audit_map(res, os.path.join(td, "visual_audit_map.png"))
        score_png = render_scorecard_dashboard(res, os.path.join(td, "compliance_scorecard.png"))
        xlsx_path = export_excel_register(res, os.path.join(td, "Compliance_Audit_Register.xlsx"))
        pdf_path = export_pdf_atlas(res, map_png, score_png, os.path.join(td, "Visual_Compliance_Audit_Atlas.pdf"))

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Compliant Score", f"{res['compliant_pct']:.1f}%")
        c2.metric("Non-Compliant Deficit", f"{res['non_compliant_pct']:.1f}%")
        c3.metric("Top Floor Level", f"+{res['top_floor_m']:.1f} m")
        c4.metric("Eurocode 2 Base Col", f"{res['eurocode2']['size_base_mm']} mm")

        col_dl1, col_dl2 = st.columns(2)
        with open(pdf_path, "rb") as f:
            col_dl1.download_button("Download A3 PDF Visual Audit Atlas", f.read(), file_name="Visual_Compliance_Audit_Atlas.pdf", mime="application/pdf")
        with open(xlsx_path, "rb") as f:
            col_dl2.download_button("Download Excel Compliance Register", f.read(), file_name="Compliance_Audit_Register.xlsx")

        st.image(score_png, caption="0-100% Statutory Compliance Scorecard (MSCI-100)", use_container_width=True)
        st.image(map_png, caption="Annotated CAD Visual Audit Map", use_container_width=True)

        st.subheader("Prioritized Non-Compliance Register")
        st.table([
            {"ID": f.id, "Severity": f.severity, "Issue": f.title, "Clause": f.clause, "Measured": f.measured, "Fix": f.remediation}
            for f in res["findings"]
        ])
