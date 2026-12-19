---
name: malaysia-ubbl-cad-auditor
description: Audits Malaysian architectural CAD drawings (.dwg / .dxf) directly against UBBL 1984 / Amendment 2021, JBPM/BOMBA fire standards, MS 1184:2014 (OKU), MS 1525:2019, state planning guidelines (GP Selangor Edisi 4 / DBKL), and Eurocode 2 (MS EN 1992-1-1). Computes a repeatable 0-100% Compliance Score (MSCI-100), generates annotated visual audit maps, A3 PDF Atlases, Excel registers, and proposes clash-free isolated structural grids aligned to parking spines.
---

# Malaysia UBBL 2021 & Structural Grid CAD Auditor Skill

Use this skill whenever an architect or student asks to evaluate a Malaysian `.dwg` or `.dxf` masterplan/floorplan against Malaysian building regulations, measure non-compliances directly from CAD geometry, track compliance by `%`, or propose a clash-free structural grid.

## Workflow

1. **Non-Destructive CAD Extraction:**
   - Never kill, close, or overwrite an open/locked `.dwg` (`.dwl`/`.dwl2`).
   - Export `.dwg` read-only via headless `accoreconsole.exe` (`_.DXFOUT`) or parse `.dxf` directly with `ezdxf`.
   - Always transform block geometry recursively with `entity.matrix44()` (never rely on `virtual_entities()` for mirrored `xscale = -1` core blocks).

2. **Jurisdiction & Vertical Trigger Verification:**
   - Verify the exact Malaysian State & Local Authority (PBT) from coordinates/postcode (e.g., Selangor = Act 172 + Selangor UBBL `Sel. P.U. 26/1985` + GP Selangor Edisi 4; Kuala Lumpur = Act 267 + FTKL By-Laws 1985 + DBKL).
   - Compute topmost floor height above external ground and flag statutory triggers:
     - `> 6.0 m` → Single-staircase prohibition (`UBBL Cl. 194(b)`)
     - `> 9.0 m` → Compartment floors (`UBBL Cl. 137`)
     - `> 18.0 m` → Fire Fighting Shaft + `>= 6.0 m²` Fire Fighting Access Lobby (`Cl. 197A/197B`) + `BS 8414` non-combustible cladding (`Cl. 144`)
     - `> 112,000 m³` total volume → Island Site full-perimeter `6.0 m` fire appliance road (`Cl. 140`)

3. **Direct Geometric CAD Measurements:**
   - **Means of Escape (`Cl. 165, 166, 7th Sch.`):** `<= 15 m` dead-end, `<= 45 m` underground carpark (Footnote `x`, even if sprinklered!) / unsprinklered, `<= 60 m` sprinklered 2-way (apply `1.25×` walking-path factor).
   - **Standard Core Block (`Cl. 106, 168, 173(2), 186, 196, 197B`):** Stair width `>= 1,100 mm`, tread `>= 275 mm`, riser `<= 180 mm`, landings `>= 1,100 mm`, exit door clear `>= 1,100 mm`, door swings INWARD into stair on upper/basement floors (OUTWARD at GF), Smoke Lobby & `>= 6.0 m²` Fire Fighting Access Lobby.
   - **Active Fire (`Cl. 226A, 230, 10th Sch.`):** `30 m` Hose Reel reach, `45 m` Dry Riser reach, GF 2-hr Fire Command Centre (FCC), Fire Pump/Tank Room, MS 1780 smoke control.
   - **Carpark, OKU & Utilities:** Ramps `<= 1:8` (+ `1:16` transitions), headroom `>= 2,200 mm` (`2,400 mm` OKU), stalls `>= 2.4 × 4.8 m`, aisles `>= 6.0 m`, OKU `1:12` ramps & `>= 2%` (`3.6 × 4.8 m`) bays, TNB PE/PPU, SWCorp Refuse, SPAH, MSMA 2 OSD, MS 1525 OTTV/RTTV (`> 4,000 m²`).

4. **Repeatable 0–100% Score (`MSCI-100`) & Visual Deliverables:**
   - Score Fire Safety (`60%`), Carpark & Headroom (`18%`), OKU (`10%`), Utilities/MS 1525 (`7%`), and Jurisdiction (`5%`).
   - Output annotated PNG visual audit maps (Fire Safety first, Most Critical → Least Critical), an A3 Landscape PDF Atlas, and a formula-driven Excel register.

5. **Clash-Free Isolated Structural Grid Proposal (Optional):**
   - Detect dominant parking stall divider angles & exact `2.50 m` stall lines (`7.50 m` = 3-bay module) and back-to-back island spines (`16.5–18.7 m` PT Band-Beam clear spans).
   - Assign isolated parcel grids separated by `50 mm` expansion joints, size RC blade columns via Eurocode 2 (`MS EN 1992-1-1`), verify `0` driving-aisle clashes, and draw onto toggleable `STR-*` layers in a safe working-copy `.dwg`.
