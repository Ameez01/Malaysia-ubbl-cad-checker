#!/usr/bin/env python3
"""CLI Entrypoint for Malaysia UBBL 2021 / BOMBA / MS 1184 / Eurocode 2 CAD Compliance Checker."""

import argparse
import os
import sys
import tempfile
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from ubbl_checker.dxf_analyzer import analyze_dxf, convert_dwg_to_dxf
from ubbl_checker.visual_reporter import (
    export_excel_register,
    export_pdf_atlas,
    render_audit_map,
    render_scorecard_dashboard,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit a Malaysian architectural DXF/DWG against UBBL 2021, JBPM/BOMBA, MS 1184 & Eurocode 2."
    )
    parser.add_argument("cad_file", help="Path to input .dxf (or .dwg if AutoCAD is installed locally)")
    parser.add_argument("--config", "-c", default="examples/sample_config.yaml", help="Path to YAML project config")
    parser.add_argument("--out", "-o", default="audit_output", help="Output directory for maps, PDF & Excel")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    os.makedirs(args.out, exist_ok=True)
    cad_path = os.path.abspath(args.cad_file)

    tmp_dir = None
    try:
        if cad_path.lower().endswith(".dwg"):
            tmp_dir = tempfile.TemporaryDirectory()
            dxf_path = convert_dwg_to_dxf(cad_path, os.path.join(tmp_dir.name, "converted.dxf"))
        else:
            dxf_path = cad_path

        print(f"Auditing {os.path.basename(cad_path)} against Malaysian statutory codes ({cfg.get('state', 'selangor')})...")
        res = analyze_dxf(dxf_path, cfg)

        map_png = render_audit_map(res, os.path.join(args.out, "visual_audit_map.png"))
        score_png = render_scorecard_dashboard(res, os.path.join(args.out, "compliance_scorecard.png"))
        out_xlsx = export_excel_register(res, os.path.join(args.out, "Compliance_Audit_Register.xlsx"))
        out_pdf = export_pdf_atlas(res, map_png, score_png, os.path.join(args.out, "Visual_Compliance_Audit_Atlas.pdf"))

        print("\n================ AUDIT SUMMARY (MSCI-100) ================")
        print(f"  Project         : {res['project_name']}")
        print(f"  Jurisdiction    : {res['pbt_info']['building_code']}")
        print(f"  Compliant Score : {res['compliant_pct']:.1f}%  |  Non-Compliant: {res['non_compliant_pct']:.1f}%")
        print(f"  Findings Raised : {len(res['findings'])}")
        for fnd in res["findings"]:
            print(f"    [{fnd.severity:8s}] {fnd.id}: {fnd.title} ({fnd.clause})")
        print("\nGenerated Deliverables:")
        print(f"  - A3 PDF Atlas   : {out_pdf}")
        print(f"  - Excel Register : {out_xlsx}")
        print(f"  - Visual Map PNG : {map_png}")
        print(f"  - Scorecard PNG  : {score_png}")
        return 0
    finally:
        if tmp_dir is not None:
            tmp_dir.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
