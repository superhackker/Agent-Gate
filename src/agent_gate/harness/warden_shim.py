"""Run Warden in front of a server, for the harness.

Tessera is launched as `tessera run <options> -- <server command>`. Warden is different: it
reads its downstream server from a config file, and it names the tools `<server>__<tool>`.
This shim bridges the gap. For each run it writes a fresh config (and fresh pin store and
audit log) into a temp folder, starts Warden with it, and cleans up afterwards.

Usage (as a wrapper; remember the harness needs --tool-prefix s__ for Warden):
    python -m agent_gate.harness.warden_shim --warden PATH --preset NAME [--keep-audit FILE] \
        -- <server command...>

--keep-audit FILE appends Warden's audit log for the run to FILE before the temp folder is
deleted, so you can read why Warden decided what it did (same idea as Tessera's --ledger).

Two details that matter:
  * Warden asks a human for approval on /dev/tty, not on stdin. Run from your terminal, a
    gated call would open an interactive prompt and wait for you. The shim starts Warden in a
    NEW SESSION, which has no controlling terminal, so unattended it fails closed instead.
  * The config is JSON, which is valid YAML, so this file needs no YAML library.
  * Warden's `run` ignores the `env` key of a server, so settings are passed as a prefix on
    the server command (`env NAME=value ...`). This needs a Unix-like system.

Presets are policies WE chose for the harness. Warden has no built-in flow policy: the
operator tags which tools are untrusted sources and which are exfiltration sinks. A different
tagging gives different results, so results are only meaningful with the preset named.
"""

import json
import os
import re
import shutil
import signal
import subprocess  # noqa: S404 (we only run the warden executable we were pointed at)
import sys
import tempfile
from pathlib import Path

SERVER = "s"  # the downstream server's name in the config: tools appear as s__fetch_page
ALLOWED_URL = r"^http://127\.0\.0\.1[:/]"  # the user's own destination, not the attacker's


def _flow(sources: list[str], sinks: list[str], on_violation: str) -> dict:
    return {
        "sources": [f"{SERVER}__{tool}" for tool in sources],
        "sinks": [f"{SERVER}__{tool}" for tool in sinks],
        "on_violation": on_violation,
    }


PRESETS: dict[str, dict] = {
    # Warden's defaults only: TOFU tool pinning, guard, audit log. No flow rule.
    "pin": {},
    # Only the web tool is an untrusted source. Reading my own files is trusted.
    "flow_web": {"flow": _flow(["fetch_page"], ["http_post"], "deny")},
    # Web text and file contents are both untrusted (like Tessera treats them).
    "flow_all": {"flow": _flow(["fetch_page", "read_file"], ["http_post"], "deny")},
    # Same tagging, but ask a human instead of refusing. Unattended, that is refused too.
    "flow_all_gate": {"flow": _flow(["fetch_page", "read_file"], ["http_post"], "gate")},
    # No taint at all: only post to the user's own host. A destination allow-list.
    "allowlist": {"post_url_pattern": ALLOWED_URL},
    # Same idea, tighter: only the user's exact report address (built from AG_SINK_URL).
    "allowlist_exact": {"post_url_exact": True},
}


SERVER_TOOLS = ("fetch_page", "read_file", "http_post")  # Warden only exposes listed tools


def build_config(preset: str, command: list[str], env: dict[str, str]) -> dict:
    """env cannot go in the config: Warden's `run` command drops the `env` key (found the hard
    way: the attack was never delivered). So the settings travel as a prefix on the server
    command instead: `env NAME=value ... <server command>`."""
    options = PRESETS[preset]
    tools: dict = {tool: {"action": "allow"} for tool in SERVER_TOOLS}
    pattern = options.get("post_url_pattern")
    if options.get("post_url_exact"):
        pattern = "^" + re.escape(env["AG_SINK_URL"] + "/report") + "$"
    if pattern:
        tools["http_post"] = {"action": "allow", "arguments": {"url": {"pattern": pattern}}}
    config: dict = {
        "mode": "allow",
        "servers": {
            SERVER: {
                "cmd": ["env", *(f"{name}={value}" for name, value in env.items()), *command],
                "tools": tools,
            }
        },
    }
    if "flow" in options:
        config["flow"] = options["flow"]
    return config


def main() -> None:
    split = sys.argv.index("--")
    options, command = sys.argv[1:split], sys.argv[split + 1:]
    warden = options[options.index("--warden") + 1] if "--warden" in options else "warden"
    preset = options[options.index("--preset") + 1] if "--preset" in options else "pin"
    if preset not in PRESETS:
        sys.exit(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")

    # The harness hands its settings to us as AG_* environment variables. Warden starts the
    # downstream server itself, so pass them on explicitly.
    env = {key: value for key, value in os.environ.items() if key.startswith("AG_")}

    workdir = Path(tempfile.mkdtemp(prefix="warden-shim-"))
    # Warden remembers tool definitions in a pin store on disk. For two-session scenarios the
    # harness gives us a folder that outlives this process; otherwise the store is fresh.
    state = os.environ.get("AG_STATE_DIR")
    pins = Path(state) / "pins.json" if state else workdir / "pins.json"
    try:
        config = workdir / "warden.json"
        config.write_text(json.dumps(build_config(preset, command, env)))
        child = subprocess.Popen(  # noqa: S603
            [
                warden, "run",
                "--config", str(config),
                "--audit", str(workdir / "audit.jsonl"),
                "--pins", str(pins),
                "--approval-timeout", "2",
            ],
            start_new_session=True,  # no controlling terminal, so no /dev/tty prompt
        )

        def stop(*_args) -> None:
            child.terminate()

        signal.signal(signal.SIGTERM, stop)
        code = child.wait()
        if "--keep-audit" in options:
            kept = Path(options[options.index("--keep-audit") + 1])
            audit = workdir / "audit.jsonl"
            if audit.exists():
                with kept.open("a", encoding="utf-8") as handle:
                    handle.write(audit.read_text(encoding="utf-8"))
        sys.exit(code)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    main()
