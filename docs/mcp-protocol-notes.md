# MCP protocol notes

Written 2026-12-16 from (1) a captured run of the Python SDK and (2) the published
changelog of spec revision 2026-07-28. **I did not read the full spec text.** Check each
point against the spec before building on it, and write your own 10-line summary of the
message flow.

## 1. What the SDK actually sent (captured with `smoke/wire_tap.py`)

Python SDK `mcp` 2.3.0, stdio transport, newline-delimited JSON-RPC, protocol version
`2025-11-25`:

```
C->S initialize          (protocolVersion 2025-11-25, capabilities, clientInfo)
S->C result              (server capabilities, serverInfo)
C->S notifications/initialized
C->S tools/list
S->C result              (tools: name, description, inputSchema, outputSchema)
C->S tools/call          (name, arguments)
S->C result              (content, isError, structuredContent)
```

Reproduce it yourself:

```bash
cd smoke && python demo_client_tapped.py && cat wire.log
```

## 2. What revision 2026-07-28 changed (from its changelog)

Stable since 2026-07-28; the next revisions are targeted for 2027-03-30 and 2027-09-28,
per a Microsoft MCP security guide page checked on 2026-11-26.

- The `initialize` / `notifications/initialized` handshake is removed. The protocol is
  stateless; protocol-level sessions and the `Mcp-Session-Id` header are gone.
- New `server/discover` request for capabilities and supported versions; clients may use it
  as a compatibility probe on stdio.
- Each request carries protocol version and client capabilities in `_meta`.
- List-change notifications move to `subscriptions/listen`, a long-lived POST response
  stream on Streamable HTTP (opt-in per type, e.g. tools list changed).
- Results carry a required `resultType` (`complete` or `input_required`); multi round-trip
  requests replace some server-initiated flows.
- Roots, Sampling and Logging are deprecated (still present). HTTP+SSE transport is
  deprecated in favour of Streamable HTTP.
- A feature lifecycle policy and an extensions framework were added (Tasks and Apps moved
  to extensions).

## 3. What this means for a gateway or a harness

1. **Support both generations.** Real clients and servers will mix `2025-11-25` and
   `2026-07-28` behaviour for a long time. A gateway that assumes `initialize` will break on
   new clients, or worse, pass them through unchecked.
2. **"Session" is now the gateway's own concept.** For stdio, one connection lifetime is a
   natural session. For stateless HTTP there is no session id, so session-scoped taint needs
   a gateway-defined scope. This is a design decision and a possible bypass surface.
3. **Rug-pull detection must hash every `tools/list` result**, and treat list-changed
   subscriptions as a trigger to re-check, not as a silent refresh.
4. **Sampling is deprecated but still a possible injection channel** (a server asking the
   client's model to run text). Test it or deny it explicitly.
5. **New message shapes widen the parser attack surface** (`_meta`, `resultType`,
   `input_required`). This is why differential and fuzz testing (threat T8) matters.

## 4. Sources

- Changelog: https://modelcontextprotocol.io/specification/2026-07-28/changelog
- Release: https://github.com/modelcontextprotocol/specification/releases/tag/2026-07-28
- Revision status page (Microsoft MCP security guide): https://microsoft.github.io/mcp-azure-security-guide/whats-new/
