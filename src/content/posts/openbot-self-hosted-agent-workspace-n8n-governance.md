---
title: "OpenBot Is the Self-Hosted Agent Workspace n8n Users Keep Searching For — Wire It With Approval Gates"
description: "\"openbot\" is a Breakout trend for n8n. Run CopilotKit's self-hosted agent workspace and wire it to n8n with approvals and audit."
date: 2026-11-29
category: news
tags: ["openbot", "ai agents", "mcp", "n8n", "automation"]
draft: false
featured: false
image: "/og/openbot-self-hosted-agent-workspace-n8n-governance.webp"
---

"openbot" showed up as a Breakout rising related query for "n8n" in Google Trends (US, past 7 days) this morning — first in the reload render, and +160% in another render minutes earlier. The searches point at a real launch: on November 10, 2026, CopilotKit released OpenBot 1.0, a self-hostable workspace where AI coworkers browse, use tools, and run routines under rules you set.

An AI coworker here means an agent with a standing job, its own conversation, tools, and a computer to work in — not a one-off chat. OpenBot's pitch is that the workspace, the approvals, and the audit trail live on infrastructure you own.

By the end of this article you will know what OpenBot actually is, where the "open source" claim stops, which defaults you must change before anyone else can reach it, and how to wire it to n8n so the agent asks before it acts.

## Why "openbot" is trending now

