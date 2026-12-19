---
title: "Fix n8n CPU Pinned at 130% and /healthz Timing Out After Days of MCP Use (GH #44328)"
description: "Self-hosted n8n CPU pinned at 130% and /healthz timing out while port 5678 still answers? The built-in MCP server is degrading. Here is the verified mitigation."
date: 2026-12-04
category: automation
tags: ["n8n", "error-fix", "self-hosting", "mcp"]
draft: false
featured: false
image: "/og/fix-n8n-mcp-server-cpu-pinned-healthz-timeout.webp"
---

Your self-hosted n8n has been up for days, and now nothing responds. The editor times out, webhooks hang, and even `/healthz` — n8n's own health endpoint — never answers. Yet the container is running and port 5678 still accepts connections, so every simple check says "up". One `docker restart` and everything is instantly healthy again. That pattern — slow degradation, total HTTP silence, instant recovery on restart — is a specific, documented failure of n8n's built-in MCP server. By the end of this post you will know how to confirm it, keep the instance alive with the mitigations the reporter verified in production, and tell it apart from an ordinary overloaded server.

Quick definitions: **MCP (Model Context Protocol)** is the standard that lets AI clients call tools exposed by a server. n8n ships a built-in MCP server at `/mcp-server/http` so AI clients can list and call n8n tools. An **event loop** is the single thread Node.js uses to handle requests — block it, and every HTTP endpoint stops answering at once, which is exactly the symptom here.

## The symptom: CPU pinned, HTTP dead, TCP lying

