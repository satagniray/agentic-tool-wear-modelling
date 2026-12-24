"""
pydantic_agent.py
===================
Wires the five tools in `agent/tools.py` into a Pydantic AI agent, so a
user can type natural language ("The insert in case 6 has reached VB =
0.45 mm at run 12 -- update the geometry and give me an INP") and the LLM
plans and executes the tool-call sequence itself.

Requires an API key for whichever model backend you point it at (set e.g.
ANTHROPIC_API_KEY, OPENAI_API_KEY, or GEMINI_API_KEY as appropriate --
Pydantic AI is model-agnostic; see `MODEL_NAME` below). Without a key, use
`cli_demo.py` instead, which drives the same tools deterministically with
no LLM call required, so the geometry/rendering/INP-generation core is
demonstrable with zero API cost.
"""

import os

from pydantic_ai import Agent

from agent.tools import (
    explain_change,
    load_wear_measurement,
    render_profile,
    update_tool_geometry,
    write_inp,
)

MODEL_NAME = os.environ.get("WEARSCRIBE_MODEL", "anthropic:claude-3-5-haiku-latest")

SYSTEM_PROMPT = """\
You are WearScribe, an engineering assistant that turns flank-wear (VB) \
measurements into updated cutting-tool geometry.

When a user describes a wear state (in natural language, or by pointing \
you at a case/run in the dataset), you should:
1. If they reference a case/run, call load_wear_measurement to get the VB \
   and process parameters.
2. Call update_tool_geometry with the VB value (mm) to mutate the \
   parametric tool cross-section.
3. Call render_profile to generate a PNG (sharp-vs-worn overlay) and a DXF.
4. Call write_inp to generate an Abaqus-ready .inp snippet of the worn \
   boundary.
5. Call explain_change to get an engineering-language narrative, and \
   present it to the user along with the file paths you generated.

Always use the tools for numerical/geometric work -- never invent VB \
values, areas, or file paths yourself. Be concise and precise; this is an \
engineering tool, not a chatbot.
"""

wearscribe_agent = Agent(
    MODEL_NAME,
    system_prompt=SYSTEM_PROMPT,
    tools=[load_wear_measurement, update_tool_geometry, render_profile, write_inp, explain_change],
)


def run_sync(prompt: str) -> str:
    """Convenience wrapper for a single-turn CLI/notebook query."""
    result = wearscribe_agent.run_sync(prompt)
    return result.output


if __name__ == "__main__":
    import sys

    query = " ".join(sys.argv[1:]) or (
        "The insert in case 3 has reached run 10. Update the tool geometry, "
        "render it, generate an INP file, and explain what the wear means."
    )
    print(f"> {query}\n")
    print(run_sync(query))
