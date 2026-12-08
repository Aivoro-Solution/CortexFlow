---
title: "OpenClaw 2026.12.4 Stops a Restart From Resuming With the Wrong Identity — Steal the Pattern for n8n"
description: "OpenClaw shipped four releases in six days. The Dec 7 fix stops interrupted work resuming with the wrong identity — here is what changed and the n8n pattern."
date: 2026-12-08
category: news
tags: ["openclaw", "n8n", "ai-agent", "mcp", "security"]
draft: false
featured: false
image: "/og/openclaw-2026124-safer-restart-recovery-n8n-pattern.webp"
---

"openclaw" is a Breakout rising related query for "n8n" in Google Trends Explore, US, past 30 days. The signal is not a rumour: OpenClaw shipped four releases in six days — stable 2026.12.1 on December 2, then 2026.12.2 on December 3, 2026.12.3 on December 5, and 2026.12.4 on December 7. The last one closes a hole worth understanding even if you never run OpenClaw: interrupted work in a shared chat could resume with the session owner's access when the original requester was not saved and somebody else had joined. That is an identity bug dressed as a recovery feature, and n8n workflows have the same shape. By the end of this article you will know exactly what changed in each December release, why the restart fix matters, and how to copy the pattern into your own n8n automations.

## What is trending, and why now

OpenClaw is an open-source agent runtime you run yourself. A long-lived Gateway owns conversations, routing, state, policy, tools, automations, plugins, and control-plane access, and the agent reaches you through WhatsApp, Telegram, Slack, and Discord. It is MIT-licensed TypeScript, and independent trackers list roughly 395,771 GitHub stars as of December 7, 2026 — one of the largest open-source agent projects in the world.

The December release train is why search interest spiked. Version 2026.12.1 landed as the first stable release of the December line on December 2, 2026, built from 3,184 pull requests, 280 direct commits, and 180 contributors. Three fix releases followed in five days, each one tightening a permission or recovery boundary. The pattern is the story: this is a project discovering, in public and in rapid succession, that a personal agent's scariest bugs are not crashes — they are moments when the agent keeps working under the wrong identity.

## What shipped in the December releases

| Version | Date | Headline change |
|---|---|---|
| 2026.12.1 | Dec 2, 2026 | Stable: Code Mode, Tool Search, Templates, OpenClaw ID access control |
| 2026.12.2 | Dec 3, 2026 | Reliable updates on tight disks, long-chat resume, MiniMax media models |
| 2026.12.3 | Dec 5, 2026 | Plugin install safety, allowlist deny-by-default, no duplicate commands on fallback |
| 2026.12.4 | Dec 7, 2026 | Safer restart recovery in shared chats, model policies across talk/transcription/media |

**Code Mode (2026.12.1).** Until now the model reconsidered after every single action. Code Mode lets the agent combine several steps and run them together, so multi-step tasks take fewer turns and fewer tokens. The release notes stress that approvals and permissions still apply, you can steer an active chat while a long command runs, and a fallback model can finish a turn after a completed read-only step. The notes contain no speed measurements, so treat "faster" as the project's claim, not a benchmark.

**Tool Search (2026.12.1).** The more plugins you connect, the larger the instructions sent with every message. The agent now looks up only the tool instructions a task needs instead of loading every connected app's documentation into every message. Long web results also use the model's full result budget instead of being cut at 20,000 characters. Local Ollama models keep four tools directly visible by default: web search, page fetching, and two memory functions.

**Templates (2026.12.1).** An agent's instructions, skills, plugins, and schedules can be packaged into a shareable starting point — `openclaw templates add ./my-template` installs a local folder without restarting the Gateway. Chats, memory, and credentials are not included, which is the correct default: a template should carry the recipe, never the secrets.

**OpenClaw ID and access control (2026.12.1).** Guest sessions are opt-in via mentions, an `operator.admin` Gateway role keeps owner-device operations owner-only, and browser reapproval uses a 6-digit code with recovery kits. The same release hardens the shell (rejecting hidden startup environment variables), Codex app-server hook callbacks (against credential-file symlink redirection and replay), IMAP triggers (against `From` spoofing versus the DKIM/DMARC-authenticated mailbox), and upgrades `@azure/msal-node` to 7.1.1. Deployments should stay at or above the GHSA-pw3x-g8v8-fvj2 patch floors.

**2026.12.2 (December 3).** Updates finish on tight disks, the Gateway stays responsive with very large folders, chats in small context windows resume after compaction, and MiniMax video, music, and image generation arrive.

**2026.12.3 (December 5).** Three changes matter most. A plugin from an interrupted install cannot load until its capabilities have been approved. WhatsApp and Matrix deny messages when an allowlist has no usable entries — an empty or broken allowlist no longer means open to all. And model fallback recovers when a model stalls on a tool call without rerunning commands after rate limits. Smaller fixes in the same release: an allow-once grant covers just one Codex MCP call (including when identical calls run in parallel), shells that run a script still require approval for that script, revoked MCP relay grants stop authorizing work, and Telegram interactions use the permissions of the sender who triggered them.

