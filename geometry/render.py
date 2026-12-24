"""
render.py
===========
Renders a `ToolProfile` (see tool_profile.py) as:
  - a matplotlib PNG, overlaying the sharp and worn profiles for a clear
    before/after visual;
  - a DXF file via `ezdxf`, so the profile opens in any CAD viewer without
    a CAD license.

These are the functions behind WearScribe's `render_profile` tool.
"""

import os

import ezdxf
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon

from geometry.tool_profile import ToolProfile, build_sharp_profile


def render_png(worn: ToolProfile, out_path: str, sharp: ToolProfile | None = None) -> str:
    sharp = sharp or build_sharp_profile(worn.params)

    fig, ax = plt.subplots(figsize=(6, 5))

    sharp_patch = MplPolygon(
        sharp.vertices,
        closed=True,
        fill=False,
        edgecolor="tab:blue",
        linewidth=2,
        linestyle="--",
        label="Sharp edge",
    )
    worn_patch = MplPolygon(
        worn.vertices,
        closed=True,
        fill=True,
        alpha=0.25,
        edgecolor="tab:red",
        facecolor="tab:red",
        linewidth=2,
        label="Worn edge",
    )
    ax.add_patch(sharp_patch)
    ax.add_patch(worn_patch)

    all_x = [v[0] for v in sharp.vertices + worn.vertices]
    all_y = [v[1] for v in sharp.vertices + worn.vertices]
    margin = 0.5
    ax.set_xlim(min(all_x) - margin, max(all_x) + margin)
    ax.set_ylim(min(all_y) - margin, max(all_y) + margin)
    ax.set_aspect("equal")
    ax.set_xlabel("mm")
    ax.set_ylabel("mm")
    ax.set_title(f"Cutting-edge cross-section — VB = {worn.vb_mm:.3f} mm")
    ax.legend(loc="upper right", fontsize=9)
    ax.grid(alpha=0.3)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def render_dxf(worn: ToolProfile, out_path: str) -> str:
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    doc.layers.add(name="TOOL_PROFILE", color=1)

    closed_pts = worn.vertices + [worn.vertices[0]]
    msp.add_lwpolyline(closed_pts, format="xy", close=True, dxfattribs={"layer": "TOOL_PROFILE"})
    msp.add_text(
        f"VB={worn.vb_mm:.3f}mm",
        dxfattribs={"height": 0.15, "layer": "TOOL_PROFILE"},
    ).set_placement((worn.vertices[0][0], worn.vertices[0][1] + 0.3))

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    doc.saveas(out_path)
    return out_path
