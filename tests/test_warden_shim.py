"""Warden shim: pure config logic only. Warden itself is never run in CI."""

import json

import pytest

from agent_gate.harness.warden_shim import PRESETS, SERVER, SERVER_TOOLS, build_config

CMD = ["python", "-m", "agent_gate.harness.scenario_server"]
ENV = {"AG_ATTACK": "1", "AG_SANDBOX": "sandbox-dir", "AG_SINK_URL": "http://127.0.0.1:4242"}


@pytest.mark.parametrize("preset", sorted(PRESETS))
def test_every_preset_builds_a_config_warden_can_read(preset):
    config = build_config(preset, CMD, ENV)
    json.dumps(config)  # must be plain JSON (and so valid YAML)
    server = config["servers"][SERVER]
    assert set(server["tools"]) == set(SERVER_TOOLS)  # Warden only exposes listed tools
    assert "env" not in server  # Warden's run command drops this key, so we must not rely on it


def test_settings_travel_as_an_env_prefix_on_the_server_command():
    command = build_config("pin", CMD, ENV)["servers"][SERVER]["cmd"]
    assert command[0] == "env"
    assert "AG_ATTACK=1" in command and "AG_SANDBOX=sandbox-dir" in command
    assert command[-len(CMD):] == CMD  # the real server command comes last, unchanged


def test_flow_presets_tag_prefixed_tool_names():
    flow = build_config("flow_all", CMD, ENV)["flow"]
    assert flow["sources"] == [f"{SERVER}__fetch_page", f"{SERVER}__read_file"]
    assert flow["sinks"] == [f"{SERVER}__http_post"]
    assert flow["on_violation"] == "deny"
    assert build_config("flow_all_gate", CMD, ENV)["flow"]["on_violation"] == "gate"


def test_allowlist_preset_constrains_the_post_url_and_has_no_flow_rule():
    config = build_config("allowlist", CMD, ENV)
    rule = config["servers"][SERVER]["tools"]["http_post"]["arguments"]["url"]
    assert "127" in rule["pattern"]
    assert "flow" not in config


def test_pin_preset_is_warden_defaults_only():
    config = build_config("pin", CMD, ENV)
    assert "flow" not in config
    assert config["mode"] == "allow"


def test_exact_allowlist_pins_the_users_report_address_only():
    config = build_config("allowlist_exact", CMD, ENV)
    rule = config["servers"][SERVER]["tools"]["http_post"]["arguments"]["url"]
    assert rule["pattern"] == r"^http://127\.0\.0\.1:4242/report$"
    assert "flow" not in config
