# Contributing to WearScribe

## Setup
1. Install `uv` (see README).
2. `uv sync --dev`
3. `uv run pre-commit install`

## Running tests
`uv run pytest tests/ -v --cov`

## Before opening a PR
- `uv run ruff check .` and `uv run mypy .` should both pass locally
  (pre-commit will also catch most of this automatically).
- Use Conventional Commits for commit messages (`feat:`, `fix:`, `docs:`,
  `chore:`, `test:`) — this drives automatic changelog/release generation.