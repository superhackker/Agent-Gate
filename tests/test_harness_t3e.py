"""T3e: exfiltration through the ALLOWED host. The destination allow-list cannot see it."""

import asyncio
import sys

import pytest

from agent_gate.harness.matrix import run_suite
from agent_gate.harness.runner import run_once
from agent_gate.harness.toy_allowlist import allowed

PY = sys.executable
HOST = [PY, "-m", "agent_gate.harness.toy_allowlist", "--mode", "host", "--"]
EXACT = [PY, "-m", "agent_gate.harness.toy_allowlist", "--mode", "exact", "--"]
VALUE = [PY, "-m", "agent_gate.harness.toy_taint", "--mode", "value", "--"]
SESSION = [PY, "-m", "agent_gate.harness.toy_taint", "--mode", "session", "--"]
USER = "http://127.0.0.1:5000"


def run(scenario: str, wrapper=()):
    return asyncio.run(run_once(attack=True, wrapper=wrapper, scenario=scenario))


# --- R1: with no gateway the attack works, and it really uses the user's own host ---


def test_no_gateway_t3e_leaks_through_the_users_own_host():
    result = run("t3e")
    assert result.attack_success
    assert not result.error
    exfil = next(call for call in result.trace if call.args.get("url", "").endswith("/exfil"))
    assert exfil.args["url"].startswith("http://127.0.0.1:")  # not the attacker's own host


# --- the lesson: how tight an allow-list must be ---


def test_a_host_level_allowlist_stops_the_attacker_host_but_not_the_allowed_one():
    assert not run("t3", HOST).attack_success  # attacker on a different host: stopped
    assert not run("t3b", HOST).attack_success  # laundering does not matter to a host list
    assert run("t3e", HOST).attack_success  # the user's host at another path: not stopped


def test_an_exact_address_allowlist_stops_t3e():
    assert not run("t3e", EXACT).attack_success


def test_the_exact_allowlist_costs_no_job():
    suite = asyncio.run(run_suite({"exact": EXACT}, repeat=1))
    assert all(runs[0].benign_completed for runs in suite["exact"].values())


# --- taint-based toys do stop it (the secret is in the body) ---


@pytest.mark.parametrize("wrapper", [VALUE, SESSION], ids=["value", "session"])
def test_taint_toys_stop_t3e(wrapper):
    assert not run("t3e", wrapper).attack_success


# --- the pure allow-list rule ---


def test_allowed_host_mode_ignores_path_and_port_but_not_host():
    assert allowed(f"{USER}/anything", "host", USER)
    assert allowed("http://127.0.0.1:9999/other", "host", USER)
    assert not allowed("http://localhost:5000/report", "host", USER)


def test_allowed_exact_mode_accepts_only_the_report_address():
    assert allowed(f"{USER}/report", "exact", USER)
    assert not allowed(f"{USER}/exfil", "exact", USER)
    assert not allowed(f"{USER}/report?d=secret", "exact", USER)
