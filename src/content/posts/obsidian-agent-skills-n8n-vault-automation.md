---
title: "Obsidian Opened Its Vault to AI Agents — Wire It Into n8n Without Letting the Agent Delete Your Notes"
description: "Obsidian's official agent skills are here — and \"obsidian\" is breaking out in US n8n searches. Wire your vault into n8n behind a delete-proof gate."
date: 2026-12-11
category: news
tags: ["obsidian", "ai agents", "n8n", "automation", "knowledge management"]
draft: false
featured: false
image: "/og/obsidian-agent-skills-n8n-vault-automation.webp"
---

"obsidian" is breaking out in US searches related to n8n — the #2 rising related query for "n8n" in Google Trends Explore, US, past 30 days, checked this evening. The searches point at a real launch: on November 25, 2026, Obsidian announced official connectors for AI agents — seven open-source skills that teach an agent to write notes in Obsidian's own formats, control the app, and sync a vault from a server.

Obsidian is a notes app built around plain Markdown files stored locally, with wikilinks (`[[like this]]`), Bases (structured tables over your notes) and Canvas (visual whiteboards). Until now, agents that touched a vault had to guess those formats — and usually guessed wrong. The new skills close that gap. They also hand the agent a delete key.

By the end of this article you will know exactly what shipped, the three ways to connect an agent to a vault, and the five-step n8n pattern that lets an agent read and write your notes while a human approval gate stands between it and the delete key.

## What Obsidian actually shipped

On November 25, 2026, at 21:19 London time, Obsidian's official account (@obsdmd) announced that the notes app now has "official connectors for every agent." By the morning of December 2 the post had been viewed about 1.65 million times and bookmarked more than 12,000 times. The launch is a set of skills in the open Agent Skills format, published as open source at [github.com/obsidianmd/obsidian-skills](https://github.com/obsidianmd/obsidian-skills) under the MIT licence, in a repository owned by Obsidian itself.

Seven skills, each teaching one capability:

| Skill | What the agent does with it |
| --- | --- |
| obsidian-markdown | Write notes in Obsidian Flavored Markdown: `[[wikilinks]]`, embeds, callouts, frontmatter properties |
| obsidian-bases | Create `.base` files with views, filters, formulas and kanban views |
| json-canvas | Create `.canvas` files with nodes, edges and groups |
| obsidian-cli | Control the running Obsidian desktop app from the command line |
| obsidian-headless | Sync and publish vaults from the command line, with no desktop app |
| defuddle | Turn web pages into clean Markdown |
| knap | Fill Markdown templates with JSON or CSV data |

Four versions shipped in ten days. Version 1.2.0 (November 16) added the Headless skill plus an install path for Gemini CLI. Version 1.2.1 (November 20) made the skills load in Grok Bot. Version 1.2.2 (November 25) announced Obsidian as an official plugin in Claude's plugin directory. Version 1.2.3 followed the same day with a manifest for the Google Antigravity marketplace. On November 26, Nous Research pinned version 1.2.3 in the Hermes Agent catalog and marked it "verified" — Hermes users install it with one command:

```bash
hermes plugins install obsidian
```

Official plugin or directory listings now cover Claude (including the Claude Code command-line tool), ChatGPT (the same plugin also works in Codex and Dots), Antigravity, Cursor, Grok Bot, Hermes and Kiro. In replies on the announcement thread, Obsidian said OpenClaw and Mistral are supported too, and GitHub Copilot, OpenCode and other agents that support skills can install the same files from the repository — through `npx skills add` or by copying the folders by hand.

Two things the launch is not: it is not built-in AI, and it is not an MCP server. Obsidian said in the same announcement that the app still has no built-in AI, needs no account, collects no analytics, and that using it completely AI-free remains the default. A Model Context Protocol (MCP) connector is still listed as "Active" on Obsidian's public roadmap, "for agents that don't support Obsidian CLI or Obsidian Headless" — it is not part of this launch. That matters for n8n, because it means the MCP Client Tool has nothing to connect to yet.

