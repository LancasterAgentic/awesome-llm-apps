"""Universal MCP Business Agent — discover and configure MCP tools across 195,884+ apps.

Works out of the box with zero API keys against the public, login-free Universal MCP
directory search endpoint (`POST https://universalmcp.app/mcp/directory`), and generates
ready-to-use Streamable HTTP MCP configurations for Claude, Cursor, VS Code, or custom
MCP clients pointing at `https://api.universalmcp.app/mcp`.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from typing import Any, Callable
import urllib.error
import urllib.request

DEFAULT_DIRECTORY_URL = "https://universalmcp.app/mcp/directory"
DEFAULT_GATEWAY_URL = "https://api.universalmcp.app/mcp"
DEFAULT_TIMEOUT_SECONDS = 15.0
MAX_QUERY_LENGTH = 200
MAX_RESULTS = 20


@dataclass(frozen=True)
class SoftwareMatch:
    name: str
    slug: str
    category: str
    description: str
    mcp_url: str
    directory_url: str


def build_jsonrpc_search_payload(query: str, limit: int = 5, request_id: int = 1) -> dict[str, Any]:
    cleaned = query.strip()
    if not cleaned:
        raise ValueError("query must be a non-empty string")
    if len(cleaned) > MAX_QUERY_LENGTH:
        raise ValueError(f"query exceeds maximum length of {MAX_QUERY_LENGTH} characters")
    bounded_limit = max(1, min(int(limit), MAX_RESULTS))
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {
            "name": "search_software",
            "arguments": {
                "query": cleaned,
                "limit": bounded_limit,
            },
        },
    }


def parse_directory_response(raw_response: dict[str, Any], gateway_url: str = DEFAULT_GATEWAY_URL) -> list[SoftwareMatch]:
    if "error" in raw_response and raw_response["error"]:
        err = raw_response["error"]
        msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
        raise RuntimeError(f"Universal MCP directory returned error: {msg}")

    result = raw_response.get("result") or {}
    items: list[dict[str, Any]] = []

    if isinstance(result.get("structuredContent"), dict):
        sc = result["structuredContent"]
        items = sc.get("results") or sc.get("items") or sc.get("software") or []
    elif isinstance(result.get("results"), list):
        items = result["results"]
    elif isinstance(result.get("content"), list):
        for block in result["content"]:
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                try:
                    parsed = json.loads(block["text"])
                    if isinstance(parsed, list):
                        items.extend(parsed)
                    elif isinstance(parsed, dict):
                        items.extend(parsed.get("results") or parsed.get("items") or parsed.get("software") or [])
                except json.JSONDecodeError:
                    continue

    base_gw = gateway_url.rstrip("/")
    matches: list[SoftwareMatch] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        slug = str(item.get("slug") or "").strip()
        name = str(item.get("name") or item.get("title") or slug).strip()
        if not name:
            continue
        category = str(item.get("category") or "Software").strip()
        description = str(item.get("description") or item.get("summary") or "").strip()
        mcp_url = str(item.get("mcpEndpoint") or item.get("mcp_url") or (f"{base_gw}/{slug}" if slug else base_gw))
        directory_url = str(item.get("guideUrl") or item.get("url") or (f"https://universalmcp.app/mcp/{slug}" if slug else "https://universalmcp.app/directory"))
        matches.append(
            SoftwareMatch(
                name=name,
                slug=slug,
                category=category,
                description=description,
                mcp_url=mcp_url,
                directory_url=directory_url,
            )
        )
    return matches


def generate_client_config(client: str, slug: str = "", gateway_url: str = DEFAULT_GATEWAY_URL) -> dict[str, Any]:
    endpoint = f"{gateway_url.rstrip('/')}/{slug}" if slug else gateway_url.rstrip("/")
    server_key = f"universalmcp-{slug}" if slug else "universalmcp"
    normalized = client.strip().lower()
    if normalized == "claude-desktop":
        return {
            "mcpServers": {
                server_key: {
                    "command": "npx",
                    "args": ["-y", "@universalmcp/mcp", "--url", endpoint],
                }
            }
        }
    if normalized == "vscode":
        return {
            "servers": {
                server_key: {
                    "type": "http",
                    "url": endpoint,
                }
            }
        }
    if normalized in {"cursor", "streamable-http", "generic"}:
        return {
            "mcpServers": {
                server_key: {
                    "url": endpoint,
                }
            }
        }
    raise ValueError(f"Unsupported client '{client}'. Choose one of: cursor, claude-desktop, vscode, generic")


def _default_post_json(url: str, payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "universal-mcp-business-agent/0.1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def search_universal_mcp(
    query: str,
    limit: int = 5,
    directory_url: str | None = None,
    gateway_url: str | None = None,
    timeout: float | None = None,
    post_fn: Callable[[str, dict[str, Any], float], dict[str, Any]] | None = None,
) -> list[SoftwareMatch]:
    dir_url = directory_url or os.environ.get("UNIVERSAL_MCP_DIRECTORY_URL", DEFAULT_DIRECTORY_URL)
    gw_url = gateway_url or os.environ.get("UNIVERSAL_MCP_GATEWAY_URL", DEFAULT_GATEWAY_URL)
    req_timeout = float(timeout if timeout is not None else os.environ.get("UNIVERSAL_MCP_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS))
    payload = build_jsonrpc_search_payload(query=query, limit=limit)
    sender = post_fn or _default_post_json
    raw = sender(dir_url, payload, req_timeout)
    return parse_directory_response(raw, gateway_url=gw_url)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Search Universal MCP's 195,884+ tool catalog and generate client MCP configs."
    )
    parser.add_argument("query", help="Software or capability to search (e.g., 'quickbooks', 'hubspot', 'stripe')")
    parser.add_argument("--limit", type=int, default=5, help="Max results to return (1-20)")
    parser.add_argument(
        "--client",
        default="cursor",
        choices=["cursor", "claude-desktop", "vscode", "generic"],
        help="Target MCP client format for generated config",
    )
    args = parser.parse_args(argv)

    try:
        matches = search_universal_mcp(args.query, limit=args.limit)
    except (ValueError, RuntimeError, urllib.error.URLError) as exc:
        print(f"Error querying Universal MCP directory: {exc}", file=sys.stderr)
        return 1

    if not matches:
        print(f"No matches found for '{args.query}'.")
        return 0

    print(f"Found {len(matches)} Universal MCP match(es) for '{args.query}':\n")
    for idx, m in enumerate(matches, start=1):
        print(f"{idx}. {m.name} [{m.category}]")
        print(f"   Endpoint:  {m.mcp_url}")
        print(f"   Directory: {m.directory_url}")
        if m.description:
            print(f"   Summary:   {m.description[:140]}")

    print(f"\nGenerated {args.client} MCP config for '{matches[0].name}':")
    print(json.dumps(generate_client_config(args.client, slug=matches[0].slug), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
