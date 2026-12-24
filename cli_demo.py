"""
cli_demo.py
=============
Runs the full WearScribe tool chain deterministically -- no LLM API key
required -- so the geometry/rendering/INP-generation core is demonstrable
at zero cost. This is what the agent (Pydantic AI or FastMCP/Claude
Desktop) orchestrates when a real LLM is in the loop; here the same five
tool calls are made directly, in the fixed order the system prompt
describes, on a case/run you specify.

Usage:
    python cli_demo.py --case 3 --run 10
    python cli_demo.py --vb 0.42   # skip the dataset, specify VB directly
"""

import argparse

from agent.tools import (
    explain_change,
    load_wear_measurement,
    render_profile,
    update_tool_geometry,
    write_inp,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", type=int, default=None)
    parser.add_argument("--run", type=int, default=None)
    parser.add_argument(
        "--vb",
        type=float,
        default=None,
        help="Specify VB (mm) directly, skipping the dataset lookup",
    )
    parser.add_argument("--name", type=str, default="demo")
    args = parser.parse_args()

    doc_mm = feed_mm_rev = None

    if args.vb is not None:
        vb_mm = args.vb
        print(f"Using directly specified VB = {vb_mm} mm")
    else:
        case, run = args.case or 3, args.run or 10
        print(f"1. load_wear_measurement(case={case}, run={run})")
        record = load_wear_measurement(case, run)
        print(
            f"   -> VB={record.VB} mm, DOC={record.DOC} mm, feed={record.feed} mm/rev, "
            f"material={'cast iron' if record.material == 1 else 'steel'}"
        )
        vb_mm, doc_mm, feed_mm_rev = record.VB, record.DOC, record.feed

    print(f"\n2. update_tool_geometry(vb_mm={vb_mm})")
    geom = update_tool_geometry(vb_mm)
    print(
        f"   -> wear_land_length={geom.wear_land_length_mm:.3f} mm, "
        f"lost_area={geom.lost_area_mm2:.4f} mm^2 "
        f"({geom.lost_area_fraction * 100:.1f}% of sharp cross-section)"
    )

    print("\n3. render_profile(...)")
    render_result = render_profile(geom.profile, name=args.name)
    print(f"   -> PNG: {render_result.png_path}")
    print(f"   -> DXF: {render_result.dxf_path}")

    print("\n4. write_inp(...)")
    inp_result = write_inp(geom.profile, name=args.name)
    print(f"   -> INP: {inp_result.inp_path}")

    print("\n5. explain_change(...)")
    explanation = explain_change(vb_mm, geom.lost_area_fraction, doc_mm, feed_mm_rev)
    print(f"\n{explanation.narrative}")


if __name__ == "__main__":
    main()
