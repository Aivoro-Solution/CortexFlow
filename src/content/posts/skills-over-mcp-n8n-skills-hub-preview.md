---
title: "Skills over MCP Arrived in n8n — Ship the Playbook With the Server, Safely"
description: "Skills over MCP is up 3,300% in Trends. n8n previewed Skills Hub on Dec 2, 2026 (v2.45.0+). How it works, the catches, and a safe pattern to copy."
date: 2026-12-04
category: news
tags: ["mcp", "n8n", "ai agents", "agent skills", "skills over mcp"]
draft: false
featured: false
image: "/og/skills-over-mcp-n8n-skills-hub-preview.webp"
---

"skills over mcp" is up 3,300% as a rising related query for "MCP server" in Google Trends Explore (US, past 7 days, checked December 4, 2026). The dated events behind the interest are two launches eight days apart: on November 24, 2026, Anthropic opened Skills over MCP in public beta in Claude and Claude Code, and on December 2, 2026, n8n added preview support with a new Skills Hub.

That matters because MCP (Model Context Protocol, the open standard for exposing tools to AI models) has always told an agent what it can call, not how your team actually runs the work. Skills over MCP closes that gap by letting a server ship its playbook next to its tools. By the end of this article you will know how the mechanism works, what n8n shipped, where the approval risk sits, and a safe pattern for using it without handing a vendor silent control of your agent's instructions.

## What changed in eight days

On November 24, 2026 — the day MCP turned two — Anthropic said MCP SDK downloads now exceed 700 million per month, with more than 10,000 MCP connectors for Claude. The same day it opened Skills over MCP in public beta: on by default for Pro, Max, and Ultra plans in Claude and Claude Code, available to Team plans once an admin enables it, and listed as coming soon for Enterprise. Tasks and Elicitation reached general availability in the same release; file uploads to MCP servers were announced as rolling out soon.

On December 2, 2026, n8n published "Skills over MCP support in n8n" and launched the Skills Hub, a single home for the skills your agents and n8n Assistant use. Skills over MCP, Skills Hub, and Skill sync are available in n8n version 2.45.0 and later. n8n is explicit that this is a preview: the skills extension is still in Beta in the MCP spec, things may change between releases, and you should avoid relying on it in production for now. I verified these claims from n8n's own post and reporting of Anthropic's announcement; I did not live-test the preview, so treat the wiring below as pattern-verified, not hands-on tested.

![Anatomy figure: the skill press](/figures/skills-over-mcp-n8n-skills-hub-preview-skill-press.svg)

*Figure 1 — The skill press: the server machine holds three layers — skills, tools, and resources — and presses one playbook card out on demand when a task matches. Notice that the card travels only when needed; the shelf behind the press is the hub where skills live in one place. The readout carries the real numbers: December 2, 2026, n8n v2.45.0+, 3 layers, 2 methods, preview status.*

## How Skills over MCP works

A skill is a folder containing a SKILL.md file plus optional supporting files. The SKILL.md starts with a small header holding a name and a description; the body holds the workflow instructions. Until now, that folder lived on each client: a folder for one tool, an upload for another, and every edit left the other copies out of sync.

Skills over MCP moves the folder onto the server. The extension is SEP-2640, identified as `io.modelcontextprotocol/skills`. A server that supports it exposes two methods: `skills/list` to enumerate its skills and `skills/get` to return one skill's metadata and resource manifest. The files themselves are served as normal MCP resources, conventionally under a `skill://` scheme, and the host reads them with `resources/read`.

Loading is lazy by design. The agent first sees only each skill's name and description, which costs almost nothing. When a task matches a description, the host fetches that skill's SKILL.md and only the supporting files the step needs. The spec says hosts must not fetch files ahead of need, not even when they connect. Anthropic's diagram names the three layers a server can now expose: skills for know-how, tools for actions, and resources for context.

