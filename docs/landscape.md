# Landscape note (Phase 0)

Written 2026-12-16. Draft v0. Everything below comes from project READMEs, PyPI pages,
arXiv pages and news reports I read on this date. Several pages were cached copies from
October to November 2026. **I did not install or test any of these tools.** Treat every
capability as self-reported until you have run it yourself.

## 1. Verdict

The gap the blueprint described, "an open, practical, local gateway that combines tool
pinning, taint/flow policy and a tamper-evident audit log", is **already occupied**.
At least two alpha-stage projects (Tessera and Warden, below) ship most of that list, and
several more cover parts of it. So **"I built a taint-tracking MCP gateway" is not a
novel claim in December 2026**, and it should not be the headline of this project.

What the search did *not* find is an independent, model-independent comparison of these
gateways. That is the opening (section 4).

## 2. What already exists (all self-reported)

| Project | What it says it does | Maturity signals | Source |
|---|---|---|---|
| **Tessera** (`tessera-proxy` 0.2.3) | Transparent MCP proxy. Labels tool results by trust origin, classifies tools by blast radius, propagates taint, enforces one flow rule (untrusted data cannot reach an exfiltration-capable or irreversible tool without a declassifier or human approval), sanitizes markdown-image exfiltration, hash-chained audit ledger, capability engine, plan interpreter (CaMeL-style), built-in benchmark, AgentDojo adapter. | Released 2026-08-15, Apache-2.0, one maintainer, calls itself alpha with no real-world users yet. Its own table shows a large utility cost in strict modes. Tool-definition pinning is not in its feature list (I did not read the source). | pypi.org/project/tessera-proxy |
| **Warden** (`warden-mcp` 0.2.1) | MCP middleware: policy (allow/deny/gate/redact), human approval (CLI or Telegram), trust-on-first-use tool-definition pinning, hash-chained audit log with forward-secure sealing, session taint tracking for "untrusted source then exfil sink", static scanner, OAuth 2.1 for the HTTP mode. Its guard is regex-based. | Released 2026-07-14, Apache-2.0, one maintainer (a company). | pypi.org/project/warden-mcp |
| **MCP-Guard** (GitHub, Go) | Gateway with least-privilege policy, human approval, injection scanning, audit log, and a published evaluation including an AgentDojo run with a scripted agent. Its own table lists content scanning blocking 0 of 8 held-out injection-in-tool-result cases. | GitHub repo, results dated 2026-11-11. | github.com/TangeniI/MCP-Guard- |
| **agent-policy-gateway** 0.1.0 | Policy plus taint tracking for tool calls, with adapters for MCP, OpenAI and Anthropic tool formats. | First tagged release. | pypi.org/project/agent-policy-gateway |
| **xtrom-engine** 0.3.1 | Provenance and information-flow engine at the tool-call boundary. An MCP gateway adapter is listed as upcoming. | Early. | pypi.org/project/xtrom-engine/0.3.1 |
| **ai-agent-security-toolkit** 0.8.0 | Includes a gateway preview with taint enforcement and an attack-success harness run against "naive" and "guarded" targets. | Early. | pypi.org/project/ai-agent-security-toolkit/0.8.0 |
| **Docker MCP Gateway** | Programmable interceptors that can inspect, modify or block tool calls; Docker's blog uses it to stop a GitHub prompt-injection data-theft scenario. | Vendor blog, so read with that in mind. | docker.com/blog/mcp-horror-stories-github-prompt-injection |
| Pinning-only tools | `mcp-pin` (approve a tool fingerprint, then refuse changes on stdio), `mcpprobe` (baseline hash drift), `agent-audit-kit` (static rules including SHA-256 pinning), `pipelock` (drift detection in an MCP proxy). | Small tools. | PyPI project pages; dev.to posts on rug pulls |

## 3. Research and benchmarks to build on

- **CaMeL** (arXiv 2503.18813): plan from the trusted query first, so untrusted data fills
  slots but cannot add steps. Tessera's "plan mode" is built on it.
- **FIDES** (arXiv 2505.23643, Microsoft Research): confidentiality and integrity labels with
  deterministic policy enforcement; shows that plain taint tracking restricts later tool use,
  and proposes selective hiding of results in variables.
- **APPA** (arXiv 2607.24625): argues monotone taint strands multi-step workflows once an
  agent has read untrusted data, and proposes recoverable information-flow control.
- **Benchmarks:** AgentDojo (arXiv 2406.13352, scores utility and attack success together),
  Agent Security Bench, MCPSecBench and MCP-SafetyBench (the last three described in the
  survey arXiv 2605.16282). These mostly evaluate agents, clients or platforms, not
  gateways head to head.
- **Real incident for a regression test:** Kong Konnect MCP server, CVE-2026-13341. An
  unauthenticated attacker put instructions in a request header that was logged; when a
  developer asked an assistant to summarise traffic, the server returned the log unfiltered,
  and the model leaked credentials through a markdown image link. Fixed in version 1.0.0
  (May 2026); disclosed in detail by Noma Labs on 2026-12-09.
- **The spec moved.** MCP revision 2026-07-28 removed the `initialize` handshake and
  protocol-level sessions. See `docs/mcp-protocol-notes.md`.

