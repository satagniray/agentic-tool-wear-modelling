"""
mcp_server.py
===============
Exposes the exact same five tools as a FastMCP server, so WearScribe is
drivable live from Claude Desktop (or any MCP client) by natural language,
without going through the Pydantic AI agent loop at all -- the second demo
surface from one codebase.

Run:
    python agent/mcp_server.py

Then add it to Claude Desktop's MCP config (claude_desktop_config.json):
    {
      "mcpServers": {
        "wearscribe": {
          "command": "python",
          "args": ["/absolute/path/to/wearscribe/agent/mcp_server.py"]
        }
      }
    }
"""

from fastmcp import FastMCP

from agent.tools import explain_change as _explain_change
from agent.tools import load_wear_measurement as _load_wear_measurement
from agent.tools import render_profile as _render_profile
from agent.tools import update_tool_geometry as _update_tool_geometry
from agent.tools import write_inp as _write_inp
from geometry.tool_profile import ToolProfile

mcp = FastMCP("WearScribe")


@mcp.tool
def load_wear_measurement(case: int, run: int) -> dict:
    """Look up a flank-wear (VB) measurement for a given case and run number
    from the wear dataset. Returns VB (mm) and cutting parameters."""
    return _load_wear_measurement(case, run).model_dump()


@mcp.tool
def update_tool_geometry(
    vb_mm: float, rake_deg: float = 5.0, clearance_deg: float = 7.0, edge_radius_mm: float = 0.02
) -> dict:
    """Mutate the parametric 2D cutting-edge cross-section for a given
    flank-wear width VB (mm), per ISO 3685. Returns the new profile and
    derived quantities (wear-land length, lost cross-sectional area)."""
    return _update_tool_geometry(vb_mm, rake_deg, clearance_deg, edge_radius_mm).model_dump()


@mcp.tool
def render_profile(profile: dict, name: str = "profile") -> dict:
    """Render a tool profile (as returned by update_tool_geometry's
    'profile' field) as a PNG overlay and a DXF file."""
    return _render_profile(ToolProfile(**profile), name).model_dump()


@mcp.tool
def write_inp(profile: dict, name: str = "profile") -> dict:
    """Generate an Abaqus-ready .inp snippet for the worn tool-profile
    boundary (as returned by update_tool_geometry's 'profile' field)."""
    return _write_inp(ToolProfile(**profile), name).model_dump()


@mcp.tool
def explain_change(
    vb_mm: float, lost_area_fraction: float, doc_mm: float | None = None, feed_mm_rev: float | None = None
) -> dict:
    """Explain, in engineering language, what a given flank-wear width and
    area loss imply for cutting behavior and expected tool life."""
    return _explain_change(vb_mm, lost_area_fraction, doc_mm, feed_mm_rev).model_dump()


if __name__ == "__main__":
    mcp.run()