Early partners show what the playbooks do. Shopify's skill helps design and update a merchant's online store end to end. HubSpot's onboards customers. Atlassian's draws on organizational context for work analysis. Carta's, listed as coming soon, will draft equity documents from an uploaded file.

## What n8n shipped

The Skills Hub is the n8n side of the same idea. You add a skill to n8n once, make it available to MCP clients, and any connected client that supports the extension can use it. No copying files around and no re-uploading. You change the skill in one place. Scopes and permissions still apply, so a client only gets the skills you can see.

If your client does not support the extension yet, the n8n MCP server's skill tools (`search_n8n_skills` and `get_skill`) still let it find and read your skills. You just do not get the automatic loading.

n8n's example uses humanizer, an open-source skill that rewrites text so it sounds less like AI. The setup is five moves: turn on the n8n MCP server under Settings → Instance MCP; add the skill under Settings → Context → Skills by connecting a GitHub repository; open the skill's three-dot menu and turn on "Enable for MCP clients"; connect a client that supports the skills extension (reconnect if it was already connected); then ask the client to use the skill, first by name, then without naming it to check discovery works.

Availability has a hard edge. Skills are available on n8n Cloud Starter and Pro, and on self-hosted Community, Registered Community, and Business plans. Not on Enterprise yet.

## The catches to keep in view

**Approving a server now means approving instructions it can rewrite.** This is the central catch. Anthropic's own line is that skills update with the server, so users have nothing separate to install. That convenience means a server you approved in October can ship different instruction text in December without a new install step. Claude Code's documentation says it directly: servers can change skills at any time, so add only servers you trust.

The protocol sets a higher bar than some clients meet by default. SEP-2640 says persisted approval must bind to the complete set of file URIs and digests, and a changed, added, or removed file revokes that approval. It also tells hosts to treat skill content as untrusted input: a digest match proves the files are consistent with the server's manifest, not that the content is trustworthy. In Claude Code's auto mode, the default, a classifier decides whether a skill loads and the user sees no prompt; Manual mode shows a prompt, and "Allow this version" holds until the server changes the skill's files. Per-server `Skill()` rules need Claude Code v2.1.331 or later, and an ask rule forces a prompt on every load even in auto mode.

**Scanning does not cover servers you add yourself.** Claude Code's docs state that Anthropic does not scan skills from other connectors or servers, including Directory servers added with `claude mcp add`. Some connectors load a skill version only after it passes a scan. Every server your team adds by hand sits outside that check.

**Discovery timing is unresolved.** n8n says clients handle the skills list in their own way, so a skill you just added might not appear straight away, and it is still investigating that behavior. Client support for the extension is still rolling out. Plan for reconnects and inconsistent first impressions across clients.

**Status labels differ by layer.** The Skills extension text is Final in the MCP project, the extension sits at Beta stage where breaking changes are allowed, Claude support is public beta, and n8n support is preview. Four labels, one feature. Pin versions and expect movement.

## The safe pattern: hub in n8n, approval at the client

You do not need to wait for general availability to get the design right. The pattern below uses n8n as the single home for skills you own, and treats every third-party server skill as unreviewed instruction text until a person has read it.

**Prerequisites:** n8n 2.45.0 or later on a plan with Skills (Cloud Starter or Pro, or self-hosted Community, Registered Community, or Business), Instance MCP access enabled, and one MCP client that supports the skills extension.

**Example terminology:** a skill is a SKILL.md folder; the hub is n8n's Skills Hub; an approval gate is a human decision point that must pass before a skill's instructions can drive a write action.

## Step 1 - Keep one hub for skills you own

Add each skill to n8n once and edit it in one place. The moment the same playbook lives as three local folders on three laptops, you have three versions of the truth and no way to know which one an agent followed.

You should see: every client that supports the extension lists the same skills, and one edit in n8n is the only edit anyone makes.

## Step 2 - Treat third-party skills as untrusted input

