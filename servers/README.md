# servers/

Curated specs for MCP servers we know how to launch.

`reference.yaml` is the official `@modelcontextprotocol/server-everything` —
our smoke target.

When the registry crawler lands (Day 2-3), it will deposit auto-generated
specs into `servers/community/` after Docker sandboxing is wired up. Until
then, only first-party `@modelcontextprotocol/*` servers should be
benchmarked. See `AGENTS.md` for the safety rationale.
