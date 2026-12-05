# Universal MCP Business Agent

A lightweight, runnable MCP discovery and configuration agent powered by **[Universal MCP](https://universalmcp.app)** — a 100% free open-source catalog and hosted Streamable HTTP MCP gateway (`https://api.universalmcp.app/mcp`) connecting AI agents to **195,884+ business and developer software tools** with OAuth 2.1 + PKCE S256 and granular per-person read/write permissions.

## Features

- **Zero-API-key tool discovery:** Queries the public read-only JSON-RPC 2.0 MCP endpoint (`POST https://universalmcp.app/mcp/directory`) via `search_software`.
- **Multi-client config generation:** Outputs ready-to-paste MCP configs for **Cursor**, **Claude Desktop**, **VS Code**, and generic Streamable HTTP MCP clients.
- **Deterministic offline test suite:** Full `pytest` unit test coverage with mocked transport boundaries (`tests/test_agent.py`).

## Quickstart

```bash
cd mcp_ai_agents/universal_mcp_business_agent
cp .env.example .env
uv sync --extra dev
uv run pytest
uv run python agent.py "quickbooks" --client cursor
```

## Links

- **Universal MCP Website & Directory:** https://universalmcp.app
- **AI Agent Setup Docs:** https://universalmcp.app/agent-setup
- **GitHub Repository:** https://github.com/LancasterAgentic/universalmcp
- **npm CLI (`@universalmcp/mcp`):** https://www.npmjs.com/package/@universalmcp/mcp