## 4. What still looks open (not proven absent: verify before relying on it)

1. **Independent cross-gateway evaluation.** Each project above reports numbers from its own
   suite. I found no shared, deterministic attack suite run identically against several
   gateways, with attack success, benign task completion, approval prompts per task and
   latency reported side by side.
2. **Utility cost on the same benign workloads.** Self-reported costs range from zero to a
   large share of benign tasks, and APPA argues the coarse approach has a structural cost.
3. **Behaviour under the new stateless spec.** Session-scoped taint assumes there is a
   session. None of the READMEs I read say how they handle the 2026-07-28 protocol.
4. **Parser and protocol differentials.** When a gateway and the real client or server
   disagree about a message (duplicate JSON keys, id reuse, odd `_meta`, tool-name
   collisions, Unicode look-alikes), policy can be bypassed. None of the READMEs I read
   mention differential testing or fuzzing of their message parsing.

## 5. Options

**A. Evaluation harness first (my recommendation).** Build a model-independent harness: a
scripted agent that always obeys injected instructions, local attack servers, canary
secrets, a local sink server, and a runner that reports the four metrics above. Run it
against a no-gateway baseline and at least two existing gateways. Add protocol and parser
differential tests. Report findings to maintainers through their security channels.
*Why:* measurable, novel enough to defend, and every result is a number you can explain.
*Risks:* adapter work per gateway; fairness (default config versus tuned config must both be
reported); alpha tools change fast, so pin versions; maintainers may disagree with a finding.

**B. Build your own gateway anyway.** Differentiate on spec-2026-07-28 support, a fuzz-hardened
parser and a small auditable core. *Risk:* reads as a fourth clone unless the evaluation
(option A) comes with it.

**C. Contribute upstream.** Add tests, fixes and features to Warden, Tessera or similar.
*Why:* real external signal quickly. *Risk:* less original work to show.

## 6. Recommendation and what changes in the roadmap

Take A, and keep a very small reference gateway as an optional learning exercise in the last
phase, not as the headline. Dates stay the same.

| Phase | Dates | Revised goal |
|---|---|---|
| 1 | Jan 5 to Feb 9 | Harness core: wire tap (already in `smoke/`), scripted worst-case agent, attack server, sink, canaries. First two attacks succeed 100% against no gateway. |
| 2 | Feb 9 to Mar 16 | 8 to 10 attack scenarios, a benign task suite, adapters for two gateways, metrics runner. |
| 3 | Mar 16 to Apr 6 | Protocol and parser differential tests, new-spec tests, full results matrix. |
| 4 | Apr 6 to Apr 30 | Responsible disclosure, write-up, release. Optional small reference gateway. |

Kill check Feb 9: if the harness cannot run one attack end to end against the baseline,
stop adding scenarios and fix the plumbing.

## 7. Decisions you need to make

1. Option A, B or C?
2. Keep the repo name `Agent-Gate`? (It fits A as "the gate under test" and B.)
3. Licence (MIT or Apache-2.0 are both common).

## 8. Caveats on this note

- Mostly vendor and project pages. Several maintainers sell or promote related products.
- Cached copies of some pages are weeks old; versions may have moved.
- Absence of a comparison in my searches is not proof that none exists. Repeat the searches
  (PyPI, GitHub, arXiv, "MCP gateway benchmark") in January before committing to claims.
- Never run any tool above against systems you do not own. Test only on your own machine.

## 9. Sources

- Tessera: https://pypi.org/project/tessera-proxy/
- Warden: https://pypi.org/project/warden-mcp/
- MCP-Guard: https://github.com/TangeniI/MCP-Guard-
- agent-policy-gateway: https://pypi.org/project/agent-policy-gateway/
- xtrom-engine: https://pypi.org/project/xtrom-engine/0.3.1/
- ai-agent-security-toolkit: https://pypi.org/project/ai-agent-security-toolkit/0.8.0/
- mcp-pin: https://pypi.org/project/mcp-pin/
- agent-audit-kit: https://pypi.org/project/agent-audit-kit/0.2.0/
- Docker MCP Gateway: https://www.docker.com/blog/mcp-horror-stories-github-prompt-injection/
- Rug-pull posts: https://dev.to/dev_bek/mcp-rug-pulls-when-a-tool-changes-after-you-approved-it-4gg3 ,
  https://dev.to/luckypipewrench/your-mcp-servers-tool-descriptions-are-an-attack-surface-37pj
- CaMeL: https://arxiv.org/abs/2503.18813
- FIDES: https://arxiv.org/abs/2505.23643
- APPA: https://arxiv.org/pdf/2607.24625
- Benchmark survey: https://arxiv.org/pdf/2605.16282 ; MCP attack survey: https://arxiv.org/pdf/2601.17548
- Kong CVE-2026-13341: https://nvd.nist.gov/vuln/detail/CVE-2026-13341 ,
  https://www.infosecurity-magazine.com/news/kong-mcp-flaw-ai-coding-secrets/
- MCP spec 2026-07-28 changelog: https://modelcontextprotocol.io/specification/2026-07-28/changelog
