---
title: "CrewAI 1.15.48 Pauses Before Listed Tools Run — Wire the Approval Pattern Into n8n"
description: "\"crew ai\" is a Breakout query in Trends. CrewAI 1.15.48 (Dec 2, 2026) pauses turns for tool approval and signs MCP requests. The catches and a safe pattern."
date: 2026-12-04
category: news
tags: ["crewai", "n8n", "ai agents", "mcp", "human in the loop"]
draft: false
featured: false
image: "/og/crewai-11548-tool-approval-mcp-signing-n8n-pattern.webp"
---

"crew ai" is a Breakout rising related query for "n8n" in Google Trends Explore (US, past 7 days, checked December 4, 2026). The dated event behind the interest is CrewAI 1.15.48, released December 2, 2026, which adds a pause-for-approval step before listed tools run in a conversation turn, plus per-request signing for MCP HTTP calls.

That matters because the dangerous moment in an agent run is not the model's answer — it is the tool call that writes, sends, deletes, or pays. CrewAI (the open-source Python framework for role-based agent crews and event-driven flows) now lets you name the tools that must ask first. By the end of this article you will know how the approval pause works, where its batch-order and size limits bite, how the MCP signing fits, and a safe pattern for pairing it with n8n.

## What shipped in 1.15.48

CrewAI [1.15.48](https://github.com/crewAIInc/crewAI/releases/tag/1.15.48) landed on December 2, 2026 with four features. A conversation turn can pause for approval before listed tools run. Tool calls and their results now persist across conversational turns, so the agent keeps context it previously lost between messages. `load_skill` can read a skill's own reference files. And each MCP HTTP request can be signed with an `httpx.Auth` object.

The fixes matter too: tool schemas whose property names start with an underscore now build correctly, a path traversal issue is resolved by treating only `..` path segments as traversal, tool-call IDs are generated uniquely, and the semver dependency is bumped to 3.1.3 or later for advisory GHSA-3qgw-g8j9-rcg4. A documentation note in the same release states that a pending tool confirmation needs persistent flow storage — a detail that decides whether the approval feature survives a restart.

Version 1.15.49 followed on December 3, 2026 with bug fixes and one telling documentation change: the MCP signer example now refuses a missing user instead of signing for a default. I verified these claims from CrewAI's official release notes and documentation; I did not live-test the release, so treat the wiring below as pattern-verified, not hands-on tested.

![Anatomy figure: the approval press](/figures/crewai-11548-tool-approval-mcp-signing-n8n-pattern-approval-press.svg)

*Figure 1 — The approval press: tool-call cards travel the rail toward the gate; the listed (write) card stops at the orange gate arm until a person stamps it through. Notice that the gate is selective — unlisted read cards pass, listed cards wait. The readout carries the real numbers: December 2, 2026, v1.15.48, the 16,000-character confirmation cap, and zero listed runs without approval.*

## How the approval pause works

The feature is experimental and lives on conversational agents. You list the tools that may run only after the person in the conversation approves the call, in `tools_requiring_approval`. A name matches a tool with or without its MCP server prefix, so `crm_log_meeting` matches the MCP tool `mcp_example_com_hubspot_crm_log_meeting`. MCP (Model Context Protocol) is the open standard that lets an agent call tools exposed by external servers.

When the agent calls a listed tool in a conversation turn, nothing runs. The turn pauses, and the person sees the full call — tool name and arguments — with `approve` and `reject` options. The three answers behave differently:

| Answer | What happens |
| --- | --- |
| `approve` | The saved call runs once, with the arguments shown, through the agent's usual tool path, so hooks, events, and traces see it. |
| `reject`, or no answer | Nothing runs. The agent is told the user declined the call. |
| Any other text | Nothing runs. The agent is told the user declined and receives the words as a new message, so it can propose a changed call — which asks again. |

Outside CrewAI's hosted AMP runtime, the paused turn returns a `HumanFeedbackPending`, and your app passes the person's answer to `resume()`, the same shape as any paused flow. Two mechanics are worth knowing: what runs is the call saved with the pause, never a call sent with a later message; and a listed tool's results are never cached, so an approval cannot be silently replayed from cache.

The waiting call is saved with the paused turn in the flow's storage, with no time limit — but only while that storage keeps it. On AMP, the deployment's workers need persistent flow storage that survives restarts and redeploys, shared across workers. Without it, a worker restart loses the waiting call and the person has to ask again. While a call waits, a new message in the same conversation raises an error: answer the call first.

## Signing MCP requests per user

The second feature closes a quieter hole. `MCPServerHTTP` accepts an `auth` object — a standard `httpx.Auth` — that runs once per HTTP request to the server: for the tool-list request and for every tool call. Fixed `headers` still work, but they carry one credential for everyone. The `auth` hook is for per-request credentials, such as a short-lived token for the user in the conversation.

CrewAI's [MCP documentation](https://docs.crewai.com/edge/en/mcp/overview) attaches three rules. State is not a place for secrets: conversation state is saved, traced, and sent back to callers, so the signing secret stays in an environment variable and the state carries only who the user is. The fields the signer reads — user ID, groups — must be hidden or read-only fields your server sets, because a user who can talk the agent into rewriting them gets a token for another user or with extra groups. And the signer must refuse when the user is missing, rather than signing for a default user; 1.15.49 updated the official example to do exactly that. One operational cost: a server with `auth` never uses the tool-list cache, even with `cache_tools_list=True`, so every turn pays a fresh tool-list request.

## The catches to keep in view

**Batch order can run tools before the gate.** When the model asks for several tools at once, the calls before the first listed tool run, and the rest do not. Nobody confirms those early calls, and a reject does not undo them. The documentation's own conclusion is the rule: list every tool that changes something, not just the scariest one.

**Oversized calls skip confirmation entirely.** A call longer than 16,000 characters as JSON is never put up for confirmation; the agent is told to shorten it, so the person always sees the whole call. But such a call does not stop the batch — the model's other calls after it in the same response still run. A write tool that takes huge payloads needs a size guard in the tool itself, not just a listing.

**Outside a conversation turn, listed tools never run.** In one-shot `kickoff()`, a regular Flow step, a Crew, or an agent run by one of the agent's own tools, a listed tool is refused with a needs-approval message. That is safe, but it means the approval pause is a conversational-agent feature, not a general crew gate. Non-conversational runs still need their own gate — which is where n8n comes in.

**Approval is a pause, not a policy.** The person approves the exact call shown, once. Approval does not check whether the call should exist at all, and it does not constrain the next turn. Treat it as the last checkpoint, with tool scoping and input validation doing the earlier work.

## The safe pattern: CrewAI asks, n8n holds the second gate

The pattern below uses CrewAI's pause where it exists — conversational agents — and mirrors it in n8n for everything else, so no run type gets an unapproved write.

**Prerequisites:** CrewAI 1.15.48 or later (1.15.49 is current as of December 4, 2026), a conversational agent for the in-framework pause, persistent flow storage if approvals must survive restarts, and an n8n instance for the outer gate.

**Example terminology:** a listed tool is a tool named in `tools_requiring_approval`; a write tool is any tool that changes state outside the agent (sends, updates, deletes, pays); the outer gate is an n8n Wait node that must be approved before a write executes.

## Step 1 - List every write tool, not just the dangerous one

Walk the agent's tool list and mark each tool read or write. Put every write tool in `tools_requiring_approval`. The batch-order rule is why: an unlisted write tool placed before a listed one in the same model response runs unconfirmed, and no reject undoes it.

You should see: a conversational turn that proposes a write stops and shows the full call before anything executes.

## Step 2 - Give the pause storage that outlives the process

Configure persistent flow storage before you rely on approvals in production. The waiting call lives in that storage; without persistence, a restart or redeploy silently drops it and the user has to start over. On multi-worker deployments, the storage must be shared by all workers.

You should see: a paused approval still answerable after a worker restart.

## Step 3 - Sign MCP requests with a hidden identity

For MCP servers that act per user, pass an `httpx.Auth` signer to `MCPServerHTTP` instead of a fixed header. Keep the signing secret in an environment variable, carry only the user identity in state, mark those fields hidden or read-only so the agent cannot rewrite them, and refuse to sign when the user is missing. Budget for the lost tool-list cache: `auth` disables it.

You should see: each MCP request carrying a credential for the person in the conversation, and a turn with no user failing closed instead of signing as someone else.

## Step 4 - Mirror the gate in n8n for non-conversational runs

Crews, one-shot kickoffs, and scheduled runs get no approval pause — listed tools are simply refused there. Route those runs through n8n: the crew proposes the write, an n8n Wait node holds it for a human decision, and only the approved branch executes. This keeps one approval habit across both run types instead of two different safety stories. Build that n8n gate fail-closed from the start — our [Fail-Closed Human Approval Guard template](/templates/approval-timeout-fail-closed-guard/) adds the pieces a bare Wait node lacks: the pending approval is logged before anyone is notified, a yes that arrives after the deadline is blocked instead of executed, the approved payload is re-checked against its snapshot, and a backup approver is escalated to when the first one goes quiet.

You should see: no write path — conversational or scheduled — that reaches a real system without a recorded human yes.

## Step 5 - Log the receipt, not just the result

Record the approved call exactly as shown, who approved it, and the tool's result. CrewAI runs the saved call through the usual tool path, so hooks and traces already see it; your log should keep the approval itself, because "the tool ran" and "a person approved this exact call" are different facts in an incident review.

You should see: every executed write traceable to one approval record with the arguments that were approved.

If you are wiring MCP tools into n8n for the first time, start with [how to connect an MCP server to n8n](/blog/how-to-connect-mcp-server-n8n/), then add the approval gate once the tool path is boring and logged.

## FAQ

### What does CrewAI 1.15.48 add?

Released December 2, 2026, it adds a pause-for-approval step before listed tools run in a conversation turn, keeps tool calls and results across conversational turns, lets `load_skill` read a skill's reference files, and signs each MCP HTTP request with an `httpx.Auth`. It also fixes underscore tool schemas, a `..` path traversal issue, and tool-call ID uniqueness, and bumps semver to 3.1.3+ for GHSA-3qgw-g8j9-rcg4.

### Which tools should go in tools_requiring_approval?

Every tool that changes something. When the model batches several tool calls, the ones before the first listed tool run unconfirmed and a reject does not undo them, so listing only the most dangerous tool leaves the rest of the batch ungated.

### Does the approval pause work in a regular Crew?

No. Outside a conversation turn — one-shot `kickoff()`, a Flow step, a Crew, or a nested agent — a listed tool never runs and the agent is told it needs approval. For those run types, put the gate outside the framework, for example an n8n Wait node before the write executes.

### What happens to a pending approval if the worker restarts?

The waiting call is saved in the flow's storage with no time limit, but only while that storage keeps it. Without persistent storage shared across workers, a restart loses the waiting call and the person has to ask again.

## Key Takeaways

1. **CrewAI 1.15.48 (December 2, 2026) pauses a conversation turn before listed tools run** — approve runs the saved call once, reject or silence runs nothing.
2. **Batch order is the catch** — calls before the first listed tool run unconfirmed, so list every write tool.
3. **Calls over 16,000 JSON characters are never confirmed** — guard payload size inside write tools themselves.
4. **MCP signing is per request** — secret in the environment, identity in hidden state, refuse when the user is missing, and the tool-list cache turns off.
5. **Non-conversational runs get no pause** — mirror the gate in n8n so crews and scheduled runs cannot write without a recorded yes.

Next: take one conversational agent, list its write tools, and run a batch that mixes a read, a listed write, and an unlisted write in one response. If the unlisted write executes before the pause, your list — not the framework — is the gap to fix.
