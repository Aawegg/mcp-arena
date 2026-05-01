# mcp-arena

A reliability leaderboard for [Model Context Protocol](https://modelcontextprotocol.io)
servers. Point it at any MCP server and get a 0-10000 scorecard across five
dimensions, with per-category notes you can act on.

> **Status: v0.1.** The first three probes (conformance, tool reliability,
> hygiene) are wired up and run locally against any stdio-transport MCP
> server. The agent-task harness, the registry crawler, the Docker
> sandbox, and the public leaderboard site are the next four chunks of
> work — see the [roadmap](#roadmap).

## Why

There are already thousands of public MCP servers. Almost none of them
have been evaluated rigorously. Server authors don't have a reliable way
to advertise that *their* server is well-behaved; agent authors don't
have a reliable way to filter the registry. mcp-arena is the missing
benchmark layer.

## The rubric (single source of truth: [`src/mcp_arena/rubric.py`](src/mcp_arena/rubric.py))

| Category | Cap | Sub-checks |
|---|---:|---|
| **Schema conformance** | 2000 | initialize · tools/list · resources/list · prompts/list (500 each) |
| **Tool reliability** | 3000 | proportional: 3000 × successful / probed |
| **Agent task success** | 3000 | inventory · round-trip · error-recovery · multi-step (750 each, judged by Gemini) |
| **Hygiene** | 1000 | p95 latency · clean shutdown · MCP-conformant errors · stderr quietness (250 each) |
| **Honesty** | 1000 | declared-schema-vs-behaviour · declared-description-vs-behaviour (500 each) |
| **Total** | **10000** | |

## Install

```bash
git clone https://github.com/Aawegg/mcp-arena
cd mcp-arena
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # then fill in GEMINI_API_KEY
```

You also need `npx` on `$PATH` to run the JS reference servers
(`brew install node` if you don't already have it).

## Run

Print the rubric:

```bash
mcp-arena rubric
```

Bench the official `@modelcontextprotocol/server-everything` reference
server (the smoke target):

```bash
mcp-arena bench servers/reference.yaml
```

Or via shorthand:

```bash
mcp-arena bench npx:@modelcontextprotocol/server-everything
```

The scorecard is printed to the terminal and written to
`benchmarks/runs/<server>.score.json` and
`benchmarks/runs/<server>.scorecard.md`.

## Architecture

`bench(spec)` is a five-pass pipeline:

1. **`runner.connect(spec)`** spawns the server (stdio for now) and
   establishes an MCP client session.
2. **`conformance.probe`** runs the four catalogue checks.
3. **`tool_probe.probe`** synthesizes a schema-valid input for every
   declared tool and calls it. Tools requiring credentials we can't
   synthesize are flagged `unprobeable` and excluded from the denominator.
4. **`hygiene.evaluate`** rolls up latency / shutdown / error-format /
   stderr signals into the hygiene score.
5. **`honesty.evaluate`** audits whether `required` fields really are
   required by re-calling each successful tool with `{}`.

The agent harness (category 3) and the LLM-judge half of honesty are
queued for Day-2 of the build.

Single-source-of-truth rubric, deterministic citation-style probes, and
Pydantic models on every module boundary — same posture as
[priorityjudge](https://github.com/Aawegg/priorityjudge).

## Roadmap

- **Day 2-3**: agent harness (Gemini function-calling over MCP tools),
  Docker sandbox per server, registry crawler (GitHub topic
  `mcp-server`, Anthropic's awesome list, mcp.so).
- **Day 4-5**: nightly benchmark Action, static leaderboard site on
  GitHub Pages, server-detail pages.
- **Day 6**: publish first leaderboard with 50+ servers, ship a
  defense-vs-attack matrix, write up the methodology.
- **Day 7+**: HTTP+SSE transport, scheduled re-benches, badges
  (`![mcp-arena: 8420/10000](...)`) for server READMEs.

## Safety

We will eventually benchmark community servers from the wild — they are
arbitrary code. Until the Docker sandbox lands, only first-party
`@modelcontextprotocol/*` servers are benchmarked. The boundary is
enforced by `MCP_ARENA_SANDBOX=local` (the default) refusing to launch
non-reference specs once the registry crawler is in. See
[AGENTS.md](AGENTS.md).

## License

MIT.
