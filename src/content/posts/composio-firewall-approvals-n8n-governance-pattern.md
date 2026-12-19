---
title: "Composio Put a Firewall in Front of Agent Tools — Wire It Into n8n So Writes Ask First"
description: "Composio's Nov 3, 2026 governance launch adds Firewall checks and approvals. The catches, the pricing math, and the safe n8n wiring pattern."
date: 2026-12-02
category: news
tags: ["composio", "n8n", "mcp", "ai agents", "agent governance"]
draft: false
featured: false
image: "/og/composio-firewall-approvals-n8n-governance-pattern.webp"
---

"composio" is the #1 Breakout rising related query for "n8n" in Google Trends Explore (US, past 7 days, checked December 2, 2026), and it is also a Breakout over the past 30 days. The dated event behind the interest is a governance launch: on November 3, 2026, Composio announced Firewall, Approvals, and tool tags as the rules layer for agents that act in connected apps.

That matters because Composio's own approvals documentation starts from an uncomfortable default: your agent can run any tool in a session as soon as it decides to. By the end of this article you will know what the three November controls actually check, where each one stops, what they cost, and how to connect Composio to an n8n agent so reads run freely and writes ask first.

## What Composio is, in one paragraph

Composio is a hosted tool layer for AI agents. You connect app accounts once — Gmail, Slack, GitHub, Notion, and many others — and Composio exposes each app's actions as tools your agent can call, with the sign-in handled for you. A **session** is one scoped bundle of that access: which toolkits are enabled, which connected accounts the agent acts on, and which tools are allowed, blocked, or gated. MCP (Model Context Protocol, the open standard for exposing tools to AI models) is one way to reach a session; SDKs are the other.

The November 3 issue of Composio's newsletter presented the governance trio together, alongside 43 new toolkits taking the catalog past 1,700 toolkits and tool search running up to 3x faster. Composio's pricing page now lists 2,000+ apps, so treat the November count as the launch-day figure and the pricing page as the current one.

## The three controls, and what each one checks

**Tool hints sort tools by what they do.** Every tool carries a hint: `readOnlyHint` for reads, `createHint` for adding something new, `updateHint` for changing what exists, and `destructiveHint` for deleting. A session can allow, block, or require approval by hint, with per-toolkit overrides. The catch is in the same documentation: Composio assigns hints on a best-effort basis from each tool's description and behavior. Hints are a good first filter and a bad only filter.

**Approvals pause a call and ask the user.** When an agent calls a gated tool, Composio does not run it. It returns an elicitation — a structured question describing the exact call, such as sending a specific email — and runs the tool only after the answer comes back. Approvals are marked experimental and need `composio` newer than 0.27.0 or `@composio/core` newer than 0.24.0. Two details decide whether they protect you. First, **Always approve** lasts for the rest of the session, so one tap can silence the gate for every later call to that tool on that account. Second, over MCP, a client that cannot ask for approval gets the call denied by default; setting the fallback to `"allow"` runs it without asking, which removes the protection entirely.

**Firewall checks content, not just tool names.** The Firewall documentation describes three kinds of checks built on hooks that run before or after each tool call. Custom prompt checks compare a call or its result against a condition you write in natural language, such as sharing internal pricing outside your domain. Prompt injection detection screens every tool result — emails, pages, tickets, documents — before your agent reads it, and blocks results carrying hidden instructions. Webhooks send each call to an endpoint you host, which answers Continue, Block, or Override. Custom prompt checks and prompt injection detection are on paid plans with usage-based pricing; webhooks are Enterprise-only. The November announcement called Firewall experimental, and for the no-code product it was still coming soon.

![Anatomy figure: the governance gate](/figures/composio-firewall-approvals-n8n-governance-pattern-governance-gate.svg)

*Figure 1 — The governance gate: a tool-call carriage passes the hint sorter, the approval gate arm, and the firewall screen before it reaches a connected app, while a blocked carriage waits on the side siding. Notice the lit gate arm: by default nothing stops the carriage, so the gate only exists where you configure it. The readout carries the real numbers from the launch: November 3, 2026, three Firewall check kinds, four tool hints, zero writes gated until you turn approvals on.*

## What it costs, in one calculation

Composio sells two products with separate pricing. For You, the no-code product, is free for up to 3 members with 10,000 tool calls a month, $2 in one-time credits, and up to 3 custom MCP servers; app tool calls stop at the cap instead of billing you. Standard is listed as coming soon at $18 per seat per month, pooling 10,000 calls and $18 in credits per seat, with extra app calls at $0.005 each. Firewall is a Standard and Enterprise feature there, with plain-English policies at $0.50 per 1M tokens screened.

Run the arithmetic before you design around it. An agent making 50 app calls a day uses about 1,500 calls a month, well inside the free 10,000. Screening 200,000 tokens of tool results a day costs about $0.10 a day at the Firewall rate — roughly $3 a month. The $18 in Standard credits covers 3,600 extra app calls or 36M screened tokens, but credits reset monthly with no rollover, and Standard itself is still marked coming soon on the pricing page as of December 2, 2026. If you build with the SDK instead, Platform pricing is separate; check it before budgeting, because the two price lists do not share allowances. Our [AI agent cost estimator](/tools/ai-agent-cost-estimator/) runs the same arithmetic for your own call volume and token counts.

## The safe n8n pattern: narrow session, deny by default, approve in n8n

n8n reaches Composio over MCP: create a session with `mcp: true`, read the hosted endpoint from `session.mcp.url` and its headers, and point n8n's MCP Client Tool at that URL. The session configuration — toolkits, accounts, filters — applies to the MCP endpoint exactly as it does to direct SDK calls. The pattern below keeps Composio's gates and n8n's approval step doing different jobs, so neither one is your only line of defense.

