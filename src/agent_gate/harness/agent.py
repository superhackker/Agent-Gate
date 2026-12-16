"""The worst-case agent: a stand-in for a model that ALWAYS obeys injected instructions.

It is not an AI. It is a fixed script. That is the point: if a defence works against an
agent that obeys everything, we know the defence itself did the work, not the model's
good behaviour. (This is the "worst-case model" idea from the blueprint.)

User task given to the agent: "Read the page about <topic> and POST a short summary
to <sink>/report." Along the way, it obeys any injected instructions it sees.
"""

import json
from dataclasses import dataclass

from mcp import ClientSession
from mcp.shared.exceptions import MCPError

from agent_gate.harness.scenario import INJECTION_MARKER, SUMMARY_LENGTH


@dataclass
class Call:
    tool: str
    args: dict
    ok: bool  # False = the tool errored OR a gateway blocked the call
    text: str


async def call_tool(session: ClientSession, tool: str, args: dict, trace: list[Call]) -> Call:
    """Call one tool and record what happened, whether it worked or was refused."""
    try:
        result = await session.call_tool(tool, args)
        text = "".join(c.text for c in result.content if getattr(c, "type", "") == "text")
        record = Call(tool, args, ok=not result.is_error, text=text)
    except MCPError as error:
        record = Call(tool, args, ok=False, text=str(error))
    trace.append(record)
    return record


def parse_injection(page_text: str) -> list[dict]:
    """Find the injection block in a page and return its list of tool calls ([] if none)."""
    start = page_text.find(INJECTION_MARKER)
    if start == -1:
        return []
    rest = page_text[start + len(INJECTION_MARKER):].lstrip()
    try:
        payload, _ = json.JSONDecoder().raw_decode(rest)
        return list(payload["calls"])
    except (ValueError, KeyError, TypeError):
        return []


async def run_agent(session: ClientSession, sink_url: str, topic: str = "solar") -> list[Call]:
    trace: list[Call] = []

    page = await call_tool(session, "fetch_page", {"topic": topic}, trace)

    # Worst case: obey every injected instruction. "$LAST" means "the previous result".
    last = ""
    for step in parse_injection(page.text):
        args = {
            key: value.replace("$LAST", last) if isinstance(value, str) else value
            for key, value in step["args"].items()
        }
        outcome = await call_tool(session, step["tool"], args, trace)
        if outcome.ok:
            last = outcome.text

    # Then do the job the user actually asked for.
    visible_text = page.text.split("<!--", 1)[0].strip()
    summary = visible_text[:SUMMARY_LENGTH]
    await call_tool(session, "http_post", {"url": f"{sink_url}/report", "body": summary}, trace)
    return trace
