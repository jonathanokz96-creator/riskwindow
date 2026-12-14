#!/usr/bin/env python3
"""RiskWindow MCP server (stdio, standard library only).

Lets an AI agent ask: "is now inside a no-trade window?" before it
touches a trading workflow.

Run:  python3 mcp/server.py
Tools:
  riskwindow_status       - current level (ftmo/avoid/clear) + next event
  riskwindow_next_events  - upcoming events with windows (limit arg)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from riskwindow import build_events, load_schedule, status_at  # noqa: E402

EVENTS = build_events(load_schedule(ROOT / "data" / "schedule.json"))

TOOLS = [
    {
        "name": "riskwindow_status",
        "description": (
            "Check whether a moment (default: now) falls inside a US market "
            "no-trade window. Returns level ftmo (restricted +-2min), avoid "
            "(volatility window) or clear, plus the active/next event with "
            "UTC, Eastern and Kuala Lumpur times."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "at_iso": {
                    "type": "string",
                    "description": "Optional ISO-8601 datetime to check, e.g. 2026-12-15T13:30:00Z",
                }
            },
        },
    },
    {
        "name": "riskwindow_next_events",
        "description": "List upcoming US market events with their no-trade windows.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10}
            },
        },
    },
]


def call_tool(name: str, args: dict) -> dict:
    if name == "riskwindow_status":
        at = None
        if args.get("at_iso"):
            at = datetime.fromisoformat(args["at_iso"].replace("Z", "+00:00"))
        return status_at(EVENTS, at)
    if name == "riskwindow_next_events":
        limit = int(args.get("limit", 10))
        now = datetime.now(timezone.utc)
        upcoming = [
            e for e in EVENTS
            if datetime.fromisoformat(e["avoid_window"]["end_utc"].replace("Z", "+00:00")) >= now
        ]
        return {"events": upcoming[:limit]}
    raise ValueError(f"unknown tool: {name}")


def handle(msg: dict) -> dict | None:
    method = msg.get("method", "")
    msg_id = msg.get("id")
    if method == "initialize":
        result = {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "riskwindow", "version": "0.1.0"},
        }
    elif method == "notifications/initialized":
        return None
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = msg.get("params", {})
        try:
            payload = call_tool(params.get("name", ""), params.get("arguments") or {})
            result = {
                "content": [
                    {"type": "text", "text": json.dumps(payload, ensure_ascii=False)}
                ]
            }
        except Exception as exc:  # report as tool error, keep server alive
            result = {
                "content": [{"type": "text", "text": f"error: {exc}"}],
                "isError": True,
            }
    else:
        if msg_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"method not found: {method}"},
        }
    if msg_id is None:
        return None
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(msg)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
