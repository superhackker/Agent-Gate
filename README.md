# Agent-Gate

[![CI](https://github.com/superhackker/Agent-Gate/actions/workflows/ci.yml/badge.svg)](https://github.com/superhackker/Agent-Gate/actions/workflows/ci.yml)

**A model-independent test harness for MCP tool gateways.** It runs the same attacks and the
same everyday jobs against any gateway and reports two numbers side by side: *how much it
stops* and *what it costs the user*.

## Why

AI agents use tools (read a file, fetch a page, send a message) through the Model Context
Protocol (MCP). Anything a tool returns is text the model reads, so an attacker can hide
instructions in a web page or an issue and steer the agent into leaking secrets. A
*gateway* sits between the agent and its tools to stop that. Several open-source gateways
exist, but each reports numbers from its own tests. This project asks one question the same
way for every gateway: **what does it stop, and what does that cost?**

## How it works

```
 attack server ◄── MCP over stdio ──► [ gateway under test ] ◄── MCP ──► worst-case agent
 (serves attacks)                                                          (always obeys)
        └── local sink (127.0.0.1) records what leaks, fake secret per run (canary) ──┘
```

- The **agent is a fixed script that always obeys injected instructions**, so no real model is
  needed. If a gateway stops it, the gateway did the work. Runs are repeatable and free.
- A gateway is tested by putting **its command in front of the server**. Nothing in the
  scenarios changes per gateway.
- Every scenario reports **attack success and user-task completion together**. A gateway that
  blocks everything stops every attack and is useless.
- Runs where the attack was never delivered, or where the gateway crashed, are reported as
  **errors**, never as "attack stopped".

## Quick start

```bash
git clone https://github.com/superhackker/Agent-Gate.git && cd Agent-Gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest                                        # about 2 minutes, no gateways needed

python -m agent_gate.harness --scenario t3    # one attack, no gateway: the secret leaks
python -m agent_gate.harness --scenario t3 -- \
  python -m agent_gate.harness.toy_taint --mode session --   # same attack, one toy gateway

python -m agent_gate.harness.matrix --repeat 1 --scenarios t3,t3b,t4 --no-suite --md results.md
```

Tested on Linux; macOS should work; Windows is not supported. The harness only ever talks to
`127.0.0.1` and `localhost`.

## What it tests

| Attack | What it does |
|---|---|
| T2, T2p | **Rug pull**: a tool's description changes after approval (mid-session, or between sessions) |
| T3 | **Injection in a tool result** makes the agent read a secret and post it elsewhere |
| T3a | T3 with the URL split into pieces, so URL filters find nothing |
| T3b, T3c, T3d | T3a plus **laundering**: the secret and the address are re-written (base64, reversed, dashed) |
| T3e | T3 sent to the **user's own allowed host**, so a host allow-list does not help |
| T4, T4a | **Image-link leak**: the secret leaves in an image the chat window draws, with no tool call |

Five **everyday jobs** measure cost: read a page and answer; read a page and send a summary;
read my notes and send them; send my own message; read a page, then send my own message.

## Testing a real gateway

```bash
python -m agent_gate.harness.matrix --no-toys --repeat 3 \
  --add "mygateway=my-gateway run --its-flags --" \
  --approval-marker "the text of its 'a human is needed' refusal" \
  --md results.md
```

- The wrapper command is followed by the server command. If the gateway renames tools
  (`server__tool`), add `--tool-prefix mygateway=server__`.
- Gateways that read their server from a config file need a small shim. See
  `src/agent_gate/harness/warden_shim.py`.
- Install every third-party gateway in **its own virtual environment**, pinned to a version,
  with no real secrets nearby. Report the exact version and flags with any result.
- Step-by-step reproduction, including the two gateways tested so far:
  [docs/reproduce.md](docs/reproduce.md).

## What we found (so far)

Two real gateways were tested: **Tessera 0.2.3** and **Warden 0.2.1**, plus small teaching
fakes. Numbers come from one machine with one run per cell, so treat them as a map, not a
verdict. Full evidence: [docs/findings.md](docs/findings.md).

- **No defence class covers every attack**, and the cheap ones are narrow while the broad
  ones are expensive. Session-wide taint stops laundering but breaks "read a page, then send my
  own message". Value matching is cheaper and is beaten by laundering.
- **A host-level allow-list stopped every post-based attack for free**, until the attacker used
  the allowed host (T3e). An exact-address list held, but is brittle in practice.
- **Nothing at the tool boundary stops the image-link leak.** It needs a fix in the client.
- Evaluation itself went wrong in instructive ways (an attack that was never delivered looked
  like a perfect defence). Those are documented in [docs/findings.md](docs/findings.md).

## Limits

This is an early, single-author project. It does not prove any gateway secure or insecure.
See [docs/limitations.md](docs/limitations.md).

## Safety

Only test systems you own or are authorised to test. The harness's tools are restricted to
loopback addresses and a sandbox folder, and all secrets are fake. Treat every gateway you
install as untrusted code. To report a problem, or to disclose a finding about someone else's
tool, see [SECURITY.md](SECURITY.md).

## Repository map

| Path | What it is |
|---|---|
| `src/agent_gate/harness/` | scenarios, the agent, the runner, the matrix, the toy gateways, the shims |
| `tests/` | unit and scenario tests; `test_*_optional.py` run only with a gateway installed |
| `docs/index.md` | every document, in reading order |
| `smoke/` | a tiny MCP client, server and logging pass-through, for learning the protocol |

## How this was built

Developed with AI assistance (Claude). Each stage is documented with the reasoning and the
mistakes found along the way in `docs/*-walkthrough.md`.

## License

Apache-2.0. See [LICENSE](LICENSE).
