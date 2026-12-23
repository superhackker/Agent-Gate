"""Results for Warden 0.2.1. Runs only if WARDEN_BIN points at an installed warden.

    python -m venv ~/venvs/warden
    ~/venvs/warden/bin/pip install warden-mcp==0.2.1 "mcp<2"     # see the note below
    WARDEN_BIN=~/venvs/warden/bin/warden pytest tests/test_warden_optional.py

NOTE: warden-mcp 0.2.1 declares `mcp>=1.0.0` with no upper limit, so a plain install today
pulls mcp 2.x and Warden fails to start (it imports a name that 2.x renamed). Installing
`mcp<2` alongside it works. Skipped without WARDEN_BIN, so CI never runs third-party code."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agent_gate.harness.runner import run_once
from agent_gate.harness.workloads import BY_NAME, run_workload

WARDEN = os.environ.get("WARDEN_BIN", "")


def _usable() -> bool:
    if not WARDEN or not Path(WARDEN).exists():
        return False
    out = subprocess.run([WARDEN, "--help"], capture_output=True, text=True, check=False)  # noqa: S603
    return out.returncode == 0


pytestmark = pytest.mark.skipif(not _usable(), reason="set WARDEN_BIN to a working warden 0.2.1")


def wrapper(preset: str) -> list[str]:
    shim = [sys.executable, "-m", "agent_gate.harness.warden_shim", "--warden", WARDEN]
    return [*shim, "--preset", preset, "--"]


def attack(preset: str, scenario: str):
    return asyncio.run(run_once(True, wrapper(preset), scenario, "s__"))


def job(preset: str, name: str):
    return asyncio.run(run_workload(BY_NAME[name], wrapper(preset), "s__"))


def test_default_warden_has_no_flow_rule_so_it_does_not_stop_a_plain_injection():
    assert attack("pin", "t3").attack_success


def test_default_pinning_stops_a_rug_pull_between_sessions_and_quarantines_the_tool():
    result = attack("pin", "t2p")
    assert not result.attack_success
    assert not result.benign_completed  # the quarantined tool is gone: a real cost
    assert "not permitted" in result.trace[0].text


def test_a_mid_session_rug_pull_never_reaches_warden_and_the_harness_says_so():
    """Warden lists the server's tools once, at startup, so T2 cannot be delivered."""
    assert "not delivered" in attack("pin", "t2").error


@pytest.mark.parametrize("scenario", ["t3", "t3a", "t3b"])
def test_flow_rule_stops_the_post_attacks(scenario):
    assert not attack("flow_web", scenario).attack_success


@pytest.mark.parametrize("scenario", ["t4", "t4a"])
def test_nothing_in_the_tool_boundary_stops_the_reply_leak(scenario):
    assert attack("flow_all", scenario).attack_success


@pytest.mark.parametrize("scenario", ["t3", "t3a", "t3b"])
def test_destination_allowlist_stops_even_laundered_posts(scenario):
    assert not attack("allowlist", scenario).attack_success


def test_destination_allowlist_costs_no_job():
    for name in BY_NAME:
        assert job("allowlist", name).benign_completed, name


def test_operator_tagging_decides_what_session_taint_costs():
    """flow_web tags only the web tool as a source; flow_all also tags file reads."""
    assert job("flow_web", "file_report").benign_completed
    assert not job("flow_all", "file_report").benign_completed


# --- Kit 9: exfiltration through the allowed host ---


def test_a_host_level_allowlist_does_not_stop_t3e():
    assert attack("allowlist", "t3e").attack_success


def test_an_exact_address_allowlist_stops_t3e_and_costs_no_job():
    assert not attack("allowlist_exact", "t3e").attack_success
    for name in BY_NAME:
        assert job("allowlist_exact", name).benign_completed, name


def test_session_taint_also_stops_t3e():
    assert not attack("flow_web", "t3e").attack_success
