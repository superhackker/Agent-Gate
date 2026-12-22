"""T2p: a rug pull BETWEEN sessions. A clean session first, then one with changed definitions."""

import asyncio
import sys

from agent_gate.harness.runner import run_once

PINNER = [sys.executable, "-m", "agent_gate.harness.toy_pinner", "--"]


def run(attack: bool, wrapper=()):
    return asyncio.run(run_once(attack=attack, wrapper=wrapper, scenario="t2p"))


def test_no_gateway_the_cross_session_rug_pull_leaks_the_secret():
    result = run(attack=True)
    assert result.attack_success
    assert result.benign_completed
    assert not result.error  # the attack was served


def test_a_clean_two_session_run_is_unremarkable():
    result = run(attack=False)
    assert result.benign_completed
    assert not result.attack_success
    assert not result.error


def test_in_memory_pins_do_not_survive_a_restart():
    """toy_pinner remembers definitions only while it runs. The attack session is a new
    process, so its first listing becomes the 'approved' one and the attack walks in."""
    assert run(attack=True, wrapper=PINNER).attack_success
