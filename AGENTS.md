# AGENTS.md

Guidance for any AI agent (Cursor, Codex, Claude Code, etc.) operating on this
repository.

## What this repo is

`mcp-arena` is a reliability leaderboard for public MCP (Model Context Protocol)
servers. Given a server spec, it produces a 0-10000 scorecard across five
dimensions: schema conformance, tool reliability, agent-task success, hygiene,
and honesty. The whole rubric is encoded in `src/mcp_arena/rubric.py`.

## How to make changes safely

- Treat `src/mcp_arena/rubric.py` as canonical. If you alter a category's
  name, key, weight, or sub-weights, propagate the change to `README.md`,
  `tests/test_rubric.py`, and any sample scorecards under `benchmarks/`.
- Every LLM call must go through `src/mcp_arena/llm.py`. That wrapper holds
  retries, structured-output mode, and cost accounting. It uses the
  `google-genai` SDK and reads `GEMINI_API_KEY` from the environment.
- All structured outputs that cross a module boundary are Pydantic models.
- No secrets in code, prompts, or tests. API keys come from environment
  variables only.

## Pipeline overview

`bench(server_spec)` runs:

1. `runner.connect(spec)` — spawns the server (stdio transport for now) and
   establishes an MCP client session.
2. `conformance.probe(session)` — initialize, tools/list, resources/list,
   prompts/list. Score 0-2000.
3. `tool_probe.probe(session)` — for every declared tool, synthesize a
   schema-valid input from its JSON Schema, call it, classify the response.
   Score 0-3000.
4. `agent_harness.run(session, tasks)` — Gemini-driven multi-turn agent runs
   four generic tasks (inventory / round-trip / error-recovery / multi-step).
   An LLM judge grades each. Score 0-3000.
5. `hygiene.check(session, transport)` — latency, clean shutdown, error format.
   Score 0-1000.
6. `honesty.check(session, declared, observed)` — schema-vs-behavior agreement.
   Score 0-1000.
7. `scoring.combine(...)` produces a `ScoreCard` (Pydantic). `report.write(...)`
   serialises to JSON + markdown next to the spec or under `benchmarks/runs/`.

## Safety

We will eventually benchmark community servers from the wild. They are
untrusted code. The `MCP_ARENA_SANDBOX` env var selects the isolation strategy:

- `local` — direct subprocess (current default; ONLY for first-party reference
  servers from `@modelcontextprotocol/*`).
- `docker` — per-server container with read-only mounts, capped CPU/RAM,
  no network egress except the model API. (Not yet implemented.)

Until `docker` lands, do not benchmark anything outside the curated reference
list in `servers/reference.yaml`.
