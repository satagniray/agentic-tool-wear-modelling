"""
tool_profile.py
==================
A parametric 2D orthogonal cutting-edge cross-section, and the deterministic
geometry mutation that grows a flank-wear land into that cross-section as
VB (flank wear width, mm) increases -- following the ISO 3685 definition of
flank wear: measured from the position of the original (sharp) cutting
edge, along the tool's flank/clearance face.

This is the geometry "physics" WearScribe's `update_tool_geometry` tool
calls. It is a deliberately simplified parametric model (straight rake
face, straight flank, a rounded edge, and a straight wear-land extension
into the flank) -- not a calibrated replica of any specific insert
geometry or of MTI's CEL wear-equation output. See the root README's
"Scope & limitations" section.
"""
import math
from typing import List, Tuple

import numpy as np
from pydantic import BaseModel, Field


class ToolParameters(BaseModel):
    rake_deg: float = Field(5.0, description="Rake angle, degrees (positive = positive rake)")
    clearance_deg: float = Field(7.0, description="Clearance (flank) angle, degrees")
    edge_radius_mm: float = Field(0.02, description="Cutting-edge radius, mm")
    nose_length_mm: float = Field(3.0, description="Length of the modeled flank/rake faces, mm")


class ToolProfile(BaseModel):
    """A worn (or sharp, if vb_mm=0) 2D tool cross-section."""
    params: ToolParameters
    vb_mm: float = Field(0.0, description="Flank wear land width, mm (ISO 3685)")
    vertices: List[Tuple[float, float]] = Field(..., description="Closed polygon boundary, mm")
    wear_land_length_mm: float
    lost_area_mm2: float = Field(..., description="Cross-sectional area lost to wear vs. the sharp tool")


def _sharp_tool_vertices(p: ToolParameters) -> List[Tuple[float, float]]:
    """
    Builds the sharp-tool 2D cross-section polygon in the tool's local
    frame: cutting edge at the origin, rake face extending up-and-back,
    flank face extending down-and-back, joined by a rounded edge tip.
    """
    rake = math.radians(p.rake_deg)
    clearance = math.radians(p.clearance_deg)
    r = p.edge_radius_mm
    L = p.nose_length_mm

    # Rake face direction (from edge, going "into" the tool body, upward)
    rake_dir = (math.sin(rake), math.cos(rake))
    # Flank face direction (from edge, going "into" the tool body, downward)
    flank_dir = (math.cos(clearance), -math.sin(clearance))

    # Rounded edge: arc of radius r centered slightly inside the tool,
    # tangent to both faces. Approximate the tip as an arc between the
    # two face directions.
    n_arc = 12
    tip_center = (r * math.sin(rake - math.pi / 2 + math.pi), r)  # simplified inward offset
    tip_center = (0.0, r)  # place arc center directly above the nominal sharp point

    start_angle = math.pi / 2 + rake        # where rake face tangent meets arc
    end_angle = -math.pi / 2 + clearance     # where flank face tangent meets arc
    arc_pts = []
    for i in range(n_arc + 1):
        t = start_angle + (end_angle - start_angle) * (i / n_arc)
        arc_pts.append((tip_center[0] + r * math.cos(t), tip_center[1] + r * math.sin(t) - r))

    rake_end = (arc_pts[0][0] + rake_dir[0] * L, arc_pts[0][1] + rake_dir[1] * L)
    flank_end = (arc_pts[-1][0] + flank_dir[0] * L, arc_pts[-1][1] + flank_dir[1] * L)

    # Close the polygon through the tool body (a simple rectangle-ish back)
    back_top = (rake_end[0], rake_end[1] + 1.0)
    back_bottom = (flank_end[0], flank_end[1] - 1.0)

    vertices = [rake_end] + arc_pts + [flank_end, back_bottom, back_top]
    return vertices


