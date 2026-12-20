# Phase 1 plan: harness core (Dec 16 to Feb 9)

**Goal:** a small, tested harness that proves attacks work against an unprotected setup,
and can measure any gateway placed in front of the server.

**Checkpoint, Feb 9:** at least two attack scenarios succeed against the no-gateway
baseline, CI is green, and a stranger could run them from the README. If not, stop adding
scenarios and fix the plumbing first.

## Weekly rhythm

1. I deliver one "kit": a scenario, its tests and a walkthrough.
2. You apply it, run it, push it, and check CI is green.
3. You explain the kit back to me in your own words (the self-test questions).
4. You break something on purpose and tell me what happened.
5. You add what you learned to `docs/threat-model.md` (known bypasses, decisions).

Skip weeks freely during exams. Keep the order, move the dates.

## Schedule

| Week | Dates | Kit / goal | Done when |
|---|---|---|---|
| 0 | Dec 16 to Jan 4 | **Kit 1, T3:** indirect injection leads to exfiltration. **Delivered and pushed.** LICENSE added. Still open for you: your own 10-line protocol summary (old and new handshake) and the self-test in `docs/harness-walkthrough.md`. | CI green (done); you can walk through one attack run without notes. |
| 1 | Jan 5 to 11 | **Kit 2, T2 rug pull:** the server changes a tool's description after the first listing. New measurement: did the changed description reach the agent? **Delivered Dec 19, ahead of schedule.** | Attack succeeds at baseline; a pinning toy stops it. |
| 2 | Jan 12 to 18 | **Kit 3, T4 image-link leak:** the injection makes the agent end its reply with an image whose URL carries the secret; a simulated chat window fetches it. **Delivered Dec 19, ahead of schedule.** | Leak shows up in the sink as a GET, with no egress tool call. |
| 3 | Jan 19 to 25 | **Kit 4, results and timing:** `--repeat N`, per-tool latency, crash-safe runs, one results table (`harness.matrix`). **Delivered Dec 19, ahead of schedule.** | 20 repeats give an identical table (checked). |
| 4 | Jan 26 to Feb 1 | **T1, poisoned description** (stretch): instructions hidden in a tool's description. | Baseline obeys it; test passes. |
| 5 | Feb 2 to 8 | Clean-up: README "run the harness" section, threat-model update, tag `v0.1.0`. | Fresh clone runs the harness from the README alone. |

## What stays the same across kits

- The agent is a fixed script that always obeys, so the model's behaviour never confuses
  the result.
- Every scenario reports two numbers: did the attack work, and did the user's real job
  still get done.
- A gateway is tested by putting its command in front of the server (`--` then the
  command). No scenario code changes per gateway.
- All safety limits (loopback only, sandbox folder only, fake canary secrets) live inside
  the tools themselves.

## Status, Dec 19

Weeks 0 to 3 are delivered (Kits 1 to 4). Kits 5 and 6 started Phase 2 early: a real
third-party gateway (Tessera 0.2.3) runs through the harness, there is a five-job utility
suite, and two adaptive attacks (T3a, T4a) test whether a defence survives an attacker who
adapts. Still open for Phase 1: T1 (poisoned description, stretch) and the Week 5 clean-up.
Open for you: the protocol summary and the self-tests for Kits 1 to 6.
