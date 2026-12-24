"""
tools.py
==========
The five typed Python functions WearScribe's agent calls. Written as plain
functions with Pydantic models for input/output, so the exact same code is
usable three ways: (1) directly, from a script; (2) wrapped as Pydantic AI
tools (agent/pydantic_agent.py); (3) wrapped as FastMCP tools
(agent/mcp_server.py) so the identical toolset is drivable from Claude
Desktop.

Keeping the tools framework-agnostic is deliberate: it is what makes "two
demos, one codebase" possible, and it is good practice regardless of which
agent framework ends up calling them.
"""

import os

from pydantic import BaseModel, Field

from data.wear_dataset import WearRecord
from data.wear_dataset import load_wear_measurement as _load_wear_measurement
from geometry.inp_writer import write_inp as _write_inp
from geometry.render import render_dxf, render_png
from geometry.tool_profile import ToolParameters, ToolProfile, apply_flank_wear, build_sharp_profile

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "outputs")


# ---------------------------------------------------------------------------
# Tool 1: load_wear_measurement
# ---------------------------------------------------------------------------
def load_wear_measurement(case: int, run: int) -> WearRecord:
    """
    Look up a flank-wear (VB) measurement from the wear dataset for a given
    case and run number. Returns the measured VB (mm) plus the cutting
    parameters (DOC, feed, material) used for that case.
    """
    return _load_wear_measurement(case, run)


# ---------------------------------------------------------------------------
# Tool 2: update_tool_geometry
# ---------------------------------------------------------------------------
class GeometryUpdateResult(BaseModel):
    profile: ToolProfile
    wear_land_length_mm: float
    lost_area_mm2: float
    lost_area_fraction: float = Field(
        ..., description="Fraction of the sharp tool's cross-sectional area lost to wear"
    )


def update_tool_geometry(
    vb_mm: float,
    rake_deg: float = 5.0,
    clearance_deg: float = 7.0,
    edge_radius_mm: float = 0.02,
) -> GeometryUpdateResult:
    """
    Mutate the parametric 2D cutting-edge cross-section to reflect a given
    flank wear width (VB, mm), per ISO 3685. Returns the new profile
    (vertex list) plus derived quantities: wear-land length and the
    cross-sectional area lost relative to the sharp tool.
    """
    params = ToolParameters(rake_deg=rake_deg, clearance_deg=clearance_deg, edge_radius_mm=edge_radius_mm)
    sharp = build_sharp_profile(params)
    worn = apply_flank_wear(params, vb_mm)

    sharp_area = abs(_shoelace(sharp.vertices))
    fraction = worn.lost_area_mm2 / sharp_area if sharp_area > 0 else 0.0

    return GeometryUpdateResult(
        profile=worn,
        wear_land_length_mm=worn.wear_land_length_mm,
        lost_area_mm2=worn.lost_area_mm2,
        lost_area_fraction=round(fraction, 4),
    )


def _shoelace(vertices):
    n = len(vertices)
    area = 0.0
    for i in range(n):
        x1, y1 = vertices[i]
        x2, y2 = vertices[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return area / 2.0


# ---------------------------------------------------------------------------
# Tool 3: render_profile
# ---------------------------------------------------------------------------
class RenderResult(BaseModel):
    png_path: str
    dxf_path: str


def render_profile(profile: ToolProfile, name: str = "profile") -> RenderResult:
    """
    Render a tool profile as a PNG (sharp-vs-worn overlay) and a DXF file
    (openable in any CAD viewer, no license required).
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    png_path = os.path.join(OUTPUT_DIR, f"{name}.png")
    dxf_path = os.path.join(OUTPUT_DIR, f"{name}.dxf")
    render_png(profile, png_path)
    render_dxf(profile, dxf_path)
    return RenderResult(png_path=png_path, dxf_path=dxf_path)


# ---------------------------------------------------------------------------
# Tool 4: write_inp
# ---------------------------------------------------------------------------
class InpResult(BaseModel):
    inp_path: str


def write_inp(profile: ToolProfile, name: str = "profile") -> InpResult:
    """
    Generate an Abaqus-ready .inp snippet (*NODE / *NSET) for the worn
    tool-profile boundary, via a Jinja2 template -- the same
    generation-from-measured-boundary pattern used in the author's real
    Abaqus automation workflow, applied here to a synthetic profile.
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    inp_path = os.path.join(OUTPUT_DIR, f"{name}.inp")
    _write_inp(profile, inp_path)
    return InpResult(inp_path=inp_path)


# ---------------------------------------------------------------------------
# Tool 5: explain_change
# ---------------------------------------------------------------------------
class ExplanationResult(BaseModel):
    narrative: str


def explain_change(
    vb_mm: float,
    lost_area_fraction: float,
    doc_mm: float | None = None,
    feed_mm_rev: float | None = None,
) -> ExplanationResult:
    """
    Produce a deterministic, engineering-language explanation of what a
    given flank-wear width implies for the tool's cutting behavior. This
    is a template-based fallback used identically by both the Pydantic AI
    agent (as a tool call) and the FastMCP server; when driven by an LLM
    (Pydantic AI's own generation, or Claude Desktop via MCP), the LLM is
    free to paraphrase or extend this into fuller natural language using
    the same underlying numbers -- this function guarantees the
    engineering content is always correct, even if the LLM call fails.
    """
    if vb_mm < 0.15:
        severity = "still within a typical acceptable wear band for finishing operations"
    elif vb_mm < 0.30:
        severity = (
            "past the usual VB=0.2-0.3mm flank-wear criterion used for " "tool-life decisions in many shops"
        )
    else:
        severity = (
            "well past typical flank-wear rejection thresholds and at "
            "meaningful risk of accelerated (tertiary-stage) wear"
        )

    parts = [
        f"Flank wear has grown to VB = {vb_mm:.3f} mm, {severity}.",
        f"This has removed roughly {lost_area_fraction * 100:.1f}% of the sharp tool's original "
        f"cross-sectional area near the cutting edge, effectively increasing the clearance-face "
        f"contact area rubbing against the machined surface rather than shearing it cleanly.",
        "Expected consequences: increased cutting force and friction-generated heat at the "
        "flank-workpiece interface, a likely rise in surface roughness of the machined part, "
        "and, if wear continues, accelerating wear rate as more of the load concentrates on a "
        "shrinking effective cutting edge.",
    ]
    if doc_mm is not None and feed_mm_rev is not None:
        parts.append(
            f"At the recorded process parameters (DOC={doc_mm} mm, feed={feed_mm_rev} mm/rev), "
            f"this wear state corresponds to the process conditions under which it was measured — "
            f"a higher feed or DOC at the same VB would generally imply a shorter remaining tool life."
        )
    return ExplanationResult(narrative=" ".join(parts))