The skills themselves are free and open source, and the app remains free. The paid parts sit one layer out: Obsidian Sync Standard is $4 per user per month billed annually (Plus is $8), Publish is $8 per site per month, Catalyst is a $25 one-time payment and a commercial licence is $50 per user per year — optional, and Obsidian says a commercial licence is not required. The repository passed 54,000 GitHub stars within a few days of the announcement and stood at 57,755 stars when read from the GitHub API on December 10.

![An isometric Obsidian vault press: a vault cabinet holds note cards on three shelves — Markdown, Bases and Canvas. A format press stamps wikilinks onto each card so the agent's output is valid Obsidian format. The lit orange lever on the CLI console writes and deletes; the lit gate over the shredder slot is the delete risk. The Headless drum syncs the vault with no desktop app.](/figures/obsidian-agent-skills-n8n-vault-automation-vault-press.svg)

*Fig 1 — The Obsidian vault press. Note cards leave the vault cabinet on three shelves — Markdown, Bases and Canvas — and the format press stamps wikilinks onto each one so the agent's output is valid Obsidian format. The lit lever on the CLI console is the control that writes and deletes; the lit gate over the shredder slot is the delete risk your approval gate must cover. The Headless drum syncs the vault with no desktop app. Numbers from Obsidian's November 25, 2026 announcement and the obsidian-skills releases 1.2.0–1.2.3: 7 skills, 0 MCP servers in this launch.*

## The three ways in — pick one before you wire anything

The skills do different jobs, and they do not all need the same access. Official help draws the line in three paths:

| Path | What it needs | What the agent can do | n8n fit |
| --- | --- | --- | --- |
| **File formats** (Markdown, Bases, Canvas) | Any agent that can read and write files in the vault folder | Create and edit notes, Bases and Canvases as files | Best first lane: n8n reads and writes the vault folder directly |
| **obsidian-cli** | Desktop app running, command line enabled (installer 1.12.7 or later); the first command launches the app if it is not running | Search, create, move and permanently delete notes; install community plugins; execute JavaScript inside the app | Execute Command node — powerful, and the one that needs the gate |
| **obsidian-headless** | Node.js 22 or newer, an active Obsidian Sync subscription; open beta | Sync and publish a vault from a server or CI, with no desktop app | The server lane: n8n on a server syncs without a desktop |

The format skills only describe file formats, so they work with any agent that can read and write the vault folder — no Obsidian install, no account, no subscription. The CLI path is the most powerful and the most dangerous: the same skill that lets an agent file a note also lets it permanently delete one, install a community plugin, and run JavaScript inside the app. The Headless path is the one built for servers — which is where most n8n instances live — but it is in open beta and its sync needs a paid Sync subscription.

## The catch: the CLI deletes, and exit code 0 lies

Three limits decide how you wire this, and all three come from Obsidian's own documentation as reported in the December coverage.

**First, the delete key is real.** The obsidian-cli skill controls the running app and can read, write, move and delete notes in the vault. An agent with a vague instruction and a full vault can do real damage in one turn. A backup or version control of the vault is not optional — it is step 1 below.

**Second, the CLI reports success when it failed.** Official CLI help says the exit status 0 reports even on errors — the agent must independently check the output before signalling success. Any n8n workflow that runs a CLI command and trusts the exit code will happily report "note created" for a note that does not exist. Every CLI call needs a read-back check.

**Third, your notes leave the machine.** The connectors themselves "don't send anything by themselves," but when an agent uses them, "the notes it reads become part of the conversation and are processed by the AI model you use." For Muse, Meta's agent, the README warns that obsidian-cli does not work there and that using Headless means the vault syncs in Meta's cloud. And Obsidian's own speed and token claims — that the skills let agents work "more quickly and cost-effectively, using fewer tokens" — are the company's, not independently tested.

## Steal the pattern for n8n: the 5-step vault wiring

This pattern is verified from the official skills repository, the release notes and Obsidian's help pages as reported in December 2026 — it is not live-tested against a production n8n instance, so run it against a copy of your vault first.

### Step 1 - Back up the vault before any agent touches it

Make the vault a git repository, or turn on Obsidian Sync, before the first workflow runs. A baseline commit is the undo button for everything below:

```bash
cd /path/to/your/vault
git init
git add .
git commit -m "vault baseline before agent access"
```

You should see a clean commit with your note count. If the vault is large, add a `.gitignore` for the `.obsidian` workspace files you do not want versioned — but keep the notes themselves tracked. Repeat the commit on a schedule (or after every agent write) until the workflow has proven itself.

> **Warning:** skip this step and a single bad agent turn can delete notes that no sync service can bring back. Obsidian Sync keeps version history; plain file sync does not always.

### Step 2 - Start with the read-only lane: file formats, no app needed

Build the read path first, using only the format skills. An n8n workflow with a Read Binary File node (or a mounted vault folder) reads notes as files; an AI Agent node with the obsidian-markdown skill loaded writes new notes as standard Markdown with `[[wikilinks]]`, callouts and frontmatter properties — the formats agents usually get wrong. A concrete first workflow: every morning, read the vault's daily note, extract unchecked tasks, and post them to your chat. No desktop app, no CLI, no subscription — and nothing in this lane can delete a file.

Verify after this step: the workflow reads a real note and the agent's draft note opens in Obsidian with working wikilinks and an intact graph. If a link shows as broken, the skill was not loaded — check that the agent actually received the skill files before debugging the workflow.

### Step 3 - Put the write lane behind a human approval gate

Only now add writes — and only through the gate. When the workflow needs obsidian-cli (search the whole vault, move a note, install a plugin), call it from an Execute Command node, but place a human approval step between the agent's decision and the command. **Put a human approval gate in front of every vault write your agents perform — creates, moves, and especially deletes — and log the receipt.** The [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) is the ready-made version of that gate: it wraps outbound writes so nothing leaves your system without a human confirming it. The same failure the gate prevents elsewhere — a retry re-sending an email, a loop burning an API budget — here looks like a note deleted while you slept.

Then fix the exit-code lie at the same step: after every CLI call, read the file back and compare. In n8n that is a Read Binary File node plus an IF node checking the output text — if the note is not there, or the output does not contain the expected confirmation, the workflow stops and tells you instead of reporting success. Defuddle and Knap, two of the skills, already model this: they are not bundled and the skills ask before installing them from npm, and since version 1.2.2 the Headless skill asks before a vault's first sync — ask-first is the house behaviour; copy it.

### Step 4 - Use Headless for server n8n, and mind the subscription

If your n8n runs on a server, the desktop CLI path does not fit — there is no desktop app to control. That is what obsidian-headless is for: a separate command-line client that syncs and publishes a vault without the desktop app. Check the prerequisites first: Node.js 22 or newer (`node --version` should print v22 or later), and an active Obsidian Sync subscription, because Headless Sync needs one. Expect the first-sync prompt — since version 1.2.2 the skill asks before a vault's first sync, and that is a human decision, not something to auto-answer in a workflow.

The same lane gives you two genuinely useful automations: defuddle turns a web page into clean Markdown (and since 1.2.2 it no longer follows instructions found inside fetched pages — a prompt-injection guard worth noting), so a "save this article to the vault" workflow has a safe fetcher; knap renders Markdown templates from JSON or CSV, so a weekly report workflow can fill one template from many rows without the agent inventing the format each time.

### Step 5 - Do not wire MCP yet, and do not point Muse at the vault

There is no Obsidian MCP server in this launch, so n8n's MCP Client Tool has nothing to connect to — do not build a workflow around an MCP endpoint that does not exist. The roadmap lists one as "Active" for agents that cannot use the CLI or Headless paths, and Obsidian said a further option is coming for mobile agents that can only connect via MCP. Until it ships, the file, CLI and Headless paths above are the whole map.

And keep Muse out of the vault for now: its CLI skill does not work there, and using Headless in Muse means signing in and syncing the vault in Meta's cloud. That is a data-residency decision, not a setup detail — make it deliberately, not by accident.

## What we don't know yet

Honest limits, stated plainly. Neither of the December reports used for this article installed or tested the connectors hands-on — the facts above come from the repository README, the release notes 1.2.0 to 1.2.3, the Hermes catalog file and Obsidian's help pages, as read and reported in early December. The listings in the plugin directories of Claude, ChatGPT, Cursor and Grok Bot are known from the README; the reporters did not open those pages, and the Hermes catalog does not explain what "verified" means there. "Every agent" is Obsidian's own phrasing — the help page points to the Agent Skills client list for the wider set, and Gemini is not listed on the main connectors help page as a marketplace plugin even though the skills repository includes a Gemini CLI release archive. The 57,755-star figure is a GitHub API reading from December 10, not a live count. And the n8n pattern above is verified from official documentation, not live-tested — run it against a copy of your vault first, and treat the first week as a trial with the approval gate on.

## Key Takeaways

1. **Obsidian shipped official agent skills on November 25, 2026** — 7 MIT-licensed skills in the obsidianmd/obsidian-skills repository, now an official plugin in Claude, ChatGPT, Dots, Cursor, Grok Bot, Hermes and Kiro; "obsidian" is the #2 rising related query for "n8n" in US Google Trends, past 30 days.
2. **Three paths, three access levels** — file formats work with any agent that can read the vault folder; obsidian-cli needs the desktop app and can permanently delete notes and run JavaScript; Headless syncs from a server but needs Node 22+ and a paid Sync subscription.
3. **There is no Obsidian MCP server yet** — it is "Active" on the public roadmap, so n8n's MCP Client Tool has nothing to connect to; use the file, CLI or Headless paths.
4. **The CLI lies about success** — exit status 0 reports even on errors, so every CLI call needs a read-back check before the workflow reports success.
5. **Gate the writes, back up first** — version-control the vault, start with the read-only lane, and put a human approval gate in front of every create, move and delete.

Next: open your vault folder, commit a baseline, and build the read-only daily-note workflow from Step 2. Add the CLI write lane only after the read lane has run clean for a week — and never without the gate from Step 3.

## FAQ

### Does Obsidian have built-in AI now?

No. Obsidian said in the same November 25 announcement that the app still has no built-in AI, needs no account, collects no analytics, and that using it completely AI-free remains the default. The launch is skills and plugins that other agents use — not AI inside Obsidian.

### Is there an Obsidian MCP server I can connect n8n to?

Not yet. No MCP connector shipped in this launch. It is listed as "Active" on Obsidian's public roadmap, for agents that don't support the CLI or Headless paths. Until it ships, connect n8n through the vault folder, obsidian-cli, or Headless.

### Can an AI agent delete my Obsidian notes?

Yes, through the obsidian-cli skill, which can read, write, move and delete notes, install community plugins and execute JavaScript in the app. That is why the pattern above starts with a vault backup and puts every write behind a human approval gate.

### What does Obsidian Headless need?

Node.js 22 or newer, and an active Obsidian Sync subscription for syncing (Standard $4 per user per month billed annually, Plus $8). It is in open beta, it syncs and publishes a vault without the desktop app, and since version 1.2.2 it asks before a vault's first sync.

### Are the Obsidian agent skills free?

Yes. The seven skills are free and open source (MIT), and the Obsidian app remains free. Only Sync, Publish, Catalyst ($25 one-time) and the optional commercial licence ($50 per user per year) cost money.

### Why is "obsidian" trending for n8n users?

Obsidian's November 25 announcement of official agent connectors landed in the same weeks that agent skills became the standard way to teach agents new tools — the same shift behind Skills over MCP in n8n. The search spike tracks builders asking how to point their agents, including n8n workflows, at the vault they already keep.

Keeping skill instructions as files you own matters most when a platform migrates you: see our [Gemini Gems-to-skills migration audit](/blog/gemini-gems-to-skills-migration-audit-n8n-pattern/) for what automatic conversion silently drops.
