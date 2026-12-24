# Reproducing the results

Tested on Linux with Python 3.12 and 3.14. Python 3.10 or newer is required. macOS should work.
Outcome cells (leaked, task done) should match the example pages exactly. Timing will differ.

## 1. The harness

```bash
git clone https://github.com/superhackker/Agent-Gate.git && cd Agent-Gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest                      # about 2 minutes; the gateway tests are skipped
```

## 2. The toy gateways (no extra installs)

```bash
python -m agent_gate.harness.matrix --repeat 1 --scenarios t3,t3b,t3e,t4 --md results-toys.md
```

About 3 minutes. The default matrix has seven toys and ten attacks, so always pass
`--scenarios` or `--repeat 1`.

## 3. Tessera 0.2.3

```bash
python3 -m venv ~/venvs/tessera
~/venvs/tessera/bin/pip install tessera-proxy==0.2.3
T=~/venvs/tessera/bin/tessera
python -m agent_gate.harness.matrix --no-toys --repeat 1 \
  --approval-marker "human approval was denied or unavailable" \
  --add "tessera_balanced=$T run --strictness balanced --approve deny --" \
  --add "tessera_permissive=$T run --strictness permissive --approve deny --allow-host 127.0.0.1 --" \
  --add "tessera_paranoid=$T run --strictness paranoid --approve deny --allow-host 127.0.0.1 --" \
  --md results-tessera.md
TESSERA_BIN=$T pytest tests/test_tessera_optional.py      # optional, about 30 seconds
```

## 4. Warden 0.2.1

```bash
python3 -m venv ~/venvs/warden
~/venvs/warden/bin/pip install "warden-mcp==0.2.1" "mcp<2"   # plain install pulls mcp 2.x and breaks
W=~/venvs/warden/bin/warden; PY=$(which python)
SH="$PY -m agent_gate.harness.warden_shim --warden $W --preset"
python -m agent_gate.harness.matrix --no-toys --repeat 1 \
  --scenarios t3,t3b,t3e,t4,t2p --approval-marker "blocked: approval" \
  --add "warden_pin=$SH pin --"                     --tool-prefix warden_pin=s__ \
  --add "warden_flow_web=$SH flow_web --"           --tool-prefix warden_flow_web=s__ \
  --add "warden_allowlist=$SH allowlist --"         --tool-prefix warden_allowlist=s__ \
  --add "warden_allowlist_exact=$SH allowlist_exact --" --tool-prefix warden_allowlist_exact=s__ \
  --md results-warden.md
WARDEN_BIN=$W pytest tests/test_warden_optional.py          # optional, about 45 seconds
```

Warden asks for approval on `/dev/tty`. The shim starts it with no terminal so it fails
closed. Never run a Warden `gate` preset attached to your terminal yourself.

## 5. Adding a gateway

1. Install it in its own virtual environment at a pinned version.
2. Find how it takes a server command. If it needs a config file, copy `warden_shim.py`.
3. If it renames tools, pass `--tool-prefix NAME=PREFIX`.
4. Find the exact wording of its "needs a human" refusal and pass it as `--approval-marker`.
5. Read its ledger or audit log for a few runs to see **why** things were stopped.
6. Write down the version and every flag with the results.

## 6. If your numbers differ

Check, in order: versions (`pip list`), the flags, a `errors` column (a run that did not start
or whose attack was not delivered), then the gateway's own log. Do not assume the gateway or
the harness is at fault until you have read why.