**2026.12.4 (December 7).** The freshest release, with more than 200 pull requests referenced in its notes and no breaking changes listed. Interrupted work in shared chats no longer resumes with the session owner's access when the original requester was not saved and another person joined. Caller model policies now apply across talk, transcription, and media generation. Acknowledged follow-ups and child results survive restarts. Agents can start repository-backed tasks on paired devices and cloud workers, gateway certificate renewal keeps clients connected, and Claude and Codex ACP sessions are more reliable. The extended-stable line moved in parallel to v2026.10.35 on December 6 for deployments that want fewer changes per month.

## The restart bug, in plain English

Picture a shared chat with an agent. You ask it to do something long — research a topic, draft a report, update a sheet. The Gateway restarts mid-task: a deploy, a crash, a power cut. When it comes back, the interrupted work resumes. The question nobody asked loudly enough was: **as whom?**

Before 2026.12.4, if the original requester was not saved and another person had joined the session, the resumed work could run with the session owner's access. The new person did not ask for the work, did not approve it, and may not even know it is running — but the agent finished it with the owner's permissions. The fix is simple to state and hard to get right: interrupted work no longer resumes with the owner's access in that situation.

This is the same shape as a bug n8n users already live with. An n8n execution that survives a restart — a queued webhook, a waiting sub-workflow, a scheduled run that fires while you are on holiday — resumes with the workflow's credentials, not with the credentials of whoever triggered it. The workflow does not ask "who is still here and do they still want this?" It just continues. OpenClaw's December releases are, read together, a checklist for that exact failure mode: save the requester, re-check on resume, approve each write once, deny by default when the allowlist is empty, and never let a fallback re-run a command it already ran.

![The OpenClaw restart gate](/figures/openclaw-2026124-safer-restart-recovery-n8n-pattern-restart-gate.svg)

*Fig 1 — The OpenClaw restart gate. A session card rides the belt into the identity gate: the lit restart press re-stamps only the card whose requester badge matches the saved owner, and the mismatched card is diverted to the reject bin. The bell rings on a clean restart, and the gauge watches the 300-second stall limit. Verified numbers: v2026.12.4 shipped December 7, 2026 with 200+ pull requests and no breaking changes listed; the stall observer kills a startup stuck for 300 seconds.*

## The 5-move pattern for n8n

You do not need OpenClaw to use this. Each move maps directly to an n8n habit.

### Step 1 - Inventory every restart boundary

List every workflow and agent that can outlive a restart: Wait nodes, queued webhooks, scheduled triggers, sub-workflow executions, and any agent loop that runs longer than a few minutes. For each one, write down two things: what identity it resumes with, and what it is allowed to change after resuming. If you cannot answer the second question, that workflow is the bug. OpenClaw's own history proves the point — the v2026.9.2 release notes from September 5, 2026 carry an explicit warning that omitted conversation-access settings can let an agent with session tools read and search other agents' conversations, including other users' transcripts. The boundary you did not configure is the boundary you do not have.

### Step 2 - Save the requester with the job

Before any long run starts, store who asked for it: the chat ID, the user ID, and the exact request, in the workflow's static data or a ledger row. OpenClaw 2026.12.4 exists because the original requester was sometimes not saved at all. A job without a saved requester cannot be re-checked later — it can only be trusted, and trust is not a control.

> **Note:** In n8n, the trigger node's output is your requester record. Pass it forward explicitly through every sub-workflow call instead of relying on the execution's ambient context. An Execute Workflow node that receives no caller identity is the equivalent of OpenClaw's unsaved requester.

### Step 3 - Re-check identity on resume

Put an identity check at the top of every resumed execution: compare the saved requester against the current actor, and stop — do not inherit owner access — on any mismatch. In n8n this is an IF node before the first write node, comparing the stored requester ID with the current trigger's caller. A mismatch is not an error to retry; it is a stop condition. Log it, notify the owner, and leave the work undone. The whole point of the 2026.12.4 fix is that an interrupted job resuming under the wrong identity is worse than an interrupted job that simply stays interrupted.

### Step 4 - Gate every write behind an approval that covers one call

OpenClaw 2026.12.3 tightened this twice: an allow-once grant covers just one Codex MCP call, and a shell running a script still requires approval for that script. Approvals are per-action, not per-session. In n8n, route every outbound write through a guard sub-workflow before it executes: an idempotency key so a retry can never execute twice, a budget cap so a loop cannot burn money overnight, and a kill switch so one toggle stops everything.

The [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) does exactly this — it stands in front of every outbound action with idempotency keys, monthly budget caps, hourly rate limits, a kill switch, and an AI risk review — so call it from your OpenClaw-to-n8n webhook lane (or any agent workflow) before the write node runs, not after.