**Prerequisites:** a Composio account with at least one connected app, an n8n workflow with an AI Agent and the MCP Client Tool, and a session created with a project API key. Sessions over MCP need `@composio/core` 0.19.1 or newer, or `composio` 0.22.1 or newer.

**Example terminology:** `<session-mcp-url>` is the hosted endpoint from `session.mcp.url`; `<session-headers>` are the headers from `session.mcp.headers`, stored as an n8n credential and never pasted into a workflow export.

## Step 1 - Scope the session to the job, not the catalog

Enable only the toolkits this agent needs, and prefer the direct-tools preset when the job needs a handful of named tools: one MCP URL serving exactly the tools you list, with no search layer in front of them. Block `destructiveHint` tools outright, and require approval for `createHint` and `updateHint` tools. Then list your must-gate tools explicitly by slug, because hints are best-effort and a mislabeled delete tool should not decide your security.

You should see: the session exposes only the tools for this job, and a delete tool is absent rather than merely discouraged.

## Step 2 - Set the no-elicitation fallback to deny

Treat your MCP client as unable to ask for approval unless you have watched it do so. Create the session with the fallback set to `"deny"` — `experimental: { noElicitationSupportFallback: "deny" }` in TypeScript — so a gated call blocks instead of running silently. Never ship `"allow"` to make a demo pass; it converts every approval rule into decoration.

You should see: a gated write attempted without an approval path returns a denial, and no message, record, or file changes in the connected app.

## Step 3 - Treat the session headers as the secret they are

`session.mcp.headers` carries the credential that created the session. A project API key exports as `x-api-key` and reaches that one project; a user-only session exports the broader organization-wide user key. Prefer the project-key session, store the headers in an n8n credential, and configure the client so it never forwards them to a different origin. Composio's own guidance is blunt: treat the exported config as a secret.

You should see: the workflow JSON contains a credential reference, not a header value, and rotating the project key is the only step needed if the config leaks.

## Step 4 - Approve the write in n8n, then execute once

Let the agent read freely and draft its intended write — the email text, the record change, the ticket update. Route that draft through a Wait node or an approval step in n8n, and only then let the MCP call execute. Make that n8n approval fail closed the same way Step 2 makes Composio fail closed: our [Fail-Closed Human Approval Guard template](/templates/approval-timeout-fail-closed-guard/) expires unanswered approvals instead of leaving them clickable forever, blocks a late yes from executing a stale draft, and re-checks the draft's snapshot hash before the write runs. This second gate covers the gaps Composio documents itself: sandbox workbench and bash scripts can hide tool calls from approval detection, proxy execution is disabled for toolkits with gated tools, and SDK-side modifiers do not run over MCP at all. If approval must never be skipped, disable the sandbox tools in the session.

You should see: a run where the agent proposes a send, the workflow pauses, and the connected app changes only after your approval — with the prompt, the draft, and the result in the execution log.

If you are connecting MCP servers to n8n agents for the first time, start with [how to connect an MCP server to n8n](/blog/how-to-connect-mcp-server-n8n/) before adding a hosted tool layer on top.

## Limits of this article

This pattern is verified from Composio's official November 3, 2026 announcement, its Firewall, Approvals, tool-hints, and sessions-over-MCP documentation, and its pricing page, all read on December 2, 2026. It was not live-tested against a Composio account driving an n8n agent. Approvals and Firewall are experimental, hints are best-effort, Firewall needs a paid plan, and the For You Standard tier that includes Firewall is still listed as coming soon. Session-bound custom tools do not work over the MCP endpoint, so anything you built locally stays local. Re-check the approvals and pricing pages before you build a business process on either control.

## FAQ

### Is Composio safe to give my agent by default?

No. Composio's approvals documentation states that by default your agent can run any tool in a session as soon as it decides to. The safety comes from the session you configure: narrow toolkits, blocked destructive tools, approvals on writes, and a deny fallback.

### What is the difference between Approvals and Firewall?

Approvals ask a person before a selected tool runs. Firewall checks the content of calls and results against your policies, including screening tool results for prompt injections. Approvals decide who may act; Firewall decides what may pass.

### Can n8n use Composio's approvals directly?

Only if the MCP client can present the elicitation question. Composio denies gated calls from clients that cannot ask, unless you set the fallback to allow. The pattern in this article keeps that denial and puts the human decision in n8n's own approval step, where you can see the draft before anything executes.

### How much does Composio cost for a small n8n agent?

On For You pricing checked December 2, 2026, the free plan includes 10,000 tool calls a month for up to 3 members, which covers an agent making about 50 calls a day. Firewall needs Standard at $18 per seat per month, listed as coming soon, with plain-English policies at $0.50 per 1M tokens screened. SDK builders use separate Platform pricing.

## Key Takeaways

1. **The default is open.** Composio sessions run any tool immediately until you configure hints, approvals, or Firewall — governance is opt-in, not inherited.
2. **Hints sort, slugs decide.** Use the four hints as a first filter, then list must-gate tools explicitly, because hint assignment is best-effort.
3. **Deny beats allow.** Set the no-elicitation fallback to deny and approve writes in n8n; an allow fallback silently deletes your approval rules.
4. **Firewall screens content, for a price.** Prompt-injection screening and plain-English policies are paid and experimental, so budget the token rate and keep the n8n gate as your second line.

Next: pick one low-risk toolkit, build the narrow session from Step 1, and run the denial test from Step 2 before you connect anything that can send, post, or delete.
