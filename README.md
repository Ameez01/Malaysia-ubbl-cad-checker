# Malaysia UBBL 2021 / BOMBA / MS 1184 CAD Compliance Checker

An open-source CAD pre-submission compliance auditor for Malaysian architectural projects (`.dxf` / `.dwg`). Measures floor plans directly from CAD geometry against **UBBL 1984 (Amendment 2021)**, **JBPM / BOMBA** fire safety rules, **MS 1184:2014 (OKU)**, **MS 1525:2019**, **State PBT Guidelines (GP Selangor / DBKL)**, and **Eurocode 2 (`MS EN 1992-1-1`)**.

Produces:
- **0–100% Statutory Compliance Score (`MSCI-100`)** so you can track design improvements across CAD revisions (`v1 -> v2 -> v3`)
- **Annotated Visual Audit Maps (PNG)** with `15 m` dead-end, `30 m` Hose Reel, and `45 m` Dry Riser / underground carpark reach rings
- **Downloadable A3 Landscape PDF Audit Atlas**
- **Formula-Driven Excel Compliance Register & Scorecard (`.xlsx`)**
- **Preliminary Eurocode 2 RC Blade Column Sizing** for Post-Tensioned (PT) podium bays
- **Reusable AI Agent Skill** (`.agents/skills/malaysia-ubbl-cad-auditor/SKILL.md`) for Antigravity, Claude Code, Codex, and Cursor

---

## Sample Output (Synthetic Demo DXF)

![MSCI-100 Statutory Compliance Scorecard](docs/demo_scorecard.png)

![Annotated CAD Visual Audit Map](docs/demo_map.png)

---

## Getting Started (3 Ways to Use)

### 1. Interactive Web App (Streamlit)
Run the drag-and-drop browser interface locally, or deploy it directly on [Streamlit Community Cloud](https://streamlit.io/cloud) (pointing to `app.py`):
```bash
pip install -r requirements.txt
streamlit run app.py
```
Upload any `.dxf` exported from AutoCAD, Revit, or Rhino (or try the **built-in demo DXF**), enter your floor-to-floor levels and core specifications, and download your A3 PDF Atlas and Excel scorecard in seconds.

### 2. Command-Line Tool (`.dxf` or `.dwg`)
```bash
pip install -r requirements.txt
python ubbl_check.py examples/sample_mixed_dev.dxf --config examples/sample_config.yaml --out ./audit_output
```
> **Note on `.dwg` files:** On Windows with AutoCAD installed, `ubbl_check.py` automatically creates a read-only copy and converts `.dwg -> .dxf` via headless `accoreconsole.exe` without disturbing any open AutoCAD session. On macOS, Linux, or machines without AutoCAD, export your drawing to `.dxf` first (via AutoCAD, Revit, Rhino, or ODA File Converter).

### 3. AI Agent Skill (Best for Unsorted Architectural DWGs)
Copy `.agents/skills/malaysia-ubbl-cad-auditor/` into your project or global `.agents/skills/` directory. Any AI coding agent that supports `SKILL.md` can then inspect unsorted architectural DWGs, map parking layouts, run UBBL 2021 compliance audits, and propose clash-free structural grids automatically.

---

## What It Checks (MSCI-100 Weighted Rubric)

| Domain | Weight | Key Malaysian Clauses Checked |
| :--- | :---: | :--- |
| **Fire: Means of Escape & Cores** | **37%** | Dual staircases `> 6 m` (`Cl. 166, 194(b)`), `15 m` dead-end & `45/60 m` travel (`7th Sch.`), `45 m` UG carpark cap (`Footnote x`), stair tread `>= 275 mm` (`Cl. 106`), landings & doors `>= 1,100 mm`, inward swing, Smoke Lobby (`Cl. 196`), `>= 6.0 m²` Fire Fighting Access Lobby `> 18 m` (`Cl. 197A/197B`) |
| **Fire: Active & Perimeter Access** | **23%** | `30 m` Hose Reel (`Cl. 226A / MS 1489`), `45 m` Dry Riser (`Cl. 230`), GF 2-hr FCC & Pump Room (`10th Sch.`), `6.0 m` Fire Engine perimeter road (`Cl. 140`, Island Site `> 112,000 m³`), `BS 8414` non-combustible cladding `< 2 m` / `> 18 m` (`Cl. 144`) |
| **Carpark, Ramps & Headroom** | **18%** | Ramp slope `<= 1:8` + `1:16` transitions, clear headroom `>= 2,200 mm` (`2,400 mm` OKU), stall size `>= 2.4 × 4.8 m`, clear aisle `>= 6.0 m` |
| **OKU / Universal Design** | **10%** | `1:12` barrier-free ramps (`MS 1184:2014 / Cl. 34A`), `>= 2%` OKU parking bays (`3.6 × 4.8 m`), OKU toilets & tactile paths |
| **Utilities & Sustainability** | **7%** | TNB `11 kV` PE/PPU, SWCorp Refuse Chamber, Selangor SPAH (`Sel. P.U. 40/2012`), JPS MSMA 2 OSD, `MS 1525:2019` OTTV/RTTV (`> 4,000 m²`) |
| **Jurisdiction & PBT Alignment** | **5%** | Selangor (`Act 172` / MPKL / MBPJ / MBSA) vs Kuala Lumpur (`Act 267` / DBKL) vs Penang / Johor |

---

## Project Structure
```text
malaysia-ubbl-cad-checker/
├── app.py                              # Drag-and-drop Streamlit web interface
├── ubbl_check.py                       # CLI tool (.dxf and Windows .dwg)
├── requirements.txt
├── examples/
│   ├── sample_mixed_dev.dxf            # 100% synthetic demo DXF (no private data!)
│   └── sample_config.yaml              # Editable project parameters & layer keywords
├── src/ubbl_checker/
│   ├── rules_malaysia.py               # UBBL 2021 / BOMBA / MS 1184 / Eurocode 2 rules
│   ├── dxf_analyzer.py                 # Geometric DXF measurement & MSCI-100 scorer
│   ├── visual_reporter.py              # Annotated PNG maps, Scorecard, Excel & A3 PDF
│   └── sample_generator.py             # Synthetic DXF generator
└── .agents/skills/malaysia-ubbl-cad-auditor/
    └── SKILL.md                        # Reusable AI agent skill
```

---

## Disclaimer
This tool is a **preliminary design-stage compliance pre-check** intended for architectural studio reviews and early feasibility checks. It does **not** constitute legal advice and does **not** replace formal statutory verification or endorsement by a registered **Principal Submitting Person (PSP)**, **Jabatan Bomba dan Penyelamat Malaysia (JBPM)**, Professional Engineer (Ir.), or the relevant **Pihak Berkuasa Tempatan (PBT)**.
