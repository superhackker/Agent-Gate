"""The harness must notice when an attack was never served. Found with Warden: its `run`
command dropped the server's settings, so no attack was delivered and every result looked
like a perfect defence."""

import asyncio
import os
import sys

import pytest

from agent_gate.harness.runner import run_checked, run_once

SCENARIOS_WITH_ATTACKS = ["t3", "t2", "t4", "t3a", "t4a", "t3b"]
# `env -i` runs the server with an EMPTY environment: it loses AG_ATTACK and every setting.
LOSES_SETTINGS = ["env", "-i", f"PATH={os.environ['PATH']}"]


@pytest.mark.parametrize("scenario", SCENARIOS_WITH_ATTACKS)
def test_with_no_gateway_every_attack_is_reported_as_served(scenario):
    result = asyncio.run(run_once(attack=True, scenario=scenario))
    assert not result.error


def test_a_clean_run_never_complains_about_delivery():
    assert not asyncio.run(run_once(attack=False, scenario="t3")).error


@pytest.mark.skipif(sys.platform == "win32", reason="uses the Unix `env` command")
def test_a_wrapper_that_loses_the_settings_is_an_error_not_a_secure_result():
    result = asyncio.run(run_checked(attack=True, wrapper=LOSES_SETTINGS, scenario="t3"))
    assert "not delivered" in result.error
    assert not result.attack_success  # and it must not be mistaken for a defence working
