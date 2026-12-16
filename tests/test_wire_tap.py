"""The wire tap must be invisible to client and server, and must log every message."""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SMOKE = Path(__file__).resolve().parents[1] / "smoke"


async def _run_through_tap(log_path: Path):
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            str(SMOKE / "wire_tap.py"),
            str(log_path),
            "--",
            sys.executable,
            str(SMOKE / "demo_server.py"),
        ],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            result = await session.call_tool("add", {"a": 2, "b": 3})
            return [t.name for t in tools.tools], result.content[0].text


def test_tap_passes_traffic_through_and_logs_it(tmp_path):
    log_path = tmp_path / "wire.log"
    names, text = asyncio.run(_run_through_tap(log_path))

    # Behaviour is unchanged by the tap.
    assert names == ["add"]
    assert text == "5"

    # Every message was logged with its direction.
    entries = [line.split(" ", 1) for line in log_path.read_text().splitlines()]
    methods = [
        json.loads(body).get("method")
        for direction, body in entries
        if direction == "C->S"
    ]
    assert "tools/list" in methods
    assert "tools/call" in methods
    assert any(direction == "S->C" for direction, _ in entries)
