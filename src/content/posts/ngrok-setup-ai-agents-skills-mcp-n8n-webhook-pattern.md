---
title: "ngrok 3.39.14 Installs Its Skills and MCP Server Into Your Coding Agent — Wire the Tunnel Into n8n Safely"
description: "\"ngrok\" is a Breakout query for n8n in US searches. Agent 3.39.14 adds ngrok setup ai-agents: skills plus an account MCP server for 7 coding agents."
date: 2026-12-14
category: news
tags: ["ngrok", "mcp server", "n8n", "ai agents", "webhooks"]
draft: false
featured: false
image: "/og/ngrok-setup-ai-agents-skills-mcp-n8n-webhook-pattern.webp"
---

"ngrok" is the #1 Breakout rising related query for "n8n" in Google Trends Explore, US, past 7 days, checked this morning. The dated event behind it is small and very builder-shaped: [ngrok Agent 3.39.14, released December 11, 2026](https://ngrok.com/docs/gateway/agent/changelog), adds one command — `ngrok setup ai-agents` — that installs ngrok's agent skills and its MCP server into every coding agent it finds on your machine.

ngrok is the tunnel tool that gives a service on your laptop a public HTTPS URL, which is how most people test n8n webhooks locally. MCP (Model Context Protocol, Anthropic's open standard for exposing tools to AI models) is how a coding agent calls those tools. Put together: your coding agent can now expose your local n8n, secure the endpoint, and read your ngrok account — if you let it.

By the end of this article you will know what the December 11 command installs, how skills and the MCP server differ, where the real risk sits, and a safe pattern for using the tunnel with n8n.

## What shipped on December 11

Agent 3.39.14 is a patch release with four changes: `ngrok setup ai-agents` (with `--harness` to pick agents and `--remove` to undo), the same offer on Ctrl+K in the agent console, an `optional_telemetry` config option, and a brotli update patching CVE-2026-111497. The setup command is the headline.

Per [ngrok's skills documentation](https://ngrok.com/docs/for-agents/skills) (updated December 11, 2026), the command finds coding agents by their config directories and sets up seven of them: Claude Code, Codex, GitHub Copilot, Cursor, OpenCode, Pi, and Amp. It also suggests itself after `ngrok config add-authtoken` or `ngrok http`. Sign-in to the MCP server opens your browser, so ngrok leaves that step to you — each `next:` line in the output tells you how to sign that agent in.

Useful flags, all from the same docs: `ngrok setup ai-agents skills` or `... mcp` to install only one half, `--harness claude_code,codex` to limit scope, `--dry-run` to preview without writing, re-run to update, and `--remove` to take out everything ngrok added (entries you added or edited yourself stay). If a plugin already gives an agent the skills, ngrok skips them for that agent.

![An isometric tunnel press. A webhook envelope slides on a rail through an orange gate; skill chips stand in their slot and a rotary dial marks the supported harnesses.](/figures/ngrok-setup-ai-agents-skills-mcp-n8n-webhook-pattern-tunnel-press.svg)

*Fig 1 — The tunnel press. One command installs seven skills plus the MCP server into each coding agent it finds; the lit gate is the approval prompt before any write to your account. Numbers from ngrok's December 11, 2026 changelog and docs: v3.39.14, 7 harnesses, 7 skills plus 2 reference skills, 1 MCP server at mcp.ngrok.com/mcp.*

## Skills teach, the MCP server acts

The two halves do different jobs, and the distinction is the whole safety story.

**Skills** are instructions. They follow the Agent Skills format, are MIT-licensed in the `ngrok/skills` repository, and teach your agent to run the ngrok CLI and SDKs on your machine. Seven are invocable — `expose-localhost`, `secure-endpoint`, `receive-webhooks` (Stripe, GitHub, and 70+ providers, with signature verification), `run-mcp-gateway`, `provision-sandbox-access`, `troubleshoot-ngrok`, and `ngrok-setup` — plus two reference skills (`ngrok-engine`, `ngrok-surfaces`) the others load automatically.

**The MCP server** is access. Per [ngrok's MCP server documentation](https://ngrok.com/docs/mcp-server), at `https://mcp.ngrok.com/mcp` (the `/mcp` path is part of the OAuth resource; the bare origin does not work), your agent can read endpoints, agents, Traffic Inspector traffic, domains, IP policies, vaults, usage, and AI Gateway setup — and change them. It can create and delete Cloud Endpoints, reserved domains, and secrets, revoke authtokens and API keys, and invite team members. Changes apply to live traffic right away.

**Skills run commands on your machine; the MCP server acts as you in your account.** That second sentence is ngrok's own warning, almost verbatim: the agent acts with your role's permissions, so check what it is about to do before you approve a tool call.

## The catches, before you run it

Three catches decide how you should install this.

**First, OAuth access is not read-only.** Most clients sign in with OAuth and approve a consent screen; you never paste a token. But that grant carries write power. The read-only path exists, and it is the token path: clients without OAuth use an access token (starts with `ngrok_pat_`, shown once) with scopes you choose — `endpoints:read` to look, `endpoints:write` and `ip-policies:write` to change. API keys and authtokens do not work with the MCP server at all. If you only want your agent answering "why is my tunnel 502ing", a read-scoped token is the correct grant, not the convenient OAuth one.

**Second, the setup command reports what it found.** The CLI reference notes that each ngrok agent session sends ngrok the names of the coding agents on your machine and the one that started ngrok, as optional telemetry. The same release adds the off switch: `optional_telemetry: false` in the agent config, or `NGROK_OPTIONAL_TELEMETRY=false`. Turn it off before the first run if that inventory is not ngrok's business.

**Third, the agent sees current state, not history.** Traffic questions depend on your plan's Traffic Inspector retention, and request headers and bodies appear only with full capture on. Tools never return credential or secret values — good — but "who changed this endpoint last Tuesday" is a question the server cannot answer.

Honest limits: this article is pattern-verified from ngrok's official changelog and documentation, not live-tested. The MCP server itself was announced November 16, 2026; December 11 is the one-command installer, not the server's launch. And a tunnel is still a tunnel — exposing local n8n makes your editor and webhooks reachable by anyone with the URL unless you put authentication in front.

## The n8n pattern: dry-run, read-only, gated writes

Here is the sequence I would use to test n8n webhooks with a coding agent in the loop.

### Step 1 - Preview before anything writes

Update to 3.39.14 or later, then preview:

```bash
ngrok setup ai-agents --dry-run --harness claude_code
```

`--dry-run` prints the plan and writes nothing; `--harness` limits setup to the agents you name. You should see which skills and MCP entries would be added for that one agent. If the list surprises you, stop here — nothing has changed yet.

### Step 2 - Install skills first, MCP second

```bash
ngrok setup ai-agents skills --harness claude_code
```

Skills alone let the agent expose your local n8n (`ngrok http 5678`), add authentication with `secure-endpoint`, and verify webhook signatures with `receive-webhooks` — all through the CLI, under your normal shell approval prompts. Add the MCP half only when you actually want account reads:

```bash
ngrok setup ai-agents mcp --harness claude_code
```

Then complete the browser sign-in from the `next:` line yourself, or connect with a read-scoped access token instead. Verify with `/mcp` in Claude Code (or `codex mcp list`), then ask "Which ngrok account am I signed in to?" — you should get your user, account, role, and plan back.

### Step 3 - Point the tunnel at n8n, behind a gate

Expose local n8n, require login on the endpoint, and give the public URL to the webhook sender you are testing. Before the workflow trusts anything that arrives, validate the payload shape and signature — our [Webhook Payload Contract Guard template](/templates/webhook-payload-contract-guard/) does exactly that check at the front of an n8n workflow, so a malformed or spoofed delivery dies at the door instead of halfway through your automation.

Keep the client's tool-approval prompts on. The MCP server marks tools read-only, mutating, or destructive, and most clients ask before a change runs — that prompt is your gate. Read it every time; a rate-limit edit and a credential revoke look similar at a glance.

### Step 4 - Undo cleanly

```bash
ngrok setup ai-agents --remove
```

This removes the skill directories and MCP entries ngrok added, per its record file. Entries you created or edited stay. A tool that ships its own undo is telling you it expects to be tried and judged — hold it to that.

## Key Takeaways

1. **December 11, 2026 is an installer, not a launch** — Agent 3.39.14's `ngrok setup ai-agents` puts seven skills plus the MCP server into seven coding agents; the server itself dates to November 16.
2. **Skills instruct, MCP authorizes** — skills teach CLI use on your machine; the MCP server acts as you in your ngrok account, writes included, live immediately.
3. **Read-only means a scoped token** — OAuth is the convenient grant; `endpoints:read`-style access tokens are the least-privilege one.
4. **Preview, limit, gate, undo** — `--dry-run`, `--harness`, approval prompts on, and `--remove` when you are done.

Next: run the dry-run on one harness this week and read the plan before installing anything. If you wire the tunnel into n8n, put the payload contract check first and authentication on the endpoint — the URL alone is not a secret worth trusting.

## FAQ

### Does ngrok setup ai-agents work on the free plan?

The skills need an ngrok account and, for most, the CLI authenticated with your authtoken. The MCP server docs describe OAuth sign-in and scoped access tokens without gating the installer to a paid tier; plan limits still apply to traffic retention and endpoint features.

### Can the MCP server delete my endpoints or revoke my keys?

Yes. Ngrok's docs list Cloud Endpoints, domains, IP policies, vaults, and secrets as changeable, and credentials as revocable. Tools are marked read-only, mutating, or destructive so clients can prompt you — keep those prompts on, or connect read-only with a scoped token.

### How do I stop the optional telemetry?

Set `optional_telemetry: false` in the agent config file, or `NGROK_OPTIONAL_TELEMETRY=false` in the environment. Both arrived in 3.39.14, the same release as the setup command.
