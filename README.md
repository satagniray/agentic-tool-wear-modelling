![tests](https://github.com/satagniray/agentic-tool-wear-modelling/actions/workflows/tests.yml/badge.svg)
![license](https://img.shields.io/github/license/satagniray/agentic-tool-wear-modelling)
![status](https://img.shields.io/badge/status-actively%20developed-brightgreen)
![release](https://img.shields.io/github/v/release/satagniray/agentic-tool-wear-modelling)

# WearScribe — An LLM Tool-Use Agent That Turns Wear Measurements into Updated Cutting-Tool Geometry

WearScribe is a function-calling agent that takes a flank-wear measurement — in
natural language ("the insert in case 3 has reached run 10, update the geometry and
give me an INP") or a structured (case, run) lookup — and, through five typed tool
calls, updates a parametric 2D cutting-edge cross-section, renders it, generates an
Abaqus-ready `.inp` snippet of the worn boundary, and explains what the wear implies
for cutting behavior.

![WearScribe overview](notebooks/wearscribe_overview.png)

This is the fourth project in an AI-for-manufacturing portfolio, and it fills a
different gap than the other three: those are supervised-ML projects (a surrogate
model, a predictive-maintenance pipeline, a point-cloud regressor) that predict a
number. WearScribe is a genuine **LLM-agent / tool-use** project — the model doesn't
predict anything, it orchestrates a sequence of typed function calls that mutate a
geometry model and generate real engineering artifacts, then narrates the result.

---

## Why this exists / a note on the data

WearScribe's premise mirrors the real workflow from my M.Sc. thesis at the
Manufacturing Technology Institute (MTI), RWTH Aachen — updating tool geometry from
measured wear and generating Abaqus INP files from that boundary — but that thesis
data isn't mine to publish (see the same note in the other three projects in this
portfolio). Here, the driving data is instead the **public NASA/UC Berkeley Milling
Data Set** (Agogino & Goebel, 2007, BEST Lab), hosted on the NASA Prognostics Center
of Excellence repository and released under **US Government Works — public domain in
the US**.

This build environment has no outbound network access to fetch the actual `mill.mat`
file, so `data/wear_dataset.py` generates a **schema-accurate, monotonic wear-
progression dataset** matching the real dataset's exact structure (`case, run, VB,
time, DOC, feed, material`, 16 cases spanning the real 2×2×2 factorial design of depth
of cut, feed, and material) with a physically realistic three-stage wear curve (fast
run-in, steady-state, accelerating tail). `load_from_mat()` in the same file reads the
real downloaded `mill.mat` into the identical schema — swap it in with no other code
changes. See that file's docstring for exact instructions.

The **tool geometry itself needs no dataset at all** — it's generated parametrically
(see Architecture below), which keeps this repo fully self-contained regardless of
which wear-measurement source drives it.

---

## Architecture

```
   Natural language ("case 3, run 10, update the geometry")
                    │
                    ▼
   ┌─────────────────────────────────────────────┐
   │  Agent layer (two interchangeable surfaces)    │
   │  ┌───────────────────────────────────────┐    │
   │  │ Pydantic AI agent                        │    │
   │  │ agent/pydantic_agent.py                  │    │
   │  │ - LLM plans + calls tools itself          │    │
   │  └───────────────────────────────────────┘    │
   │  ┌───────────────────────────────────────┐    │
   │  │ FastMCP server                           │    │
   │  │ agent/mcp_server.py                       │    │
   │  │ - same tools, driven from Claude Desktop  │    │
   │  └───────────────────────────────────────┘    │
   └───────────────────┬─────────────────────────┘
                        │  both call the SAME 5 tools:
                        ▼
   ┌─────────────────────────────────────────────┐
   │  agent/tools.py                                │
   │  1. load_wear_measurement(case, run)           │──▶ data/wear_dataset.py
   │  2. update_tool_geometry(vb_mm, ...)           │──▶ geometry/tool_profile.py
   │  3. render_profile(profile)                    │──▶ geometry/render.py (PNG + DXF)
   │  4. write_inp(profile)                         │──▶ geometry/inp_writer.py (Jinja2 → .inp)
   │  5. explain_change(vb_mm, lost_area_fraction)  │──▶ deterministic engineering narrative
   └─────────────────────────────────────────────┘
```

**Two demo surfaces, one codebase.** All five tools are plain, framework-agnostic
Python functions with Pydantic input/output models. `agent/pydantic_agent.py` wraps
them as Pydantic AI tools so an LLM plans and calls them from natural language;
`agent/mcp_server.py` wraps the identical functions as FastMCP tools so the exact same
toolset is drivable live from Claude Desktop. `cli_demo.py` calls them directly, with
no LLM in the loop at all, so the deterministic geometry/rendering/INP core is
demonstrable at zero API cost — this is what I'd show first in an interview.

### 1. Wear data (`data/wear_dataset.py`)

Provides `load_wear_measurement(case, run) -> WearRecord` in the NASA/UC Berkeley
Milling Data Set's exact schema. See [Why this exists](#why-this-exists--a-note-on-the-data)
above.

### 2. Parametric tool geometry (`geometry/tool_profile.py`)

The sharp tool cross-section is built from four parameters (rake angle, clearance
angle, edge radius, nose length) as a closed 2D polygon: a rake face, a rounded edge
tip, and a flank face. `apply_flank_wear(params, vb_mm)` grows a flank-wear land into
that profile **per ISO 3685** — the wear land is measured from the original
(sharp) cutting-edge position, along the flank, at a slightly steeper angle than the
nominal clearance angle (since a wear scar rubs the workpiece rather than clearing it
cleanly) — replacing the flank segment nearest the edge with a shorter, steeper facet
of length `vb_mm`, then resuming the original flank face beyond it. This is a
deliberately simplified parametric model, not a calibrated replica of a specific
insert or of MTI's calibrated CEL wear-equation output — see
[Scope & limitations](#scope--limitations).

### 3. Rendering (`geometry/render.py`)

`render_png` overlays the sharp and worn profiles in matplotlib for an immediate
visual (see the figure above). `render_dxf` exports the worn boundary as a real DXF
polyline via `ezdxf` — pure Python, no CAD license required, opens in any CAD viewer.

### 4. INP generation (`geometry/inp_writer.py` + `templates/tool_profile.inp.j2`)

A Jinja2 template is filled with the worn boundary's node coordinates, producing a
valid Abaqus `*NODE` / `*NSET` snippet — the same "fill an INP template from a
measured wear boundary" pattern used in my real thesis automation pipeline (see
`abaqus_pipeline/` in this portfolio's
[tool-wear-surrogate](https://github.com/satagniray/machining-tool-wear-surrogate)
project), applied here to this project's geometry rather than a real Abaqus CEL mesh.

### 5. Explanation (`agent/tools.py::explain_change`)

A deterministic, template-based engineering narrative (wear severity relative to
common VB rejection thresholds, cross-sectional area lost, expected consequences for
force/heat/surface finish). This guarantees the engineering content is always correct
even when an LLM call fails or is unavailable; when a real LLM is in the loop (via
Pydantic AI or Claude Desktop/MCP), it's free to paraphrase or extend this into fuller
natural language using the same underlying numbers.

---

## Getting started

```bash
git clone https://github.com/satagniray/wearscribe.git
cd wearscribe
pip install -r requirements.txt

# Zero-cost deterministic demo (no LLM API key needed)
python cli_demo.py --case 3 --run 10

# Full LLM agent demo (requires an API key, e.g. ANTHROPIC_API_KEY)
python agent/pydantic_agent.py "The insert in case 6 has reached VB = 0.45 mm at run 12 - update the geometry and give me an INP"

# FastMCP server, for driving WearScribe from Claude Desktop
python agent/mcp_server.py

pytest tests/
```

Outputs (PNG, DXF, INP) are written to `outputs/`.

### Using the Pydantic AI agent

Set a model API key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, etc. — Pydantic AI is
model-agnostic; the default in `agent/pydantic_agent.py` is
`anthropic:claude-3-5-haiku-latest`, chosen to keep API costs near zero for demos, and
overridable via the `WEARSCRIBE_MODEL` environment variable) and run:

```bash
export ANTHROPIC_API_KEY=sk-...
python agent/pydantic_agent.py "Case 6, run 12 - update the geometry, render it, and explain the wear."
```

### Using the FastMCP server from Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "wearscribe": {
      "command": "python",
      "args": ["/absolute/path/to/wearscribe/agent/mcp_server.py"]
    }
  }
}
```

Then in Claude Desktop, ask it to look up a case/run and update the geometry — it will
call `load_wear_measurement`, `update_tool_geometry`, `render_profile`, `write_inp`,
and `explain_change` directly.

---

## Scope & limitations

This is a **portfolio/demonstration project, not a validated engineering tool**:

- **The wear-to-geometry mapping is a simplified ISO-3685-style parametric model**,
  not MTI's calibrated CEL wear physics. It captures the qualitative geometry change
  (a growing wear land, receding edge, lost cross-sectional area) correctly, but the
  exact facet angles and area-loss numbers are not calibrated against any specific
  insert or measured wear profile.
- **The generated `.inp` file is a valid, well-formed node/set snippet demonstrating
  the generation pattern — it is not a converging simulation deck.** No material,
  step, or boundary-condition definitions are included; see the comment header
  written into every generated `.inp` file.
- **Geometry is 2D and parametric by design** — no CEL remeshing, no running Abaqus in
  CI (no license available), and no 3D extrusion in the current build (a `build123d`
  extrusion + STEP export is a natural stretch goal, left for later, given that
  LLM-generated CAD-kernel code has a meaningfully higher error rate than the
  deterministic numpy/matplotlib/ezdxf path used here).
- **"Generative AI" here means LLM-orchestrated tool use and template/geometry
  generation, not a trained generative model.** If the goal were specifically a
  generative model (e.g., diffusion over CAD parameters), this project would not
  satisfy that — this fills the adjacent, and for a portfolio arguably more valuable,
  gap of demonstrated agent/tool-use experience.
- **The wear-measurement dataset is a schema-accurate synthetic stand-in**, not the
  downloaded real NASA file — see [Why this exists](#why-this-exists--a-note-on-the-data).

---

## Repository structure

```
data/          Wear-measurement dataset (NASA milling schema) + loader
geometry/      Parametric 2D tool profile, ISO 3685 wear-land growth, PNG/DXF rendering, INP generation
templates/     Jinja2 Abaqus INP template
agent/         The 5 typed tools, the Pydantic AI agent, the FastMCP server
notebooks/     README figure generation
tests/         Unit + end-to-end tests for the full deterministic pipeline
cli_demo.py    Zero-API-cost deterministic demo of the full tool chain
```

## References

1. Agogino, A., & Goebel, K. (2007). *Milling Data Set*, BEST Lab, UC Berkeley. NASA
   Ames Prognostics Data Repository, NASA Prognostics Center of Excellence. Public
   domain (US Government Works) — data.nasa.gov.
2. Zhang, et al. (2026). *Replication and validation of the NASA/UC Berkeley milling
   tool-wear dataset.* MDPI Applied Sciences, 16(12), 6063 — confirms the 2×2 factorial
   design (feed × depth of cut) across cast iron and steel referenced in this repo's
   synthetic dataset structure.
3. ISO 3685:1993. *Tool-life testing with single-point turning tools* — defines flank
   wear (VB) measurement convention used in `geometry/tool_profile.py`.
4. Pydantic AI documentation (ai.pydantic.dev) — the agent framework used in
   `agent/pydantic_agent.py`, chosen for typed tool-calling, structured outputs, and
   model-agnostic backends.
5. Model Context Protocol specification (modelcontextprotocol.io) and the FastMCP
   project (gofastmcp.com / PrefectHQ/fastmcp) — the MCP server framework used in
   `agent/mcp_server.py`.
6. Davaripour, F. *FEA_Assisted_Agent* (GitHub) — the closest existing open-source
   analog: an LLM + LlamaIndex agent that generates parameterized Abaqus `.inp` files
   and parses `.odb` results; confirms the "LLM writes INP + reads results" pattern as
   a realistic solo-scale project, which WearScribe's `write_inp` tool follows.
7. Ray, S. (2025–2026). *An Iterative Computational Framework for Optimized Tool Wear
   Prediction in Orthogonal Cutting* (M.Sc. Thesis in progress). Manufacturing
   Technology Institute (MTI), RWTH Aachen University — the real INP-generation-from-
   measured-wear-boundary workflow this project's `write_inp` tool mirrors.

## Author

**Satagni Ray** — M.Sc. Mechanical Engineering (Computer-Aided Mechanical
Engineering / Digital Engineering), RWTH Aachen University.
[LinkedIn](https://linkedin.com/in/satagni-ray-4423a1151/)

Fourth project in an AI-for-manufacturing portfolio alongside
[machining-tool-wear-surrogate](https://github.com/satagniray/machining-tool-wear-surrogate),
[predictive-maintenance-rul](https://github.com/satagniray/predictive-maintenance-rul), and
[pointcloud-surface-quality](https://github.com/satagniray/pointcloud-surface-quality) —
this one specifically demonstrating LLM agent/tool-use experience, the others
supervised ML.