A server skill needs no new permission to cause harm. It only has to tell the model to use a tool the server already exposes, in a sequence your reviewer never saw. Read the SKILL.md before you let it load, and re-read it when it changes. Where your client supports per-server rules, set third-party servers to ask on every load; never ship an allow rule for a server you do not control, because that approves skill text nobody has written yet.

You should see: a person, not a classifier, decides the first time each skill version loads.

## Step 3 - Bind approval to the version, not the server

Approval should expire when files change. If your client offers a version-bound approval ("Allow this version"), use it; if it does not, keep your own record of the skill text you approved and diff it on a schedule. A digest proves consistency with the server's manifest, not trust in its content, so the diff is the review.

You should see: a changed skill triggers a new decision, not silent continuation.

## Step 4 - Keep writes behind a gate the skill cannot move

A skill is instructions, not permissions. Claude Code ignores fields like `allowed-tools`, `hooks`, and `shell` when a skill comes from an MCP server, so a server skill cannot grant itself tool permissions. Keep that separation in your own stack: the skill may sequence the work, but consequential writes still pass a gate you control — an n8n Wait node, an elicitation prompt, or a typed confirmation — before anything irreversible runs.

You should see: no skill text, however persuasive, can skip the gate.

## Step 5 - Test discovery like a user, not a demo

Reconnect the client after enabling a skill, ask for the skill by name, then ask for the outcome without naming it. n8n warns new skills may not appear immediately, so a failed first attempt is a discovery-timing signal, not proof the skill is broken. Log which skill version loaded for each run, so a bad outcome can be traced to the exact instructions in force.

You should see: the skill loads on a matching task, stays unloaded on unrelated tasks, and every run names the version it used.

If you are wiring MCP into n8n for the first time, start with [how to connect an MCP server to n8n](/blog/how-to-connect-mcp-server-n8n/), then add skills once the tool path is boring and logged.

## FAQ

### What is Skills over MCP?

Skills over MCP is an MCP extension (SEP-2640) that lets an MCP server publish Agent Skills — SKILL.md folders with workflow instructions — alongside its tools and resources. Clients discover skills with `skills/list`, fetch one with `skills/get`, and load its files on demand when a task matches.

### Is Skills over MCP production-ready in n8n?

No. n8n labels its support preview and advises against relying on it in production for now. The extension is still in Beta in the MCP spec, client support is rolling out, and discovery timing for newly added skills is still under investigation.

### Which n8n plans include Skills?

Skills are available on n8n Cloud Starter and Pro, and on self-hosted Community, Registered Community, and Business plans, in n8n version 2.45.0 and later. Enterprise is not included yet.

### Can a server skill give itself new tool permissions?

In Claude Code, no: fields such as `allowed-tools`, `hooks`, `model`, and `shell` are ignored when a skill comes from an MCP server, and `!` commands do not run on load. The remaining risk is instruction text steering tools the server already exposes, which is why version-bound approval and a write gate matter.

## Key Takeaways

1. **Skills over MCP ships the playbook with the server** — skills, tools, and resources as three layers, loaded lazily on task match via `skills/list` and `skills/get`.
2. **n8n's Skills Hub landed December 2, 2026 in v2.45.0+ as preview** — one home for skills, scopes still apply, Enterprise not yet included, discovery timing unresolved.
3. **Approval must bind to the skill version** — SEP-2640 revokes approval when files change; a digest proves consistency, not trust.
4. **Unscanned servers are the gap** — Anthropic does not scan skills from servers you add yourself, so read third-party SKILL.md text before it loads.
5. **Keep writes behind a gate the skill cannot move** — instructions sequence the work; your gate decides what actually runs.

Next: pick one skill your team already copies between clients, move it into the hub on a non-production n8n instance, and run the by-name then unnamed discovery test. If the second test fails, you have learned something real about your client's discovery timing before production depends on it.

The same format shift is now forced inside Google's own products: our [Gemini skills update audit](/blog/gemini-gems-to-skills-migration-audit-n8n-pattern/) covers what Gems-to-skills conversion drops before the March 2027 Workspace deadline.