### Step 5 - Back up before you update, and keep receipts

OpenClaw's own release cadence is the warning label: four releases in six days means the ground moves fast. Before any Gateway or n8n upgrade, back up the config and the state directory. Log every resume decision — who asked, what identity resumed, allowed or denied — in the same ledger the guard writes to. If a restart ever resumes work you did not expect, the ledger is the only thing that tells you what happened, and it is also the evidence you need to prove the guard worked.

## What I would not do yet

**Do not update to 2026.12.4 blindly.** ClawStat.us, an independent and unofficial automated tracker that scores each release against the public issue tracker, rates 2026.12.4 "update with care": macOS and Windows gateway startup can fail after upgrading, and issue #214457 reports a macOS crash-loop on cold start when the config file is large (around 200 KB) with a Slack channel plugin — the new 300-second main-thread stall observer kills a startup that an older version would have waited out. A fix wave is staged in v2026.12.6-beta.1, published December 4, but it is not in a stable release yet. Back up your config and state directory first, and Windows users with large configs or Tailscale-fronted gateways may reasonably wait. ClawStat's verdicts are generated automatically and may be wrong, so confirm against the linked issues before updating.

**Do not assume the December line is settled.** A known bug in 2026.12.1 affected agents running on a paid Gemini API key, with the fix queued for 2026.12.2 — if you run Gemini through a paid key, confirm you are past 2026.12.2 before trusting the December line. And the September conversation-visibility caveat is still live: set `tools.sessions.visibility` explicitly, review agent-to-agent access separately, and put mutually untrusted users on separate Gateways. Visibility settings reduce transcript reach inside one trusted control plane; they do not create tenant isolation.

**Do not wire OpenClaw to Antigravity through an OAuth wrapper.** Google's rewritten Antigravity terms explicitly prohibit third-party OAuth wrappers such as using OpenClaw with Antigravity OAuth. The permitted routes are the runtime's own interfaces — see the [Antigravity terms breakdown](/blog/antigravity-terms-subagent-n8n-headless-pattern/) for the full list.

**Honest limits.** I verified the release contents through independent trackers that reproduce OpenClaw's official release notes (the official docs and GitHub release pages returned 403 to my fetcher), and the speed claims in the notes carry no measurements. The n8n pattern above is verified against the documented behavior, not live-tested against a running Gateway.

## FAQ

### Is OpenClaw free?

Yes — it is open source under the MIT license, and you run it yourself on your own machine. There is no per-seat price for the runtime itself; your costs are the host you run the Gateway on and the model provider you connect to it.

### What is Code Mode in OpenClaw 2026.12.1?

Code Mode lets the agent combine several steps and run them together instead of stopping to think after every single action, so multi-step tasks take fewer turns and fewer tokens. Approvals and permissions still apply, and you can steer an active chat while a long command runs.

### Should I update to OpenClaw 2026.12.4 now?

If you run a single-user Gateway and you back up your config first, yes — the restart-recovery fix is worth having. If you run macOS or Windows with a large config or a Slack channel plugin, wait: issue #214457 reports a cold-start crash-loop, and the fix is staged in a beta, not a stable release. The extended-stable line (v2026.10.35, December 6) is the calmer choice.

### Can I connect OpenClaw to n8n?

Yes. OpenClaw exposes an MCP surface and HTTP/webhook paths, so n8n can reach it through the MCP Client Tool or an HTTP Request node — and OpenClaw can call n8n webhooks the other way. Put the approval guard in front of every write on either side, and save the requester with the job before any long run starts.

### What is the single most important change in the December releases?

The 2026.12.4 restart fix. Speed and templates are nice; an agent that finishes interrupted work under the wrong person's access is a security bug. Everything else in the December train — plugin install safety, allowlist deny-by-default, allow-once grants, saved requesters — is the same idea applied to different boundaries.

## Key Takeaways

1. **A restart is an identity decision, not a recovery detail** — interrupted work must re-prove who asked for it before it resumes, or it stays interrupted.
2. **Save the requester with the job** — a job without a saved requester cannot be re-checked later; it can only be trusted.
3. **Approvals cover one call, not one session** — allow-once grants, per-script shell approval, and a guard sub-workflow in front of every write.
4. **Empty allowlists deny, they do not open** — 2026.12.3 made that the default for WhatsApp and Matrix; make it the default in your n8n workflows too.
5. **Back up before you update, and wait when the verdict says wait** — 2026.12.4 carries a real cold-start crash-loop on some macOS setups; the fix is still in beta.

Next: if you run OpenClaw, update past 2026.12.2, set `tools.sessions.visibility` explicitly, and test one shared-chat restart this week — interrupt a long task, join as a second person, and prove the work does not resume with your access. If you run n8n, add the requester check from Step 3 to your longest-running workflow before the next deploy.
