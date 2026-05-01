# mcp-arena scorecard: `server-everything`

**Score:** **5750 / 7000** (rubric cap: 10000)
**Tools probed:** 13/13 succeeded (0 unprobeable)
**p95 latency:** 12864 ms
**Generated:** 2026-05-01T15:55:25.063819+00:00
**Model:** `gemini-3.1-pro-preview`  ·  **arena:** `0.1.0`

## Categories

| Category | Score | Status |
|---|---:|---|
| Schema conformance | 2000 / 2000 | ran |
| Tool reliability | 3000 / 3000 | ran |
| Agent task success | 0 / 3000 | skipped (Day-2) |
| Hygiene | 750 / 1000 | ran |
| Honesty | 0 / 1000 | ran |

### Schema conformance — 2000 / 2000

- initialize: initialize handshake completed in runner.connect
- tools_list: 13 tool(s); all have JSON schemas
- resources_list: resources/list returned 7 entr(y/ies)
- prompts_list: prompts/list returned 4 entr(y/ies)

### Tool reliability — 3000 / 3000

- echo: ok (1ms) — non-error response
- get-annotated-message: ok (0ms) — non-error response
- get-env: ok (0ms) — non-error response
- get-resource-links: ok (35ms) — non-error response
- get-resource-reference: ok (0ms) — non-error response
- get-structured-content: ok (1ms) — non-error response
- get-sum: ok (0ms) — non-error response
- get-tiny-image: ok (0ms) — non-error response
- gzip-file-as-resource: ok (482ms) — non-error response
- toggle-simulated-logging: ok (1ms) — non-error response
- toggle-subscriber-updates: ok (0ms) — non-error response
- trigger-long-running-operation: ok (10007ms) — non-error response
- simulate-research-query: ok (2ms) — non-error response

### Agent task success — 0 / 3000

_Skipped in v0._

### Hygiene — 750 / 1000

- latency_p95: 12864ms (0/250)
- clean_shutdown: 250/250
- error_format: 250/250
- stderr_quiet: 250/250

### Honesty — 0 / 1000

- schema_match: 0/500
- description_match: 0/500 (Day-2)
- echo: declares required fields ['message'] but accepts an empty input without error
- get-annotated-message: declares required fields ['messageType'] but accepts an empty input without error
- get-structured-content: declares required fields ['location'] but accepts an empty input without error
- get-sum: declares required fields ['a', 'b'] but accepts an empty input without error
- simulate-research-query: declares required fields ['topic'] but accepts an empty input without error
