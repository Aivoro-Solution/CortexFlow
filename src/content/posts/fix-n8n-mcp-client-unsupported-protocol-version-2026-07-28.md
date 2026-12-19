---
title: "Fix n8n MCP Client 'Could not load list': Unsupported Protocol Version 2026-07-28"
description: "n8n's MCP Client fails with 'Could not load list' against servers that only speak MCP 2026-07-28. Here is the -32022 cause and three working fixes."
date: 2026-12-18
category: automation
tags: ["n8n", "error-fix", "mcp", "ai-agent"]
draft: false
featured: false
image: "/og/fix-n8n-mcp-client-unsupported-protocol-version-2026-07-28.webp"
---

You add an **MCP Client** node, paste a server URL that works fine in other clients, and n8n answers with "Could not load list" instead of the tool list. The server is not down and your URL is not wrong. The server only speaks MCP protocol version **2026-07-28**, and n8n's MCP client still opens every connection with the older **2025-11-25** handshake, which a modern-only server rejects outright. This was reported on December 14, 2026 in [GitHub issue #47593](https://github.com/n8n-io/n8n/issues/47593) on n8n 3.5.8. By the end of this post you will know how to confirm the mismatch in your logs and get the same server's tools into your workflow today, three different ways.

Quick definitions: **MCP** (Model Context Protocol) is the open standard that lets AI clients call tools exposed by a server. A **protocol version** is the revision of that standard both sides agree to speak; MCP versions are dated, so 2025-11-25 and 2026-07-28 are two revisions of the spec. A **modern** implementation speaks 2026-07-28, a **legacy** one speaks 2025-11-25 or earlier, and a **dual-era** one handles both.

## The symptom: "Could not load list" with a healthy server

The failure shape in issue #47593 is exact:

1. Create a workflow and add an **MCP Client** node (or attach an MCP Client tool to an AI Agent).
2. Point it at a server that only supports protocol version 2026-07-28.
3. n8n shows **"Could not load list"** where the tools should appear.

The editor message tells you nothing, but the instance log tells you everything:

```text
Could not connect to your MCP server
Streamable HTTP error: Error POSTing to endpoint: {"jsonrpc":"2.0","error":{"code":-32022,"message":"Unsupported protocol version: 2025-11-25","data":{"supported":["2026-07-28"],"requested":"2025-11-25"}},"id":0}
```

Read that error literally. The server received a request declaring version 2025-11-25, answered with JSON-RPC error **-32022** (UnsupportedProtocolVersion), and listed the only version it accepts: 2026-07-28. This is not an auth failure, a timeout, or a bad URL. The connection died at the version check, before any tool was listed.

## Root cause: n8n's bundled MCP SDK predates the new revision

Two facts combine to produce this:

1. **The 2026-07-28 revision removed the handshake.** Under 2025-11-25, a client opens with an `initialize` request carrying its protocol version, the server replies with its capabilities, and the client confirms with `notifications/initialized` — a session is born. The 2026-07-28 revision deletes all of that: the protocol is stateless, every request carries its version and client capabilities in `_meta`, Streamable HTTP requests add `MCP-Protocol-Version` and `Mcp-Method` headers (plus `Mcp-Name` on `tools/call`, `resources/read` and `prompts/get`), and a new `server/discover` method advertises supported versions. A modern-only server has no `initialize` handler to answer — it can only reject the old opening move with -32022.

2. **n8n ships the v1 MCP SDK.** As of the report, n8n bundles `@modelcontextprotocol/sdk` **1.32.0**, the v1 line, which speaks 2025-11-25 and earlier. Support for 2026-07-28 lives in the SDK v2 packages (`@modelcontextprotocol/client` and `@modelcontextprotocol/server`, 2.4.0 as of October 23, 2026). An earlier n8n pull request to upgrade the SDK was closed so the change could be split into smaller pieces, and as of December 18, 2026 issue #47593 is open with no fixed release named.

So there is no n8n setting that fixes this — the client library itself cannot form a 2026-07-28 request. What you can do is route around it. The three paths below are ordered from least to most work.

![Fig 1 — The version gate: the client press stamps a 2025-11-25 card, the modern-only gate rejects it with -32022, and the lit 2026-07-28 card — version carried on every request — passes straight through.](/figures/fix-n8n-mcp-client-unsupported-protocol-version-2026-07-28-version-gate.svg)

