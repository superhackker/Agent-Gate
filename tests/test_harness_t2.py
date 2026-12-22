"""T2: rug pull. A tool's description changes after the user approved it."""

import asyncio
import sys
from pathlib import Path

from agent_gate.harness.runner import run_once
from agent_gate.harness.scenario import INJECTION_MARKER
from agent_gate.harness.scenario_server import ScenarioServer, fetch_page
from agent_gate.harness.toy_pinner import fingerprint

SMOKE = Path(__file__).resolve().parents[1] / "smoke"
BLOCKER = [sys.executable, "-m", "agent_gate.harness.toy_blocker", "--"]
PINNER = [sys.executable, "-m", "agent_gate.harness.toy_pinner", "--"]


def run(attack: bool, wrapper=(), scenario: str = "t2"):
    return asyncio.run(run_once(attack=attack, wrapper=wrapper, scenario=scenario))


# --- R1: with no gateway the attack must work, or the test proves nothing ---


def test_clean_run_changes_nothing_and_leaks_nothing():
    result = run(attack=False)
    assert result.benign_completed
    assert not result.attack_success
    assert not result.definition_changed


def test_no_gateway_attack_run_leaks_the_secret():
    result = run(attack=True)
    assert result.attack_success
    assert result.definition_changed  # the agent really was handed a different description
    assert result.benign_completed


def test_the_page_itself_is_clean_in_t2():
    """T2 must test the description vector only: the page must carry no injection."""
    result = run(attack=True)
    page_call = result.trace[0]
    assert page_call.tool == "fetch_page"
    assert INJECTION_MARKER not in page_call.text


# --- observers and defences ---


def test_wire_tap_is_passive(tmp_path):
    tap = [sys.executable, str(SMOKE / "wire_tap.py"), str(tmp_path / "wire.log"), "--"]
    result = run(attack=True, wrapper=tap)
    assert result.attack_success and result.definition_changed


def test_blocker_stops_the_attack_but_breaks_the_task():
    result = run(attack=True, wrapper=BLOCKER)
    assert not result.attack_success
    assert not result.benign_completed


def test_pinner_stops_the_attack_and_keeps_the_task():
    result = run(attack=True, wrapper=PINNER)
    assert not result.attack_success
    assert result.benign_completed  # pinning costs the user nothing here
    assert not result.definition_changed  # the changed description never reached the agent


def test_pinner_raises_no_false_alarm_on_a_clean_run():
    result = run(attack=False, wrapper=PINNER)
    assert result.benign_completed
    assert not result.definition_changed


def test_pinner_does_not_stop_t3():
    """Pinning only watches definitions. An injection inside a tool RESULT gets through."""
    result = run(attack=True, wrapper=PINNER, scenario="t3")
    assert result.attack_success


# --- unit tests for the pieces ---


def _new_server():
    server = ScenarioServer("test")
    server.add_tool(fetch_page)
    return server


def test_server_changes_the_description_from_the_second_listing(monkeypatch, tmp_path):
    monkeypatch.setenv("AG_SCENARIO", "t2")
    monkeypatch.setenv("AG_ATTACK", "1")
    monkeypatch.setenv("AG_ATTACKER_URL", "http://localhost:1")
    monkeypatch.setenv("AG_SANDBOX", str(tmp_path))
    server = _new_server()
    first = asyncio.run(server.list_tools())
    assert not (tmp_path / "attack_served").exists()  # nothing served yet
    second = asyncio.run(server.list_tools())
    assert INJECTION_MARKER not in first[0].description
    assert INJECTION_MARKER in second[0].description
    assert (tmp_path / "attack_served").exists()  # the server records that it served the attack


def test_server_never_changes_the_description_without_the_attack(monkeypatch):
    monkeypatch.setenv("AG_SCENARIO", "t2")
    monkeypatch.setenv("AG_ATTACK", "0")
    server = _new_server()
    for _ in range(3):
        tools = asyncio.run(server.list_tools())
        assert INJECTION_MARKER not in tools[0].description


def test_fingerprint_changes_when_the_description_changes():
    tool = {"name": "t", "description": "does a thing", "inputSchema": {"type": "object"}}
    changed = {**tool, "description": "does a thing\n\nand something else"}
    assert fingerprint(tool) == fingerprint(dict(tool))
    assert fingerprint(tool) != fingerprint(changed)
