"""Generate a 100% synthetic sample Malaysian mixed-use masterplan DXF for open-source testing & demos."""

import os
import ezdxf


def create_sample_dxf(out_path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 4  # Millimetres
    msp = doc.modelspace()

    # Create clean standard layers
    for name, color in [
        ("SITE-BOUNDARY", 1),
        ("BLDG-FOOTPRINT", 7),
        ("CORE-STAIR", 5),
        ("PARKING-BAYS", 8),
        ("TEXT-LABELS", 3),
    ]:
        doc.layers.add(name, color=color)

    # 1. Site Boundary (140m x 95m = 13,300 m2)
    msp.add_lwpolyline([(0, 0), (140000, 0), (140000, 95000), (0, 95000)], close=True, dxfattribs={"layer": "SITE-BOUNDARY"})

    # 2. Block A (West Retail + Event Block, 48m x 32m — intentionally touches 1.5m West setback & has only 1 core!)
    msp.add_lwpolyline([(1500, 12000), (49500, 12000), (49500, 44000), (1500, 44000)], close=True, dxfattribs={"layer": "BLDG-FOOTPRINT"})
    msp.add_lwpolyline([(4000, 22000), (11000, 22000), (11000, 29000), (4000, 29000)], close=True, dxfattribs={"layer": "CORE-STAIR"})
    msp.add_text("BLOCK A: RETAIL / EVENT (1 STAIR)", dxfattribs={"layer": "TEXT-LABELS", "height": 1800, "insert": (14000, 28000)})

    # 3. Block B (East Commercial & Office Block, 68m x 30m — 2 cores properly spaced 44m apart, 10m setback!)
    msp.add_lwpolyline([(62000, 14000), (130000, 14000), (130000, 44000), (62000, 44000)], close=True, dxfattribs={"layer": "BLDG-FOOTPRINT"})
    msp.add_lwpolyline([(70000, 24000), (77000, 24000), (77000, 31000), (70000, 31000)], close=True, dxfattribs={"layer": "CORE-STAIR"})
    msp.add_lwpolyline([(114000, 24000), (121000, 24000), (121000, 31000), (114000, 31000)], close=True, dxfattribs={"layer": "CORE-STAIR"})
    msp.add_text("BLOCK B: OFFICE / RETAIL (2 STAIRS)", dxfattribs={"layer": "TEXT-LABELS", "height": 1800, "insert": (80000, 28000)})

    # 4. Block C (North Carpark Deck, 75m x 30m — 1 stair at East corner -> triggers >45m travel!)
    msp.add_lwpolyline([(12000, 58000), (87000, 58000), (87000, 88000), (12000, 88000)], close=True, dxfattribs={"layer": "BLDG-FOOTPRINT"})
    msp.add_lwpolyline([(78000, 62000), (85000, 62000), (85000, 69000), (78000, 69000)], close=True, dxfattribs={"layer": "CORE-STAIR"})
    msp.add_text("BLOCK C: MSCP (1 STAIR)", dxfattribs={"layer": "TEXT-LABELS", "height": 1800, "insert": (28000, 72000)})

    # Draw sample 2.5m x 5.0m parking bays inside Block C
    for row_y in (60000, 71500, 81500):
        for i in range(22):
            bx = 16000 + i * 2500
            msp.add_lwpolyline([(bx, row_y), (bx + 2500, row_y), (bx + 2500, row_y + 5000), (bx, row_y + 5000)],
                               close=True, dxfattribs={"layer": "PARKING-BAYS"})

    doc.saveas(out_path)
    return out_path


if __name__ == "__main__":
    create_sample_dxf(os.path.join("examples", "sample_mixed_dev.dxf"))