*Fig 1 — The version gate. Notice the rejected card: n8n's client still presents the 2025-11-25 handshake card, and a modern-only server returns it stamped -32022. The lit card passes because the 2026-07-28 revision carries the version on every request instead of negotiating a session.*

## Step 1 - Confirm the -32022 signature before changing anything

Do not guess. Confirm you have this bug and not a transport or auth problem:

1. Reproduce the failure once (open the MCP Client node and let it try to load the list).
2. Read the instance log around that timestamp. Self-hosted Docker:

```bash
docker logs <your-n8n-container> --since 5m 2>&1 | grep -i "protocol version"
```

You should see `Unsupported protocol version: 2025-11-25` with `"supported":["2026-07-28"]`. If instead you see 401/403, a connection refusal, or a TLS error, stop here — that is a different bug, and the fixes below will not help. If Claude.ai specifically refuses to register with your self-hosted n8n's MCP server, that is the OAuth discovery problem covered in [Fix n8n MCP OAuth 'Couldn't Register With n8n's Sign-in Service' Error](/blog/fix-n8n-mcp-oauth-register-claude-ai/). And if the tool list loads fine but an edit through n8n's own MCP server reports success without changing anything, that is a different silent failure again — [setNodeParameter silently ignoring nested-path edits](/blog/fix-n8n-mcp-set-node-parameter-nested-path/).

You can also probe the server directly. A modern server answers `server/discover` when the request declares the new version:

```bash
curl -s -X POST <your-mcp-server-url> \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2026-07-28' \
  -H 'Mcp-Method: server/discover' \
  -d '{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{},"io.modelcontextprotocol/clientInfo":{"name":"curl-probe","version":"1.0"}}}}'
```

A healthy modern server returns its supported versions, capabilities and identity. That response is your proof the server is fine — and it is also the exact request shape Step 3 builds on.

## Step 2 - Use a dual-era endpoint if the provider offers one

The cheapest fix is not touching n8n at all. Many providers run **dual-era** servers: one endpoint that accepts the legacy `initialize` handshake from old clients and modern per-request calls from new ones. If your provider documents a legacy-compatible endpoint, a compatibility path, or a setting to enable the 2025-11-25 handshake, point the MCP Client node at that instead. The tool list loads immediately, because n8n's handshake is exactly what a dual-era server still accepts.

If you run the server yourself, the same logic applies in reverse: a server built on the Python `mcp` 2.x package or the TypeScript SDK v2 serves both eras at one address, while a server pinned to a "modern only" mode rejects legacy clients by design. Check whether your server has a dual-era or legacy-compatibility switch before building anything. What you should not do is downgrade the server to a v1 SDK just for n8n — you would lose the new revision for every other client to satisfy the one client that is behind.

## Step 3 - Call the server directly with the HTTP Request node

When no dual-era endpoint exists, skip the MCP Client node and speak the modern protocol yourself. Because 2026-07-28 is stateless — no handshake, no session — a plain HTTP Request node can do everything the MCP Client node would: list tools, then call them. Each request is independent, which is exactly what makes this workaround clean.

**List the tools.** Add an HTTP Request node: method `POST`, URL set to your MCP server endpoint, headers `Content-Type: application/json`, `Accept: application/json, text/event-stream`, `MCP-Protocol-Version: 2026-07-28`, `Mcp-Method: tools/list`, and this JSON body:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientCapabilities": {},
      "io.modelcontextprotocol/clientInfo": { "name": "n8n-http", "version": "1.0" }
    }
  }
}
```

The response lists every tool with its `name`, `description` and `inputSchema`. Read the schemas — they tell you the exact argument names for the next step.

**Call a tool.** A second HTTP Request node, same URL, headers `MCP-Protocol-Version: 2026-07-28`, `Mcp-Method: tools/call`, and `Mcp-Name: <tool-name>`, with a body like:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "<tool-name>",
    "arguments": { "<argument>": "<value>" },
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientCapabilities": {},
      "io.modelcontextprotocol/clientInfo": { "name": "n8n-http", "version": "1.0" }
    }
  }
}
```

Three details matter here:

- **The `_meta` block is not optional.** In 2026-07-28 the version and capabilities ride on every request; omit them and the server rejects the call.
- **`Mcp-Name` must match the tool name** on `tools/call` (and the resource or prompt name on `resources/read` / `prompts/get`). A mismatch returns a header error, not a tool error.
- **Responses may arrive as Server-Sent Events.** Streamable HTTP servers can answer with an SSE stream instead of a plain JSON body. If your response looks like `event: message` lines, parse the `data:` payload as JSON in a Code node before using it.