def build_sharp_profile(params: ToolParameters = None) -> ToolProfile:
    params = params or ToolParameters()
    vertices = _sharp_tool_vertices(params)
    return ToolProfile(params=params, vb_mm=0.0, vertices=vertices,
                        wear_land_length_mm=0.0, lost_area_mm2=0.0)


def apply_flank_wear(params: ToolParameters, vb_mm: float, wear_land_angle_deg: float = 3.0) -> ToolProfile:
    """
    Grows a flank-wear land of width `vb_mm` into the sharp profile, per
    ISO 3685: the wear land is measured from the original cutting-edge
    position, along the flank face, and typically develops at a slightly
    steeper angle than the nominal clearance angle (`wear_land_angle_deg`
    added to the clearance angle) because the wear scar rubs rather than
    clears the workpiece.

    Geometrically: the sharp flank face segment nearest the edge is
    replaced by a new, shorter, steeper-angled facet of length `vb_mm`,
    followed by the original flank face continuing from where the wear
    land ends -- so the cutting edge effectively recedes and a visible
    "step" appears at the wear-land boundary, matching how flank wear
    looks in real tool-maker's microscope images.
    """
    if vb_mm <= 0:
        return build_sharp_profile(params)

    sharp = build_sharp_profile(params)
    clearance = math.radians(params.clearance_deg)
    wear_angle = math.radians(params.clearance_deg + wear_land_angle_deg)

    # Edge tip is the last arc point in the sharp profile's arc segment
    # (index 1 in `_sharp_tool_vertices`'s arc_pts, i.e. vertices[1:-3]
    # holds the arc; the edge tip is approximately vertices[len(arc)//2+1]).
    # For clarity, recompute the tip explicitly:
    r = params.edge_radius_mm
    tip = (0.0, 0.0)

    wear_dir = (math.cos(wear_angle), -math.sin(wear_angle))
    wear_end = (tip[0] + wear_dir[0] * vb_mm, tip[1] + wear_dir[1] * vb_mm)

    flank_dir = (math.cos(clearance), -math.sin(clearance))
    flank_far_end = (wear_end[0] + flank_dir[0] * params.nose_length_mm,
                      wear_end[1] + flank_dir[1] * params.nose_length_mm)

    # Rebuild the full vertex list from scratch (rake face + arc, unchanged,
    # followed by the new wear-land facet + resumed flank + back), rather
    # than trying to splice the sharp profile's vertex list.
    rake = math.radians(params.rake_deg)
    rake_dir = (math.sin(rake), math.cos(rake))
    n_arc = 12
    tip_center = (0.0, r)
    start_angle = math.pi / 2 + rake
    end_angle = -math.pi / 2 + math.radians(params.clearance_deg)
    arc_pts = []
    for i in range(n_arc + 1):
        t = start_angle + (end_angle - start_angle) * (i / n_arc)
        arc_pts.append((tip_center[0] + r * math.cos(t), tip_center[1] + r * math.sin(t) - r))
    rake_end = (arc_pts[0][0] + rake_dir[0] * params.nose_length_mm,
                arc_pts[0][1] + rake_dir[1] * params.nose_length_mm)
    back_top = (rake_end[0], rake_end[1] + 1.0)
    back_bottom = (flank_far_end[0], flank_far_end[1] - 1.0)

    vertices = [rake_end] + arc_pts + [wear_end, flank_far_end, back_bottom, back_top]

    lost_area = _polygon_area(sharp.vertices) - _polygon_area(vertices)

    return ToolProfile(
        params=params,
        vb_mm=vb_mm,
        vertices=[(round(x, 5), round(y, 5)) for x, y in vertices],
        wear_land_length_mm=vb_mm,
        lost_area_mm2=round(abs(lost_area), 6),
    )


def _polygon_area(vertices: List[Tuple[float, float]]) -> float:
    """Shoelace formula."""
    arr = np.array(vertices)
    x, y = arr[:, 0], arr[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