The reported case ([GitHub issue #44328](https://github.com/n8n-io/n8n/issues/44328), filed November 18, 2026) is a self-hosted Docker instance on n8n 2.47.7 with PostgreSQL 17. After running for a few days, the n8n process CPU pinned to 130%+ and **all** HTTP endpoints became unresponsive — including `/healthz` and the MCP server itself. TCP port 5678 still accepted connections, which makes naive port-based health checks report a false "healthy".

The numbers make the pattern unmistakable. Right after a restart: CPU 1.18%, `/healthz` answering in about 17 ms. After roughly four hours of MCP client connections: CPU 130%+, `/healthz` timing out entirely. The logs during degradation fill with one repeating line, hundreds of times per hour:

```
Recursive reference detected at #/properties/config/properties/tools/items/anyOf/...
```

MCP clients see `socket hang up`. And the recovery is always the same: `docker restart n8n` restores normal operation instantly — CPU drops below 2%, `/healthz` responds in about 15 ms — until the degradation builds up again over hours to days.

## The root cause: per-request schema rebuilds plus sessions that never die

The reporter traced the issue in n8n's source code to two compounding factors in the built-in MCP server. This is a source-level analysis by the reporter, not a team-confirmed diagnosis — but it explains every observed number, and the file paths below are where to check it yourself.

**Factor 1: the MCP server is rebuilt on every request.** In `packages/cli/src/modules/mcp/mcp.service.ts`, a code comment states the server is rebuilt per request. Every `tools/list` call re-registers all tools and re-converts every tool's schema through `shapeToStandardSchema()` in `tool-schema.util.ts`, which calls:

```ts
zodToDraft202012(schema, { $refStrategy: 'none' })
```

The `$refStrategy: 'none'` option force-inlines recursive schemas instead of referencing them with `$ref`. Agent and builder tools carry recursive `config.tools` union schemas, so each conversion fully expands them inline. The visible results: the `Recursive reference detected` log spam, a single `tools/list` response of 135 KB, and heavy schema computation repeated on every request instead of being cached once.

**Factor 2: MCP sessions are never released.** MCP client connections are not closed properly — the same leak tracked in issue #23388, which was closed as stale without a confirmed fix. Every timeout from Factor 1 makes clients reconnect, and each reconnection leaves another session, handle set, and memory footprint behind. The accumulation raises garbage-collection pressure until the event loop is fully blocked. That is why the failure is cumulative: the instance does not break at a moment, it drowns over hours.

Neither factor alone needs to kill the process. Together they form a loop: expensive requests cause timeouts, timeouts cause reconnections, reconnections leak sessions, leaked sessions make everything slower. A restart breaks the loop by clearing all accumulated state — which is why recovery is instant and why the problem always comes back.

![Anatomy figure: the schema-rebuild press](/figures/fix-n8n-mcp-server-cpu-pinned-healthz-timeout-schema-press.svg)

*Figure 1 — The schema-rebuild press as a machine: every `tools/list` request passes under a press that rebuilds and force-inlines the full recursive tool schema (135 KB per response), while leaked sessions stack up unreleased until the CPU gauge pins at 130%. Notice the lit orange stamp — a restart is what clears the stack, dropping CPU back to about 1%. Readout: CPU 130%, tools/list 135KB, restart clears.*

## Step 1 - Confirm you have this bug, not a busy server

Before changing anything, check three things:

1. **MCP server access is enabled and a client is connected.** The failure needs the built-in MCP server on (Settings → MCP, `/settings/mcp`) with a client holding a persistent connection to `/mcp-server/http` and making periodic `tools/list` calls. No MCP client, no this bug.
2. **The logs carry the fingerprint.** Search your n8n logs for `Recursive reference detected`. A trickle is noise; hundreds per hour during degradation is the signature.
3. **HTTP is dead but TCP answers.** Run `curl -m 5 http://127.0.0.1:5678/healthz` — it times out — while a plain TCP connection to port 5678 still succeeds. That split means the event loop is blocked, not that the container is down.

If all three hold, you have GH #44328. If CPU is high but `/healthz` still answers quickly, or the logs show no recursive-reference spam, you have a different problem — a heavy workflow, a queue backlog, or plain undersized hardware.

## Step 2 - Remove the trigger if you do not use the MCP server

The cheapest permanent mitigation: if no AI client actually connects to n8n's built-in MCP server, turn MCP server access off in `/settings/mcp`. The degradation loop starts with MCP client connections and `tools/list` calls; with the server off, there is nothing to rebuild schemas for and no sessions to leak. Restart the container once after switching it off to clear any already-accumulated state:

```bash
docker restart n8n
```

This does not fix the underlying code — it removes your instance from the blast radius. If you do use the MCP server, continue to Step 3.

## Step 3 - Run the three-layer auto-recovery the reporter verified

If you need the MCP server, the reporter runs three defense layers in production. They mitigate rather than cure, but together they convert a multi-day silent outage into brief, self-healing restarts.

**Layer 1: a daily scheduled restart.** A cron restart at a quiet hour (the reporter uses 04:40) resets accumulated sessions before they reach critical mass. Build your own quiet-hour expression in our [cron expression builder](/tools/cron-builder/) if the 04:40 slot does not fit your traffic pattern:

```cron
40 4 * * * docker restart n8n
```

**Layer 2: an HTTP-level health check with auto-restart.** Every 30 minutes, check `/healthz` over HTTP with a short timeout — never a TCP port check, which passes while the event loop is blocked. Restart only after two consecutive failures, so a single slow response does not bounce a healthy instance:

```bash
curl -m 5 -sf http://127.0.0.1:5678/healthz
```

**Layer 3: a proactive restart on log-rate.** Count `Recursive reference detected` lines in the n8n logs; when the rate exceeds 100 per hour, restart before clients start timing out. This layer fires on the cause's fingerprint rather than the symptom, so recovery happens while the instance is still answering.

> **Warning:** Every restart interrupts in-flight executions on a main-mode instance. Schedule Layer 1 for your quietest hour, and prefer queue mode with separate workers if your workflows cannot tolerate a daily bounce. The mitigations trade a short, planned interruption for an unplanned multi-hour outage — make that trade deliberately.

## Verify it worked

After a restart, confirm the healthy baseline: process CPU near 1–2% and `curl -m 5 http://127.0.0.1:5678/healthz` answering in tens of milliseconds. Then watch the two leading indicators over the next day: the `Recursive reference detected` log rate and the `/healthz` response time. If the log rate climbs toward 100/hour, Layer 3 should restart the container before clients see `socket hang up`. If `/healthz` stays fast for several days with your MCP client connected, your mitigations are holding the loop below critical mass.

## Prevent it next time

1. **Keep the MCP server off unless a client needs it.** It is opt-in surface area; every idle MCP connection is a slow leak you chose.
2. **Health-check at the HTTP layer, always.** A TCP check on port 5678 reported "healthy" throughout this outage. Any monitor that cannot tell a blocked event loop from a working one is decoration. Our [Uptime Monitor with Incident Escalation template](/templates/uptime-monitor-incident-escalation/) does this properly: it checks your sites over HTTP every 5 minutes, retries on failure, and escalates to Telegram and Slack after 3 straight failures — point it at `/healthz` and a wedged event loop pages you instead of passing a TCP check.
3. **Track the fix, not a version guess.** As of December 4, 2026, GH #44328 names no fixed release, and the related session leak (#23388) was closed as stale without a confirmed fix. The expected fix direction is schema caching plus proper session release on disconnect. Upgrade when a release actually addresses the MCP server rebuild — then retire the restart layers one at a time, watching the log rate as you go.

## FAQ

### Why does a restart fix it instantly if the bug is in the code?

The bug is cumulative state, not a bad request. Leaked sessions and GC pressure build over hours; a restart discards all of it at once. The code path that creates the state is still there, which is why degradation resumes after every restart.

### My health check says the container is up. Why is nothing responding?

Because your check is probably testing the TCP port. Port 5678 accepts connections at the kernel level even when Node's event loop is fully blocked. Only an HTTP request to `/healthz` proves n8n itself is answering.

### Does this affect n8n Cloud or queue mode?

The report is a self-hosted Docker instance in main mode with the built-in MCP server enabled. n8n Cloud runs the same MCP server code, but you cannot restart Cloud containers or read their process CPU — if you see the same timeout pattern there, report it to n8n support with the `Recursive reference detected` log line as evidence. In queue mode the MCP server runs on the main process, so the same degradation can block the editor and webhooks while workers keep executing.

### Is there an environment variable to cache the MCP tool schema?

None is named in the issue, and the per-request rebuild is described in the source as current behavior. Until a release changes it, the Step 2 and Step 3 mitigations are the verified options.

## Key Takeaways

1. **The fingerprint is HTTP-dead but TCP-alive** — `/healthz` times out while port 5678 accepts connections, CPU sits at 130%+, and `docker restart` restores 1–2% CPU instantly (GH #44328).
2. **Two causes compound**: the MCP server rebuilds and force-inlines recursive tool schemas on every `tools/list` (135 KB responses, `Recursive reference detected` spam), and MCP sessions leak on every reconnection until the event loop blocks.
3. **If you do not use the built-in MCP server, turn it off** at `/settings/mcp` — that removes the trigger entirely.
4. **If you do use it, run the three layers**: a daily quiet-hour restart, a 30-minute HTTP `/healthz` check with double-fail auto-restart, and a proactive restart when the recursive-reference log rate passes 100/hour.

Next: if your MCP failures look different — errors that hide the real HTTP status instead of a slow CPU death — read our guide to [fixing n8n MCP Client errors that hide the HTTP status](/blog/fix-n8n-mcp-client-error-hides-http-status/).