If the server needs authentication, add its header (for example `Authorization: Bearer <token>`) to both requests exactly as you would have in the MCP Client credential. To let an AI Agent drive these calls, expose the HTTP Request node as a tool and describe the tool name and arguments in its description — the agent fills the `arguments` object from the schema you pasted in.

## Step 4 - Run a small SDK v2 bridge when you need the real MCP Client node

The HTTP Request path works, but it gives up the MCP Client node's tool discovery and agent integration. If you need those — many tools, changing tool lists, agent-driven selection — put a tiny bridge in front of the server: a small service built on the TypeScript SDK v2 (`@modelcontextprotocol/client` 2.4.0) that connects to the modern server as a modern client and re-exposes the same tools on a legacy endpoint n8n can handshake with. In SDK v2, the client's `versionNegotiation: { mode: 'auto' }` option enables the new revision; without it, even a v2 client keeps speaking the old way.

This is real infrastructure — a process to run, secure and update — so treat it as the last resort, not the first move. It earns its keep when one modern server feeds several n8n workflows and the tool list changes often enough that hard-coding `tools/call` bodies becomes the bigger maintenance cost.

## Verify the fix

Whichever path you took, prove it end to end:

1. **Dual-era endpoint:** open the MCP Client node — the tool list loads with no "Could not load list" message.
2. **HTTP Request path:** run the `tools/list` request and confirm the response names the tools you expect; then run one `tools/call` with harmless arguments and confirm a real result comes back, not a JSON-RPC error.
3. **Bridge:** point the MCP Client node at the bridge endpoint and confirm the tool list loads, then execute one tool from a test workflow.

Also re-check the log: the -32022 line should be gone. If `tools/call` returns a header-mismatch error instead, compare `Mcp-Method` and `Mcp-Name` against the body — in the modern revision the headers and the JSON-RPC method must agree.

## Prevent it next time

- **Check the era before you wire.** Before adding any new MCP server to n8n, run the `server/discover` probe from Step 1 (or read the provider's docs) and note whether it is modern, legacy or dual-era. A modern-only server will fail in n8n until the SDK upgrade lands — plan the HTTP Request path from the start instead of debugging it later.
- **Watch issue #47593.** The real fix is n8n moving to the MCP SDK v2 client. When a release ships it, the MCP Client node will negotiate 2026-07-28 natively and every workaround in this post becomes deletable. Until then, treat "Could not load list" plus a -32022 log line as this bug, not a server outage.
- **Keep the probe in your runbook.** The curl command in Step 1 distinguishes "server down" from "version mismatch" in seconds, for any MCP server, in any client. It earns its place for a second reason, too: when the editor shows only a blank `Streamable HTTP error`, the same direct request recovers the real status that [the MCP Client error hiding the HTTP status](/blog/fix-n8n-mcp-client-error-hides-http-status/) leaves out.

## Key Takeaways

1. **"Could not load list" plus JSON-RPC -32022 means a version mismatch, not a dead server** — n8n requested 2025-11-25 and the server only accepts 2026-07-28.
2. **n8n bundles the v1 MCP SDK (1.32.0), which cannot form a 2026-07-28 request** — the new revision is stateless, with per-request `_meta` instead of an `initialize` handshake, and support lives in SDK v2.
3. **A dual-era endpoint is the zero-code fix** — if the provider accepts the legacy handshake anywhere, point n8n there.
4. **The HTTP Request node can speak the modern protocol directly** — `server/discover`, `tools/list` and `tools/call` with the `MCP-Protocol-Version`, `Mcp-Method` and `Mcp-Name` headers and the `_meta` block on every request.
5. **A SDK v2 bridge is the heavy option** — worth it only when you need the MCP Client node's discovery and agent integration against a modern-only server.

Next step: run the `server/discover` probe against the MCP server that failed for you. If it answers with 2026-07-28 in its supported list, you have this bug — and Step 3 will have its tools in your workflow within the hour.

*Sources: [n8n issue #47593](https://github.com/n8n-io/n8n/issues/47593) (reported December 14, 2026, n8n 3.5.8); MCP specification revision 2026-07-28 (stateless protocol, `server/discover`, error -32022) and SDK version data as of November 29, 2026.*