[OpenBot 1.0](https://www.copilotkit.ai/blog/introducing-openbot-1-0) shipped on November 10, 2026 with a desktop app for Mac and Windows, a self-hostable team edition, and an MIT-licensed application template. CopilotKit followed it on November 13 with [OpenBot for Business](https://www.copilotkit.ai/blog/openbot-for-business-the-controls-it-asks-for-before-an-ai-agent-goes-live), the edition aimed at IT teams.

The [GitHub repository](https://github.com/CopilotKit/OpenBot) shows 13,925 stars and 1,744 forks as of November 29, 2026. That is the measurable part of the spike: builders are evaluating a governed agent workspace they can run themselves, instead of another hosted chatbot.

## What OpenBot actually is

OpenBot has three parts, and the split matters more than the marketing.

| Part | What it does |
| --- | --- |
| Frontends | Mac, Windows, web, iOS, Android, Slack, and Teams surfaces where people talk to Bots and approve actions |
| OpenBot backend | Runs the workspace API and built-in Bots, connects external agents and tools, manages Bot computers, and enforces identity, permissions, action policies, and audit |
| CopilotKit Intelligence | Durable conversations, memory, Automatic Learning, and governance services — separately licensed |

A Bot is built from instructions, tools, and a persistent conversation. You pick the model per Bot or per conversation — OpenAI, Anthropic, Google, xAI, or any OpenAI-compatible endpoint, including a local model in Ollama or vLLM.

Agents you already built can join through AG-UI (Agent-User Interaction, CopilotKit's open protocol for letting an agent and a user-facing app exchange updates and decisions). LangGraph, Google ADK, the Claude Agent SDK, Mastra, CrewAI, and Pydantic AI agents arrive the same way, so the workspace is not tied to one framework.

Tools connect through MCP (Model Context Protocol, the standard for exposing tools and data to AI models). OpenBot ships a governed catalogue — Google Drive, Notion, and web research through Parallel, Exa, and Firecrawl — plus a few hundred more apps through Composio or Arcade. You can also connect your own MCP servers by URL, including servers that need an OAuth sign-in.

![An isometric governance press: a Bot's action request enters a gateway, a policy stamp decides allow, approve, or deny, the orange approval lever is the part to notice, and an audit drum records the decision before the action reaches the Bot's computer and tool rack.](/figures/openbot-self-hosted-agent-workspace-n8n-governance-governance-press.svg)

The figure is the whole design in one machine. Every action passes one gateway, the policy decision happens before the tool runs, and the audit row exists before the computer is called — there is no path that acts first and logs later.

## The catch: MIT template, licensed Intelligence, permissive defaults

The OpenBot application template is MIT-licensed. CopilotKit Intelligence is not. On a laptop, personal use needs a free local Intelligence license (30 days, renewable). Kubernetes evaluation needs a trial license, and production needs a production license; OpenBot for Business includes Intelligence for use with OpenBot. Business pricing is up to $29 per active user per month on pay-as-you-go, with model usage billed separately by your provider.

The second catch is defaults. CopilotKit states plainly that out of the box, the default action policy allows every action until an administrator writes rules. The rule engine itself fails closed — deny is evaluated before allow, and a broken rule refuses rather than opens — but a fresh install is trusting until you write boundaries.

The third catch is single-user mode. A fresh clone ships with `OPENBOT_SINGLE_USER=true`, which admits every request as one administrator. That is fine on your laptop and dangerous anywhere else: configure sign-in (Google, Microsoft, or Okta) and put TLS in front before anyone else can reach the deployment.

One more detail self-hosters should know: from the release after v1.1.2, the Kubernetes charts install a CopilotKit management agent by default. It sends a one-minute heartbeat (version, chart and image digests, migration state, pod readiness, upgrade state — no conversations, files, prompts, or secrets) and can restart workloads or write a support bundle on signed commands. Set `management.enabled=false` if you do not want it.

## Wire OpenBot to n8n without giving away the keys

Treat OpenBot as the governed front door and n8n as the execution layer. OpenBot decides whether an action may run; n8n does the deterministic work behind the tool call.

### Step 1 - Run OpenBot locally first

The single-container route needs no Kubernetes. With a `.env` file prepared, the published image carries the app, the API, the Bot browser, and optionally PostgreSQL:

```bash
docker run -p 3001:3001 --env-file .env \
  -e EMBEDDED_POSTGRES=on -v openbot-data:/var/lib/postgresql \
  ghcr.io/copilotkit/openbot:latest
```

Here `-p 3001:3001` exposes the app and API on port 3001, `--env-file .env` supplies your Intelligence addresses, encryption key, and model key, and `EMBEDDED_POSTGRES=on` runs the database inside the container with data in the `openbot-data` volume. You should see the workspace at `http://localhost:3001`. Keep it on localhost until sign-in is configured — in single-user mode, anyone who can reach it is an administrator.

Running from source instead needs Docker, Bun 1.4+, a CopilotKit account for Intelligence, and a model key.

### Step 2 - Give the Bot one narrow job

Create one Bot for one job — expense review, lead triage, meeting follow-ups — with instructions that name what it may decide alone. CopilotKit's own example gives the Bot permission to check a claim against policy and flag exceptions, but not to issue a reimbursement. Copy that shape: read and recommend freely, write only with approval.

### Step 3 - Expose n8n workflows as governed MCP tools

OpenBot connects to custom MCP servers by URL, and its gateway treats unknown tools and custom-server tools as writes. That is the safe default: expose your n8n workflow through an MCP server (for example, an n8n MCP Server Trigger workflow) and the Bot's calls arrive already classified as actions that need policy. If you are new to that side of the wiring, start with [how to connect an MCP server to n8n](/blog/how-to-connect-mcp-server-n8n/) and keep [MCP troubleshooting for n8n](/blog/mcp-n8n-troubleshooting/) open for the first handshake failures.

### Step 4 - Write boundaries before you grant tools

Rules can be written as plain sentences and are converted to Common Expression Language; before a rule goes live, OpenBot explains it back, lists the tools it will check, and can test it against the last 200 recorded actions. Use that test. Set read-only tools to allow, sends and writes to require approval, and irreversible actions to deny outright — deny always wins.

### Step 5 - Add a second gate inside n8n, then read the audit

OpenBot's approval is the first gate. For anything that sends, posts, pays, or deletes, add a Wait node approval inside the n8n workflow as the second gate, the same discipline covered in the [n8n agent guardrails pattern](/blog/n8n-2430-agent-guardrails-release/). Then check `/admin/audit`: every action — allowed, refused, or failed — is recorded with who started it, and every refusal carries the rule that caused it.

Routines get the same treatment. OpenBot caps scheduling at a 15-minute floor and 20 enabled routines, and ten failures in a row switch a routine off. Those caps are a feature: a sentence should not be able to schedule more than a person meant.

## Limits worth knowing before you commit

OpenBot is young. Version 1.0 is nineteen days old, the local Intelligence install is a macOS preview rather than a production installation, and mobile access is in early access. The governance claims above come from CopilotKit's launch posts and the repository README — this wiring pattern is verified against those documents, not live-tested on a production OpenBot deployment.

The licensing split also decides who should bother. If you want a fully open stack with no separate license, the MIT template alone does not give you durable memory and Automatic Learning — those live in Intelligence. If you mainly need a chat front door for agents you already run, compare OpenBot with the [LibreChat agent front-door pattern](/blog/librechat-v089-agent-channels-n8n-wiring/) before you migrate anything.

## FAQ

### Is OpenBot free?

Personal use is free: the desktop app and the MIT template cost nothing, and the local Intelligence license is free for personal use. OpenBot for Business is up to $29 per active user per month pay-as-you-go, or custom annual pricing, and your model provider bills usage separately.

### Can OpenBot call my n8n workflows?

Yes, through MCP. OpenBot connects to custom MCP servers by URL, including OAuth-protected ones, and treats custom-server tools as writes by default. Expose the n8n workflow as an MCP tool, then govern it with OpenBot boundaries and an n8n-side approval for irreversible steps.

### Does OpenBot replace n8n?

No. OpenBot is a workspace for people and Bots — conversations, approvals, computers, and audit. n8n is where deterministic multi-step automation lives. The useful split is OpenBot in front, n8n behind the tool call.

### What should I configure first?

Sign-in and boundaries. Turn off single-user mode before sharing the deployment, write deny rules for irreversible actions, require approval for writes, and test each rule against recent recorded actions before it goes live.

## Key Takeaways

1. **"openbot" is a Breakout trend because builders want a governed agent workspace they own** — OpenBot 1.0 shipped November 10, 2026 and the repository shows 13,925 stars.
2. **The MIT claim covers the application template, not CopilotKit Intelligence** — memory and Automatic Learning sit in the separately licensed part.
3. **Fresh installs are trusting by default** — the default policy allows every action and single-user mode admits everyone as administrator until you write rules and configure sign-in.
4. **The gateway writes the audit row before the computer is called** — approvals and refusals are recorded with the rule that decided them.
5. **Wire n8n behind the gate, not beside it** — expose workflows as MCP tools, govern them in OpenBot, and keep a Wait-node approval inside n8n for anything irreversible.

Next step: install OpenBot on your laptop, create one Bot with read-only tools, and watch its audit trail for a day before you grant it a single write.
