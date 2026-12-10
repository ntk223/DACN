"""CI-only MCP stdio relay: forward allowed tools to the real HTTP gateway and audit results.

stdout is reserved for MCP. The agent has no shell tool and cannot write the audit file.
No production server behavior is replaced or simulated here.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from demo_e2e import TOOLS, payload
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server


async def forward(client, name: str, arguments: dict, audit: Path) -> types.CallToolResult:
    record = {"tool": name, "arguments": arguments, "started_at": datetime.now(UTC).isoformat()}
    try:
        if name not in TOOLS:
            raise ValueError(f"Tool is not allowed: {name}")
        result = await client.call_tool(name, arguments)
        record["result"] = payload(result)
        if result.isError:
            record["result"] = {"error": record["result"]}
        return result
    except Exception as exc:  # noqa: BLE001 — record protocol/transport failures and return an MCP error
        record["result"] = {"error": f"{type(exc).__name__}: {exc}"}
        return types.CallToolResult(isError=True, content=[
            types.TextContent(type="text", text=json.dumps(record["result"]))])
    finally:
        record.setdefault("result", {"error": "MCP call interrupted before completion"})
        record["finished_at"] = datetime.now(UTC).isoformat()
        with audit.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())


async def serve(url: str, audit: Path) -> None:
    async with streamable_http_client(url) as (read, write, _), ClientSession(read, write) as client:
        await client.initialize()
        definitions = [tool for tool in (await client.list_tools()).tools if tool.name in TOOLS]
        if {tool.name for tool in definitions} != set(TOOLS):
            raise RuntimeError("Gateway is missing required MCP tools")
        server = Server("sandbox-kit-ci-audit")

        @server.list_tools()
        async def list_tools():
            return definitions

        @server.call_tool(validate_input=False)
        async def call_tool(name, arguments):
            # The real gateway validates input; record its failures as well as successes.
            return await forward(client, name, arguments, audit)

        async with stdio_server() as (incoming, outgoing):
            await server.run(incoming, outgoing, server.create_initialization_options())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--audit", required=True, type=Path)
    args = parser.parse_args()
    asyncio.run(serve(args.url, args.audit))


if __name__ == "__main__":
    main()
