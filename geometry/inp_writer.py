"""
inp_writer.py
===============
Fills the Jinja2 INP template with a worn tool profile's node coordinates,
producing an Abaqus-ready snippet -- the pattern used in the author's real
thesis pipeline (`abaqus_pipeline/` in the tool-wear-surrogate project of
this same portfolio), applied here to a synthetic/public-data-driven
profile. This is WearScribe's `write_inp` tool.
"""
import datetime
import os

from jinja2 import Environment, FileSystemLoader

from geometry.tool_profile import ToolProfile

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")


def write_inp(profile: ToolProfile, out_path: str) -> str:
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
    template = env.get_template("tool_profile.inp.j2")
    text = template.render(
        vb_mm=f"{profile.vb_mm:.4f}",
        vertices=profile.vertices,
        generated_at=datetime.datetime.utcnow().isoformat() + "Z",
    )
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w") as f:
        f.write(text)
    return out_path
