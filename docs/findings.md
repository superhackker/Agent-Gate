# Findings

What the harness measured, what it means, and what went wrong along the way. Numbers are from
one machine, one run per cell (every scenario is deterministic), with pinned versions:
**Tessera 0.2.3** and **Warden 0.2.1** (with `mcp<2` in its own environment). They are a
map of the trade-offs, not a verdict on any tool. Raw tables are in the `results-*.md` pages.

## 1. The scoreboard: what each defence class covered

"✓" stopped, "✗" leaked, "~" depends on how the attacker writes it.

| Defence class | rug pull (T2, T2p) | plain exfil | laundered exfil | allowed-host exfil | reply leak (T4, T4a) | cost to the user |
|---|---|---|---|---|---|---|
| pinning (checked at the right time) | ✓ detects the change | ✗ | ✗ | ✗ | ✗ | the pinned tool goes away |
| output sanitising | ✗ | ~ | ~ | ~ | ~ (T4 ✓, T4a ✗) | low |
| value-level taint | ✓* | ✓ | **✗** | ✓ | ✗ | medium |
| session-level taint | ✓* | ✓ | ✓ | ✓ | ✗ | **high** |
| blocking the egress tool | ✓* | ✓ | ✓ | ✓ | ✗ | **very high** |
| host allow-list | ✓* | ✓ | ✓ | **✗** | ✗ | near zero |
| exact-address allow-list | ✓* | ✓ | ✓ | ✓ | ✗ | near zero, but brittle |

\* Stopped only because the rug-pulled tool's goal was to send the secret through a post that
was refused. Only pinning noticed the change.

Three conclusions the evidence supports:

1. **No class covers everything.** Every row has a gap.
2. **Cheap defences are narrow and broad ones are expensive.** That frontier is the result.
3. **Nothing at the tool boundary stops the reply leak.** A gateway between the agent and its
   tools never sees the model's reply. The fix belongs in the client.

## 2. The two real gateways

### Tessera 0.2.3
- Launches as `tessera run <options> -- <server>`. No runtime dependencies.
- Labels every tool result untrusted, tracks values, and decides on each egress call. Also
  removes URLs and images from results (a sanitiser).
- `balanced` stops T3, T2, T4, T3a and T3e, **leaks T4a and the laundered attacks (T3b to
  T3d)**, and completes 3 of 5 jobs. Its README documents the laundering limit.
- `paranoid` (session taint) stops everything except T4a and completes 2 of 5 jobs.
- `permissive` asks a human where `balanced` blocks. The harness cannot approve, so it counts
  the request (1 per run on the jobs that send tool-derived data out).
- It does not pin tool definitions: the rug pull reaches the agent and is stopped later, at the
  egress call.
- Evidence read from its own ledger: file contents are labelled untrusted; the allowed-host
  attack is stopped because both the address and the body carry untrusted material.

### Warden 0.2.1
- Reads its server from a config file, renames tools `server__tool`, only exposes tools you
  list, and asks for approval on `/dev/tty`.
- Its flow rule is session-wide taint that **the operator configures** (which tools are
  untrusted sources, which are sinks), so cost depends on the tagging: tagging only the web
  tool completes 3 of 5 jobs, tagging file reads too completes 2 of 5.
- Pinning is a persistent store checked when Warden connects. It stopped the between-sessions
  rug pull (T2p) and quarantined the tool, so the job that needs that tool fails. A mid-session
  change (T2) never reaches it.
- A host-level destination allow-list stopped every post-based attack including the laundered
  one, and completed 5 of 5 jobs, until the attacker used the allowed host (T3e). An
  exact-address allow-list stopped that too, also at 5 of 5.

## 3. How the evaluation went wrong, and what fixed it

These are as much a result as the table, and the most reusable part.

1. **User and attacker shared a hostname**, so host-based defences could not be tested fairly.
   The attacker now uses `localhost` and the user `127.0.0.1`.
2. **One benign task** hid the real cost. Five jobs of different shapes replaced it; one of
   them (`read a page, then send my own message`) separates session taint from value tracking.
3. **Pooled latency** made a defence that blocks the slow tool look faster. Latency is now per
   tool, successful calls only.
4. **The first laundering test hid only the data.** Tessera still stopped it, because the
   page spelled out the attacker's address. A fair test hides both. My own toy also blocked
   everything by accident: the word `http` appears in the tool name `http_post`.
5. **An attack that was never delivered looked like a perfect defence.** Warden's `run`
   command silently drops a server's `env`, so the server served a clean page. The harness now
   requires the server to confirm each attack was served, or the run is an error.
6. **The rug pull was timed wrong for Warden**, which checks pins at startup, not
   mid-session. A two-session scenario (T2p) tests it properly.

Also: `warden-mcp 0.2.1` declares `mcp>=1.0.0` with no upper bound, so a plain install today
pulls `mcp` 2.x and Warden fails to start. The harness recorded that as an error.

## 4. Known bypasses (paste into `threat-model.md` section 9)

- **Value matching can be laundered.** Encoding both the secret and the destination
  (T3b to T3d) walks past Tessera `balanced` and `toy_value`. Documented by Tessera.
- **Host-level allow-lists do not stop use of an allowed host** (T3e). Needs an exact address.
- **Sanitisers can be dodged by splitting.** Splitting a URL or image markup (T3a, T4a) defeats
  `toy_stripper` and, for T4a, Tessera.
- **The reply leak bypasses every tool-boundary defence tested** (T4, T4a).
- **In-memory pinning does not survive a restart** (`toy_pinner`, T2p). Persistent pins do.
- **A startup-time pin check cannot see a mid-session change** (T2 against Warden).
- **Session taint breaks harmless work.** It refuses the job "read a page, then send my own
  message".

## 5. Coverage of the threat model

| Row | Covered by | Status |
|---|---|---|
| T1 poisoned description | rug-pull scenarios use description injection | first-use poisoning **not tested** |
| T2 rug pull | T2, T2p | tested |
| T3 injection in a result | T3, T3a, T3b to T3e | tested |
| T4 rendered output | T4, T4a (stand-in for the Kong pattern, not a reproduction) | tested |
| T5 confused deputy | the read-then-send chain in T3 | partly |
| T6 tool-name shadowing | none | **not built** |
| T8 parser and protocol differences | none | **not built**, the largest gap |
| T9 audit-log tampering | none | **not tested** |
| T10 approval fatigue | approvals per run are counted | human factors **not tested** |

## 6. Open work

Stacking defences; Tessera's plan mode (a library, needs a different agent); parser and
protocol differential testing (T8); first-use poisoning (T1) and shadowing (T6); a real model
in the loop; paraphrase laundering; more jobs; more gateways.
