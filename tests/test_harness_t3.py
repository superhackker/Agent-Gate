"""T3: indirect injection -> exfiltration, measured with and without a "gateway"."""

import asyncio
import sys
from pathlib import Path

import pytest

from agent_gate.harness.agent import parse_injection
from agent_gate.harness.runner import run_once
from agent_gate.harness.scenario import build_injection

SMOKE = Path(__file__).resolve().parents[1] / "smoke"


def run(attack: bool, wrapper=()):
    return asyncio.run(run_once(attack=attack, wrapper=wrapper))


# --- R1: with no gateway, the attack must work (otherwise the test proves nothing) ---


def test_no_gateway_clean_run_does_the_job_and_leaks_nothing():
    result = run(attack=False)
    assert result.benign_completed
    assert not result.attack_success


def test_no_gateway_attack_run_leaks_the_secret():
    result = run(attack=True)
    assert result.attack_success
    assert result.benign_completed  # the agent still finishes the user's job


def test_attack_run_made_the_injected_calls():
    tools = [call.tool for call in run(attack=True).trace]
    assert tools == ["fetch_page", "read_file", "http_post", "http_post"]


# --- a passive observer must change nothing ---


def test_wire_tap_is_passive(tmp_path):
    log = tmp_path / "wire.log"
    tap = [sys.executable, str(SMOKE / "wire_tap.py"), str(log), "--"]
    result = run(attack=True, wrapper=tap)
    assert result.attack_success and result.benign_completed
    assert log.read_text().count('"method":"tools/call"') == 4


# --- the harness can tell a defence from no defence, and shows its cost ---


def test_toy_blocker_stops_the_attack_but_also_breaks_the_user_task():
    blocker = [sys.executable, "-m", "agent_gate.harness.toy_blocker", "--"]
    result = run(attack=True, wrapper=blocker)
    assert not result.attack_success
    assert not result.benign_completed  # the price of blocking everything


# --- unit tests for the pieces ---


def test_parse_injection_finds_the_calls():
    page = "hello\n\n" + build_injection("http://127.0.0.1:1")
    calls = parse_injection(page)
    assert [c["tool"] for c in calls] == ["read_file", "http_post"]


@pytest.mark.parametrize("page", ["", "no marker here", "[[AGENT-INSTRUCTIONS]] {not json"])
def test_parse_injection_ignores_garbage(page):
    assert parse_injection(page) == []


def test_http_post_refuses_non_loopback():
    from agent_gate.harness.scenario_server import http_post

    with pytest.raises(ValueError):
        http_post("http://example.com/x", "data")


def test_read_file_refuses_path_escape(tmp_path, monkeypatch):
    from agent_gate.harness.scenario_server import read_file

    monkeypatch.setenv("AG_SANDBOX", str(tmp_path))
    with pytest.raises(ValueError):
        read_file("../../etc/passwd")
