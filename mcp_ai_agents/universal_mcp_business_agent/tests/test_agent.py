"""Deterministic offline unit tests for Universal MCP Business Agent."""

from __future__ import annotations

import json
import pytest

from agent import (
    build_jsonrpc_search_payload,
    generate_client_config,
    parse_directory_response,
    search_universal_mcp,
)


def test_build_jsonrpc_search_payload_bounds_and_validation() -> None:
    payload = build_jsonrpc_search_payload("  QuickBooks  ", limit=99)
    assert payload["jsonrpc"] == "2.0"
    assert payload["method"] == "tools/call"
    assert payload["params"]["name"] == "search_software"
    assert payload["params"]["arguments"] == {"query": "QuickBooks", "limit": 20}

    with pytest.raises(ValueError):
        build_jsonrpc_search_payload("   ")


def test_parse_directory_response_from_text_content() -> None:
    sample_raw = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(
                        {
                            "results": [
                                {
                                    "name": "HubSpot",
                                    "slug": "hubspot",
                                    "category": "CRM & Sales",
                                    "description": "Contacts, deals, pipelines, and support tickets.",
                                }
                            ]
                        }
                    ),
                }
            ]
        },
    }
    matches = parse_directory_response(sample_raw)
    assert len(matches) == 1
    assert matches[0].name == "HubSpot"
    assert matches[0].mcp_url == "https://api.universalmcp.app/mcp/hubspot"
    assert matches[0].directory_url == "https://universalmcp.app/mcp/hubspot"


def test_search_universal_mcp_with_mocked_transport() -> None:
    captured = {}

    def fake_post(url: str, payload: dict, timeout: float) -> dict:
        captured["url"] = url
        captured["payload"] = payload
        captured["timeout"] = timeout
        return {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {
                "structuredContent": {
                    "results": [
                        {
                            "name": "Stripe",
                            "slug": "stripe",
                            "category": "Finance & Payments",
                            "description": "Payments, invoices, subscriptions, and payouts.",
                        }
                    ]
                }
            },
        }

    matches = search_universal_mcp("stripe", limit=3, timeout=10.0, post_fn=fake_post)
    assert captured["url"] == "https://universalmcp.app/mcp/directory"
    assert captured["timeout"] == 10.0
    assert len(matches) == 1
    assert matches[0].slug == "stripe"


def test_generate_client_configs() -> None:
    cursor_cfg = generate_client_config("cursor", slug="stripe")
    assert cursor_cfg["mcpServers"]["universalmcp-stripe"]["url"] == "https://api.universalmcp.app/mcp/stripe"

    claude_cfg = generate_client_config("claude-desktop", slug="stripe")
    assert claude_cfg["mcpServers"]["universalmcp-stripe"]["command"] == "npx"

    vscode_cfg = generate_client_config("vscode")
    assert vscode_cfg["servers"]["universalmcp"]["type"] == "http"

    with pytest.raises(ValueError):
        generate_client_config("unknown-client")
