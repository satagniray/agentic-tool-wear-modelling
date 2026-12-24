"""Generates the README hero image: a 3-panel figure showing (1) the VB
wear-progression curve for an example case from the dataset, (2) the
sharp-vs-worn tool cross-section at a chosen run, (3) the same overlay
zoomed to the edge region where the wear land is actually visible."""

import os
import sys

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from data.wear_dataset import get_dataset  # noqa: E402
from geometry.tool_profile import ToolParameters, apply_flank_wear, build_sharp_profile  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")

case_id = 3
records = sorted([r for r in get_dataset() if r.case == case_id], key=lambda r: r.run)
runs = [r.run for r in records]
vbs = [r.VB for r in records]

example_run = 10
example = next(r for r in records if r.run == example_run)
params = ToolParameters()
sharp = build_sharp_profile(params)
worn = apply_flank_wear(params, example.VB)

fig = plt.figure(figsize=(15, 4.5))

ax0 = fig.add_subplot(1, 3, 1)
ax0.plot(runs, vbs, marker="o", color="tab:blue")
ax0.axvline(example_run, color="gray", linestyle="--", alpha=0.6)
ax0.axhline(0.3, color="tab:red", linestyle=":", label="Typical VB rejection threshold")
ax0.set_xlabel("Run")
ax0.set_ylabel("VB (mm)")
ax0.set_title(f"Case {case_id}: flank-wear progression")
ax0.legend(fontsize=8)
ax0.grid(alpha=0.3)

ax1 = fig.add_subplot(1, 3, 2)
ax1.add_patch(
    MplPolygon(
        sharp.vertices,
        closed=True,
        fill=False,
        edgecolor="tab:blue",
        linewidth=2,
        linestyle="--",
        label="Sharp edge",
    )
)
ax1.add_patch(
    MplPolygon(
        worn.vertices,
        closed=True,
        fill=True,
        alpha=0.25,
        edgecolor="tab:red",
        facecolor="tab:red",
        linewidth=2,
        label="Worn edge",
    )
)
all_x = [v[0] for v in sharp.vertices + worn.vertices]
all_y = [v[1] for v in sharp.vertices + worn.vertices]
ax1.set_xlim(min(all_x) - 0.3, max(all_x) + 0.3)
ax1.set_ylim(min(all_y) - 0.3, max(all_y) + 0.3)
ax1.set_aspect("equal")
ax1.set_xlabel("mm")
ax1.set_ylabel("mm")
ax1.set_title(f"Run {example_run}: full cross-section (VB={example.VB:.3f}mm)")
ax1.legend(fontsize=8)
ax1.grid(alpha=0.3)

ax2 = fig.add_subplot(1, 3, 3)
ax2.add_patch(
    MplPolygon(
        sharp.vertices,
        closed=True,
        fill=False,
        edgecolor="tab:blue",
        linewidth=2,
        linestyle="--",
        label="Sharp edge",
    )
)
ax2.add_patch(
    MplPolygon(
        worn.vertices,
        closed=True,
        fill=True,
        alpha=0.25,
        edgecolor="tab:red",
        facecolor="tab:red",
        linewidth=2,
        label="Worn edge",
    )
)
ax2.set_xlim(-0.2, 1.0)
ax2.set_ylim(-0.6, 0.3)
ax2.set_aspect("equal")
ax2.set_xlabel("mm")
ax2.set_ylabel("mm")
ax2.set_title("Zoomed: wear-land region")
ax2.legend(fontsize=8)
ax2.grid(alpha=0.3)

plt.tight_layout()
out_path = os.path.join(ROOT, "notebooks", "wearscribe_overview.png")
plt.savefig(out_path, dpi=140)
print(f"Saved {out_path}")
