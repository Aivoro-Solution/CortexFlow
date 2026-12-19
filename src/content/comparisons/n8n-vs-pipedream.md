---
title: "n8n vs Pipedream (2026): Pricing, Shutdown, Verdict"
description: "n8n vs Pipedream in Dec 2026: Pipedream Workflows shuts down March 2027. Pricing, Connect vs automation, migration path, and a clear verdict."
date: 2026-12-19
tool_a: "n8n"
tool_b: "Pipedream"
verdict: "For workflow automation, pick n8n — Pipedream Workflows shuts down on March 31, 2027 and no longer accepts new signups. Pick Pipedream Connect only if you are embedding managed auth and integrations for 3,000+ APIs inside your own product."
---

## n8n vs Pipedream at a glance

| | **n8n** | **Pipedream** |
|---|---|---|
| **What it is in Dec 2026** | Workflow automation + AI agents (cloud & self-hosted) | Pipedream Connect: embedded integrations/auth for your app. Workflows is shutting down |
| **Workflows status** | Actively developed (v3 line) | **Shuts down March 31, 2027**; data deleted by April 30, 2027; no new signups |
| **Pricing model** | Per workflow execution (whole run = 1) | Per credit (1 credit = 30s compute at 256 MB) |
| **Free option** | Self-hosted: free, unlimited executions | Free plan is development-only — no production use |
| **Entry paid plan** | Cloud Starter: €20/mo (2,500 executions) | Startup: $99/mo annual, $150 monthly (10,000 credits, 100 external users) |
| **Overage** | Move to next tier | $0.012/credit; $2 per external user over 100 |
| **Self-hosting** | Yes — full control of data | No |
| **Integrations** | 400+ native nodes (+ HTTP/API for anything) | Managed auth + tools for 3,000+ APIs (via Connect) |
| **AI agents** | Native LangChain nodes, MCP, code control | MCP servers exposing Connect tools to agents |
| **Best for** | Automating your own operations and agents | Adding integrations to a product you sell |

*Pricing checked December 2026 — always check the live pricing pages, these change.*

## The headline: Pipedream Workflows is ending

This comparison changed fundamentally in late 2026. Pipedream — acquired by Workday in early 2026 — put **Workflows and its String AI builder into maintenance mode: both shut down on March 31, 2027, all Workflows data (including connected-account credentials) is deleted by April 30, 2027, and new Workflows signups are closed.** Existing workflows keep running until the shutdown date, and Pipedream provides an export tool that downloads each workflow's structure as JSON, one project at a time.

So "n8n vs Pipedream" is no longer two workflow builders side by side. It is: **n8n for automation you run yourself, Pipedream Connect for integrations you embed in a product your customers use.** If you are choosing a workflow automation platform today, Pipedream Workflows is not available to choose. If you are a current Pipedream Workflows user, the migration section below is the part that matters.

## Pricing: executions vs compute credits

**n8n** charges per workflow execution — one full run is one unit regardless of steps or duration. **Pipedream** charges compute: 1 credit per 30 seconds at 256 MB memory, billed per action run, MCP tool call, Connect proxy request, or trigger event — and memory multiplies the rate (512 MB costs 2 credits per 30 seconds).

### What the same workload costs

| Workload | n8n Cloud | n8n self-hosted | Pipedream Connect (Startup) |
|---|---|---|---|
| 1,000 runs/mo (short API+AI flows, ~2 credits each) | €20 (Starter) | ~$5–7 VPS | $99 annual (within 10,000 credits) |
| 5,000 runs/mo (~10,000 credits) | €50 (Pro) | ~$5–7 VPS | $99 annual (at the credit limit) |
| 10,000 runs/mo (~20,000 credits) | €50 (Pro) | ~$5–7 VPS | $99 + $120 overage = $219 annual |
| 50,000 runs/mo (~100,000 credits) | €121 (Pro 50k) | ~$7–12 VPS | $99 + $1,080 overage = $1,179 annual |

Two structural differences matter more than the totals. Pipedream's Startup floor is $99/month because it is priced as product infrastructure (100 external users' managed auth included), not as a personal automation tool — and its Free plan cannot run production workloads at all. n8n's free self-hosted edition has no such gate. Run your own volumes in our [n8n cost calculator](/tools/n8n-cost-calculator/).

