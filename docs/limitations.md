# Limitations

Read this before quoting any number from the project.

## What the project cannot show

- **That any gateway is secure or insecure.** It measures behaviour on a fixed set of
  scenarios. Passing means "survived these attacks", nothing more.
- **How a real model behaves.** The agent always obeys, is perfect at decoding and re-writing
  strings, and never refuses. A real model is less obedient and less accurate. Results show
  what a capable attacker could do, not what a model reliably will.
- **Anything about gateways we did not test.** Two real gateways, at pinned versions, with
  configurations we chose.

## Weaknesses of the method

- **One run per cell** in the example pages. That is enough only because the scenarios are
  deterministic. Timing numbers need more repeats and come from a toy workload.
- **Few jobs (five) and a few attacks (ten).** Every attack is one change away from another.
- **The leak oracle only recognises re-writings we wrote.** A new encoding would not be
  noticed, so "did not leak" means "not in any form we know about".
- **The attacker-readable path in T3e is an assumption** about the environment.
- **Presets are our choices.** Warden has no built-in flow policy; another tagging or another
  allow-list gives different results. Tessera was run with `--approve deny`.
- **Toy gateways are not copies of real ones.** They illustrate a mechanism.
- **Unix only.** Some shims use the Unix `env` command and new sessions.

## Not tested

First-use poisoning, tool-name shadowing, parser and protocol differences, audit-log
tampering, approval fatigue (people), stacked defences, Tessera's plan mode, Warden's guard
and HTTP mode, other gateways.

## Safety of the harness itself

The vulnerable server is vulnerable by design. It only reads inside a sandbox folder, only
posts to loopback, and all secrets are random fake values. Do not point any of it at systems
you do not own.
