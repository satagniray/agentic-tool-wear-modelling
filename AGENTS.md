# AGENTS.md

This repo builds WearScribe, a Pydantic AI + FastMCP tool-use agent for
manufacturing engineering. If you are an AI coding assistant working in
this repo:

- Keep the five/six core tools in `agent/tools.py` framework-agnostic
  (plain functions + Pydantic models) so both `agent/pydantic_agent.py`
  and `agent/mcp_server.py` can wrap them identically.
- Run `uv run pytest tests/ -v` before proposing any change is complete.
- Follow Conventional Commits format for any commit message you draft.
- Do not claim Abaqus simulation results are real unless they come from
  an actual Abaqus run — see the "Scope & limitations" section of the
  README for what is and isn't a validated engineering result here.