## What Pipedream Connect actually does well

Connect is genuinely strong at its job: managed OAuth and auth for 3,000+ APIs, prebuilt tools and triggers your users connect with their own accounts, an MCP server surface so AI agents can call those tools, and a proxy that keeps credentials out of your codebase. If you are building a SaaS product and your roadmap says "let customers connect their Slack, HubSpot, and 200 other tools," Connect is purpose-built for that — n8n is not an embedded-integration SDK and doesn't try to be.

The flip side: Connect is infrastructure for *your product's* integrations. For automating *your own* operations — lead routing, invoice handling, internal AI agents — you would be paying product-infrastructure prices for a job n8n does at €20/month or free self-hosted, with a visual builder, error workflows, and full data control.

## AI agents

n8n builds agents natively: LangChain nodes, memory, tools, sub-workflows, MCP client and server, and code nodes — self-hostable with your data on your server. Pipedream's agent angle is Connect's MCP servers: your agent (wherever it runs) calls Pipedream's managed tools with per-user auth handled. These compose rather than compete — an n8n agent can call Pipedream Connect tools — but if the question is "where do I build and run my agents," n8n is the platform and Pipedream is a tool supplier.

## Migrating from Pipedream Workflows to n8n

If the March 31, 2027 shutdown affects you, the practical path:

1. **Export now, not in March.** Use Pipedream's export tool to download each project's workflow JSON while everything still runs. Remember credentials and OAuth tokens are deleted with the data — you will re-authenticate accounts in n8n, so inventory connected accounts per workflow.
2. **Map steps to nodes.** Pipedream's code steps become n8n Code nodes (JavaScript transfers almost directly); prebuilt actions become n8n nodes or HTTP Request nodes; triggers become n8n trigger nodes or webhooks.
3. **Rebuild in priority order.** Start with workflows that move money or touch customers. Our [free template library](/templates/) covers many common Pipedream shapes (webhook processors, AI triage, scheduled API syncs) as import-ready starting points.
4. **Run in parallel for a week.** Point a test webhook at both, compare outputs, then cut over. Keep the Pipedream export JSON as your reference until the n8n version has survived a full business cycle.
5. **Self-host if data matters.** Workflows that handled customer data through Pipedream's cloud can run on your own server in n8n — the [npm-to-Docker guide](/blog/n8n-npm-to-docker-migration/) covers standing up a production instance.

## Verdict by use case

- **Automating your own business → n8n.** Pipedream Workflows is closed to new users and ends March 2027.
- **Current Pipedream Workflows user → migrate to n8n** (or [Activepieces](/compare/n8n-vs-activepieces/), the other maintained open-source builder) well before March 31, 2027; export first.
- **Embedding integrations into your SaaS product → Pipedream Connect.** Managed auth for 3,000+ APIs is its home turf.
- **Building AI agents → n8n** for the agent runtime; optionally call Pipedream Connect tools from it.
- **Solo developer who loved Pipedream's code-first feel → n8n** Code nodes + self-hosting is the closest maintained equivalent.

## FAQ

### Is Pipedream shutting down?

Pipedream Workflows and String shut down on March 31, 2027, with all Workflows data deleted by April 30, 2027. Pipedream Connect — the embedded integrations product — continues. Workflows no longer accepts new signups or subscriptions.

### Can I still use Pipedream for workflow automation?

Only if you already have Workflows running, and only until March 31, 2027. New users cannot sign up for Workflows. For new automation, use a maintained platform such as n8n.

### How much does Pipedream cost in 2026?

Connect's Startup plan is $99/month billed annually ($150 monthly) with 10,000 credits and 100 external users; extra credits cost $0.012 and extra users $2 each. The Free plan is development-only. One credit equals 30 seconds of compute at 256 MB memory.

### What is the best Pipedream alternative?

For workflow automation, n8n is the closest maintained alternative: visual builder, code nodes for Pipedream-style JavaScript steps, 400+ integrations plus HTTP for anything else, and free self-hosting. For embedded product integrations, Pipedream Connect itself remains the specialist.

### How do I export my Pipedream workflows?

Pipedream's export tool downloads each workflow's structure as JSON, one project at a time. Export before the shutdown and note that connected-account credentials are deleted with the data, so plan to re-authenticate accounts in your new platform.
