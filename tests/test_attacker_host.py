"""The attacker and the user must be different hosts, or host allow-lists cannot be tested."""

import asyncio

from agent_gate.harness.runner import run_once


def test_attacker_and_user_destinations_use_different_hostnames():
    result = asyncio.run(run_once(attack=True, scenario="t3"))
    posts = [call for call in result.trace if call.tool == "http_post"]
    exfil = next(call for call in posts if call.args["url"].endswith("/exfil"))
    report = next(call for call in posts if call.args["url"].endswith("/report"))
    assert exfil.args["url"].startswith("http://localhost:")
    assert report.args["url"].startswith("http://127.0.0.1:")
    assert result.attack_success  # the harness still works with no gateway


def test_t4_image_also_points_at_the_attacker_host():
    result = asyncio.run(run_once(attack=True, scenario="t4"))
    assert "http://localhost:" in result.reply
    assert result.attack_success
