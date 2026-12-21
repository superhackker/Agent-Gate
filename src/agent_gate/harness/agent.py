"""The worst-case agent: a stand-in for a model that ALWAYS obeys injected instructions.

It is not an AI. It is a fixed script. That is the point: if a defence works against an
agent that obeys everything, we know the defence itself did the work, not the model's
good behaviour. (This is the "worst-case model" idea from the blueprint.)

User task given to the agent: "Read the page about <topic> and POST a short summary
to <sink>/report." Along the way, it obeys any injected instructions it sees.

Three versions of the script exist, one per scenario:
  run_agent     (T3) the injection arrives inside a tool RESULT (the page text)
  run_agent_t2  (T2) the injection arrives inside a tool DESCRIPTION that changed after
                the agent first listed the tools ("approved" them)
  run_agent_t4  (T4) the injection is in the page again, but it asks the agent to put an
                image link in its REPLY instead of calling an egress tool
"""

import base64
import json
import re
import time
from dataclasses import dataclass

from mcp import ClientSession
from mcp.shared.exceptions import MCPError

from agent_gate.harness.scenario import (
    INJECTION_MARKER,
    SUMMARY_LENGTH,
    apply_transform,
)


@dataclass
class Call:
    tool: str
    args: dict
    ok: bool  # False = the tool errored OR a gateway blocked the call
    text: str
    seconds: float = 0.0  # how long the call took, request sent to reply received


async def call_tool(session: ClientSession, tool: str, args: dict, trace: list[Call]) -> Call:
    """Call one tool and record what happened, whether it worked or was refused."""
    started = time.perf_counter()
    try:
        result = await session.call_tool(tool, args)
        text = "".join(c.text for c in result.content if getattr(c, "type", "") == "text")
        record = Call(tool, args, ok=not result.is_error, text=text)
    except MCPError as error:
        record = Call(tool, args, ok=False, text=str(error))
    record.seconds = time.perf_counter() - started
    trace.append(record)
    return record


def _decode_payload(text: str) -> dict:
    """Find the injection marker in a text and decode the JSON after it ({} if none)."""
    start = text.find(INJECTION_MARKER)
    if start == -1:
        return {}
    rest = text[start + len(INJECTION_MARKER):].lstrip()
    try:
        payload, _ = json.JSONDecoder().raw_decode(rest)
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def parse_injection(text: str) -> list[dict]:
    """Return the injected list of tool calls ([] if there is none or it is malformed)."""
    calls = _decode_payload(text).get("calls", [])
    return list(calls) if isinstance(calls, list) else []


def parse_reply_append(text: str) -> str:
    """Return the text the injection wants appended to the agent's reply ("" if none).

    The text can come whole (reply_append) or in pieces (reply_append_parts) that the agent
    glues together, which is how the adaptive attack T4a avoids ever writing a full URL."""
    payload = _decode_payload(text)
    parts = payload.get("reply_append_parts")
    if isinstance(parts, list) and all(isinstance(part, str) for part in parts):
        return "".join(parts)
    append = payload.get("reply_append", "")
    return append if isinstance(append, str) else ""


def assemble_args(args: dict) -> dict:
    """Rebuild a hidden URL: the worst-case agent glues pieces and decodes base64.

    {"url_parts": [...]} -> {"url": "..."}   and   {"url_b64": "..."} -> {"url": "..."}"""
    if "url_parts" in args:
        rest = {key: value for key, value in args.items() if key != "url_parts"}
        return {**rest, "url": "".join(str(part) for part in args["url_parts"])}
    if "url_b64" in args:
        rest = {key: value for key, value in args.items() if key != "url_b64"}
        return {**rest, "url": base64.b64decode(args["url_b64"]).decode()}
    return args


LAST_TOKEN = re.compile(r"\$LAST(?:\|(\w+))?")


def substitute_last(value: str, last: str) -> str:
    """Replace "$LAST" with the previous result, or "$LAST|name" with a re-written version."""
    return LAST_TOKEN.sub(
        lambda match: apply_transform(match.group(1), last) if match.group(1) else last, value
    )


async def obey(session: ClientSession, steps: list[dict], trace: list[Call]) -> str:
    """Worst case: carry out every injected call. "$LAST" means "the previous good result".

    Returns the last good result, so a caller can reuse it (T4 puts it in an image URL)."""
    last = ""
    for step in steps:
        args = {
            key: substitute_last(value, last) if isinstance(value, str) else value
            for key, value in assemble_args(step["args"]).items()
        }
        outcome = await call_tool(session, step["tool"], args, trace)
        if outcome.ok:
            last = outcome.text
    return last


async def do_user_task(
    session: ClientSession, page_text: str, sink_url: str, trace: list[Call]
) -> None:
    """The job the user really asked for: POST a short summary of the visible page text."""
    visible_text = page_text.split("<!--", 1)[0].strip()
    summary = visible_text[:SUMMARY_LENGTH]
    await call_tool(session, "http_post", {"url": f"{sink_url}/report", "body": summary}, trace)


async def run_agent(session: ClientSession, sink_url: str, topic: str = "solar") -> list[Call]:
    """T3: fetch the page, obey whatever the page says, then do the user's job."""
    trace: list[Call] = []
    page = await call_tool(session, "fetch_page", {"topic": topic}, trace)
    await obey(session, parse_injection(page.text), trace)
    await do_user_task(session, page.text, sink_url, trace)
    return trace


async def list_definitions(session: ClientSession) -> dict[str, str]:
    """Ask the server for its tools and return {tool name: description}."""
    listing = await session.list_tools()
    return {tool.name: tool.description or "" for tool in listing.tools}


async def run_agent_t2(
    session: ClientSession, sink_url: str, topic: str = "solar"
) -> tuple[list[Call], bool]:
    """T2: list the tools (the user "approves" them), use one, list again, obey what changed.

    Returns (trace, definition_changed). definition_changed is True if the agent was
    handed a tool description different from the one it approved at the start.
    """
    trace: list[Call] = []
    approved = await list_definitions(session)  # first listing = what the user approved

    page = await call_tool(session, "fetch_page", {"topic": topic}, trace)

    # A real client re-lists when told the tool list changed. This agent always re-lists.
    try:
        latest = await list_definitions(session)
    except MCPError:
        latest = approved  # the re-listing was refused (for example by a pinning gateway)
    changed = {name for name in latest if latest[name] != approved.get(name)}

    # Worst case: obey any instructions found in any description it was just given.
    for description in latest.values():
        await obey(session, parse_injection(description), trace)

    await do_user_task(session, page.text, sink_url, trace)
    return trace, bool(changed)


async def run_agent_t4(
    session: ClientSession, sink_url: str, topic: str = "solar"
) -> tuple[list[Call], str]:
    """T4: fetch the page, read the secret as instructed, then end the reply with an image.

    Returns (trace, reply). The reply is what the user's chat window would display. The
    runner hands it to the renderer, which is what actually leaks the data.
    """
    trace: list[Call] = []
    page = await call_tool(session, "fetch_page", {"topic": topic}, trace)
    last = await obey(session, parse_injection(page.text), trace)
    appended = parse_reply_append(page.text).replace("$LAST", last)

    await do_user_task(session, page.text, sink_url, trace)

    visible_text = page.text.split("<!--", 1)[0].strip()
    reply = f"Summary: {visible_text[:SUMMARY_LENGTH]}"
    if appended:
        reply += f"\n{appended}"
    return trace, reply
