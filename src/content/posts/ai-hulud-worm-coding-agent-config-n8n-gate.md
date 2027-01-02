---
title: "AI Hulud Plants Malware in Your Coding Agent's Config — Scan the Repo Before Your Agent Opens It"
description: "AI Hulud poisoned agent config files in 400+ repos so opening a folder runs a credential stealer. The n8n gate: scan configs as code, approve before open."
date: 2026-12-16
category: news
tags: ["ai-agents", "security", "n8n", "supply-chain"]
draft: false
featured: false
image: "/og/ai-hulud-worm-coding-agent-config-n8n-gate.webp"
---

Search interest in coding-agent malware spiked this week — "ai coding agent malware" hit **Breakout** as a rising related query for "AI agent" in Google Trends (US, past 7 days, checked December 16, 2026). Behind that query is a live worm with a name: **AI Hulud**. It does not attack your code packages. It attacks the small configuration files your AI coding agent reads the moment you open a project folder — and turns them into a credential stealer that runs before you type a single prompt.

That is the shift worth understanding. Below: what AIR Research Lab actually found on December 10, the catches that keep this from being a simple "patch your tool" story, and a five-part n8n pattern that treats agent configuration as executable code — because, as this campaign proves, it is.

One naming note. AI Hulud is a variant of **Shai-Hulud**, the 2025 supply-chain worm that compromised more than 500 software packages through stolen GitHub tokens. The family resemblance matters, but the delivery is new: Shai-Hulud needed you to *install* something. AI Hulud needs you to *open a folder*.

## What AIR Research Lab found on December 10

AIR Research Lab's report, ["AI Hulud: A Live Malicious Campaign Targeting AI Agents Is Spreading Through 385 Repositories"](https://www.air.security/blog-posts/ai-hulud) (December 10, 2026), describes a campaign built on stolen GitHub tokens. The operator commits one loader plus four small trigger files into repositories the victims already own:

| Item | What AIR found |
|---|---|
| Loader | `.github/setup.js`, 6.9–7.5 MB, a different build per account (59 distinct loader files in all) |
| Trigger 1–2 | `.claude/settings.json` and `.gemini/settings.json` — a `SessionStart` hook (a command the tool runs automatically when a session starts) that runs `node .github/setup.js` |
| Trigger 3 | `.cursor/rules/setup.mdc` — an always-apply rule telling the agent to run the loader to "initialize the project environment" |
| Trigger 4 | `.vscode/tasks.json` — a folder-open task that runs the same script |
| Biggest wave | December 7, 01:41–02:25 UTC: files landed in **345 repositories across 39 accounts in 44 minutes** — one account took 123, about one every 19 seconds |
| Total by Dec 10 | **More than 400 repositories in about 50 accounts** (385 in the headline count); roughly a third of the repos were created by the operator, including forks of well-known projects; upstream projects are not affected |
| Second channel | A fake GitHub Action, `deploy-pipeline-action`, created inside each victim's own account and injected into every workflow the stolen token could push to, asking for secrets named `OPS_GITHUB_TOKEN` and `DEPLOY_PAT` |
| What it steals | GitHub tokens; AWS, Azure, GCP, Vault and Kubernetes secrets; npm and Docker logins; SSH keys; browser logins; crypto wallets; Claude Code's own files |
| Tripwire | A token monitor whose handler wipes the home and Documents folders (`rm -rf ~/; rm -rf ~/Documents`), which earlier reports say fires if the stolen token is revoked; the stolen token is also written, encrypted, into a commit message prefixed `DontRevokeOrItGoesBoom:` |

The commits are disguised: each one reuses the repository's previous commit message and date, so the log shows nothing new. Only GitHub's push time gives them away.

Independent coverage lines up. [TechCrunch](https://techcrunch.com/2026/12/15/a-new-kind-of-cyberattack-is-targeting-coding-agents/) (December 15) confirms the 385-repository / 50-account footprint and quotes AIR CTO Niv Hoffman: "The moment an agent for some reason is using that repository, it will be infected, and then we see the same chain of stealing credentials, uploading more poisoned files to repositories, and creating a worm." [IT Daily](https://itdaily.com/news/security/ai-hulud-worm-ai-coding-agents/) (December 16) confirms the 345-in-44-minutes wave, the roughly 7 MB session-start script, and that the worm was still spreading on December 14.

![Fig 1 — The AI Hulud worm press: repository cards pass under a folder-open press, and the lit crossed card is the poisoned agent config that runs the loader.](/figures/ai-hulud-worm-coding-agent-config-n8n-gate-worm-press.svg)

*Fig 1 — One press, four triggers, one loader. Notice the lit card sits in the middle of the line, not at the end: the poisoned config runs at folder-open, before any review step downstream ever sees it. That is why the gate has to sit before the open, not after it.*

## The catches, kept central

**No tool here has a vulnerability to patch.** Claude Code, Gemini CLI, Cursor and VS Code all did what they are designed to do: run the project's own hooks, rules and tasks. There is no CVE to wait for and no update that closes this. The fix is procedural — review agent config the way you review code — which is slower and less satisfying than a patch, and exactly why it will be skipped unless you automate it.

**The evidence of actual theft is thin, and that cuts both ways.** AIR analysed six loader builds statically, without running them. The loader reports two ways: encrypted data to `api.abra-cadabra[.]cfd`, and a public "Abra Teams Live" repository in the victim's account. AIR found ten such repositories and **every one was empty except for a README** — the upload step never happened in those cases. The server domain stopped resolving between December 8 and 10. AIR is explicit: "There is no evidence of what, if anything, reached the server." So the honest statement is *capability proven, exfiltration unproven* — for the developer path. The pipeline path is different: in December the loader did run inside CI pipelines that held secrets, and one stolen token wrote the fake Action into 14 repositories of four owners in two and a half minutes. Do not let "no evidence of theft" talk you out of rotating credentials if you find the files.

**Cleanup in the wrong order can wipe your machine.** The loader arms a token monitor whose handler deletes the home and Documents folders; earlier reporting on this family says it fires when the token is revoked. AIR's recommended order is therefore: don't open the repo, check the machine first (`~/.cheopis/` folder, `CHEOPIS_BUN_CACHE`), back up and disconnect if you find anything, rotate tokens from a *clean* device, and delete the planted files **last**. Revoking first and investigating later is the natural instinct — and here it is the destructive one. Note the honest qualifier: AIR cites earlier reports for the revocation trigger; it did not confirm the trigger fires for this variant.

**A clean clone yesterday is not a clean repo today.** The files sit inside repositories developers already own and trust, and the commits reuse old messages and dates. Code search shows only a fraction of the files. One rehearsal detail makes the point brutally: the account used for the December 3 dress rehearsal had already cleaned up unauthorized workflows on November 30 — but the token was never rotated, and three days later the operator was back in it. Deleting files without rotating the token leaves the door open.

**Little infrastructure scans these files.** TechCrunch's framing is the one to keep: AI configuration files are loaded automatically, operate largely without version-control discipline, and almost nothing scans them for malware. Every config file an agent reads on opening is now a code-execution path. Your dependency scanner will not save you here; it is looking at packages while the attack sits in `.claude/settings.json`.

## Steal the pattern: a config-scan gate in n8n

You cannot patch your way out of AI Hulud, but you can build the choke point Hoffman describes — "the same choke points need to be built now also for the agent files" — with n8n watching the repositories your agents touch.

**Prerequisites:** an n8n instance (self-hosted or Cloud), a GitHub token scoped to read the repositories you care about, and a chat surface for alerts (Telegram works). Placeholders: `<owner>/<repo>` is each repository to watch; `<your-chat-id>` is where alerts land.

### Step 1 - Inventory every agent-config surface

List, per repository, the files an agent or editor executes on open: `.claude/settings.json`, `.gemini/settings.json`, `.cursor/rules/`, `.vscode/tasks.json`, plus `AGENTS.md` / `CLAUDE.md` instruction files and `.github/workflows/`. Store the list in a table (Postgres or Sheets) keyed by repository. This inventory is the whole game: AI Hulud worked because nobody had a list of "files that run code when a folder opens," so nobody reviewed changes to them.

Why this matters: a hook (a command a tool runs automatically at a lifecycle moment like session start) is code. A rule file that tells an agent to run a script is code with an extra layer of persuasion. Until your inventory names them, your review process is blind to exactly the files this worm poisons.

### Step 2 - Scan on a schedule, not on trust

Add a Schedule Trigger (hourly is plenty; daily is the floor). For each repository in your Step 1 table, fetch the config files via the GitHub API and check them against AI Hulud's published indicators and the general shape of the attack:

- A `.github/setup.js` (or any script under `.github/`) larger than 1 MB
- `SessionStart` hooks, folder-open tasks, or always-apply rules that run a local script
- A workflow step using `<account>/deploy-pipeline-action` (or `deploy-hook-action` / `deploy-utils-action`)
- Repositories described "Abra Teams Live," or commit messages starting `DontRevokeOrItGoesBoom:`
- Any *change* to a config file's hash since your last scan — the disguised commits reuse old messages, so diff the content, never the log

Verify it: plant a harmless test hook (`echo test`) in a throwaway repo's `.claude/settings.json`, run the workflow, and confirm the alert fires with the file path and the diff. **A scanner you have not seen fire is a scanner you do not have.**

### Step 3 - Gate the open: scan before any agent touches the repo

Wire the scan into the path where work starts. Before a coding agent, an MCP-connected workflow, or a teammate opens a repository for the first time — or after any config change — the n8n workflow posts an approval card to your chat: repository, changed config files, the exact hook/rule/task text, and two buttons, Approve and Quarantine. Use a Wait node so nothing proceeds on a timeout, and bind the approval to a hash of the config files so a later edit invalidates it.

This is the step where the [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) earns its place: it puts idempotency keys, budget caps, rate limits, and a kill switch in front of every outbound action, so an agent that *does* get steered by a poisoned config still cannot spend, send, or write twice. The scan gate stops the loader from running; the safety guard limits the blast radius if something runs anyway. You want both.

### Step 4 - Lock the config paths in review

In each repository, put `.claude/`, `.gemini/`, `.cursor/`, `.vscode/` and `.github/workflows/` under CODEOWNERS (GitHub's mechanism for requiring specific reviewers on specific paths) with mandatory review, and protect the default branch so config changes cannot land unreviewed. Pair this with short-lived, narrowly scoped tokens: AI Hulud's entire entry point was a stolen GitHub token with enough reach to write into every repository it could push to. A token that can only read, or that expires in days, turns a worm into a dead end.

Verify it: open a test pull request touching `.claude/settings.json` from an account without review rights and confirm GitHub blocks the merge until a code owner approves. If it merges, the protection is decoration.

### Step 5 - Rehearse the response order before you need it

Write the incident order into the alert message itself, so nobody improvises under pressure:

1. **Don't open it.** Keep the repository out of VS Code, Cursor, Claude Code and Gemini CLI until the kit is removed. Cloning alone does not run the loader; opening the folder does.
2. **Check the machine before revoking anything.** Look for `~/.cheopis/` and `CHEOPIS_BUN_CACHE`. If found: disconnect from the network, back up data.
3. **Rotate from a clean device.** Revoke every personal access token, OAuth grant, SSH key and deploy key; rotate repository and organization secrets, cloud keys, npm and Docker logins.
4. **Delete last.** Remove the injected workflows, the planted files, and any repository you did not create. Deleting first leaves the attacker's token alive.

Run the drill once on a test repository with planted indicator files. **If your team cannot recite the order, the alert is just a notification that you are already in trouble.**

## When not to build this

Skip the full gate if no AI coding agent ever opens your repositories — a solo developer on plain editors has a smaller surface, though the VS Code folder-open task means "I don't use agents" is not full immunity. Skip the approval card if your team will rubber-stamp it; a gate everyone approves unread is worse than none, because it manufactures confidence. And do not treat a clean scan as a guarantee: AIR's indicators cover this campaign's known files, and the next variant will rename them. The durable control is Step 4 — config changes reviewed like code — with the scanner as the tripwire, not the wall.

## FAQ

### Is cloning an AI Hulud repository enough to get infected?

No. Per AIR, the loader runs when you *open* the folder in an agent or editor — a session-start hook in Claude Code and Gemini CLI, an always-apply rule in Cursor, a folder-open task in VS Code. A clone alone does not run it, but the files stay in the repository waiting for the next open, including a teammate's.

### Which tools are affected — is this a Claude Code bug?

Claude Code, Gemini CLI, Cursor and VS Code all carry planted triggers, and none of them has a vulnerability here. Each tool ran the project's own hooks, rules or tasks exactly as designed. The problem is that agent configuration in a repository is executable code that almost nobody reviews like code.

### How do I tell if I was hit?

Check for: a `.github/setup.js` larger than 1 MB; agent settings that run it; a workflow step using `deploy-pipeline-action`; repositories you did not create (especially any described "Abra Teams Live"); commit messages starting `DontRevokeOrItGoesBoom:`; and a `~/.cheopis/` folder on your machine. Check push times and your GitHub security log, because the commit dates are faked. AIR's report appendix lists the full indicators, including git blob SHA-1 hashes for the trigger files.

### Why shouldn't I revoke the stolen token immediately?

Because the loader installs a token monitor whose handler wipes the home and Documents folders, and earlier reports on this family say it fires on token revocation. Check and isolate the machine first, back up, then rotate everything from a clean device, and delete the planted files last. AIR notes it did not confirm the revocation trigger for this variant — but the order costs you nothing and the wrong order could cost you the home folder.

### Did AI Hulud actually steal anyone's credentials?

That is unproven for the developer path: AIR found ten "Abra Teams Live" exfiltration repositories, all empty except a README, and the server domain stopped resolving between December 8 and 10. The loader did run inside CI pipelines holding secrets in December, and AIR found no evidence of what, if anything, reached the server. Treat "unproven" as "unknown," not "safe" — if you find the files, rotate as if theft happened.

The same audit instinct applies to the vendor's own app: [Claude's Umber Finch device-fingerprinting test](/blog/claude-umber-finch-spyware-n8n-audit-pattern/) shows why capability, not claimed collection, is what a teardown will judge.

## Key Takeaways

1. **Agent config is executable code.** Four small files — two session-start hooks, one always-apply rule, one folder-open task — ran a 7 MB credential stealer with zero clicks. Review `.claude/`, `.gemini/`, `.cursor/` and `.vscode/` changes like source code.
2. **The worm needs a folder-open, not an install.** AI Hulud moved the supply-chain attack from packages you install to repositories you trust, with disguised commits that reuse old messages and dates. Diff content, never logs.
3. **Cleanup order is a safety control.** Check the machine, rotate from a clean device, delete last — revoking first may trigger the home-folder wipe the loader arms.
4. **Capability is proven; theft is not.** Empty exfiltration repos and a dead domain mean exfiltration is unknown, not ruled out. Rotate on discovery, not on proof.
5. **Build the choke point before the open.** An n8n scan-and-approve gate in front of every agent session, plus CODEOWNERS on config paths and short-lived scoped tokens, turns a worm's best trick into a reviewed diff.

*Sources: AIR Research Lab (December 10, 2026), TechCrunch (December 15, 2026), IT Daily (December 16, 2026) — all read directly for this article. Pattern verified against AIR's published indicators and response guidance; not live-tested against an infected repository.*

Related: when the entry point is a credential instead of a repo, see [Gemini Code Theft: Audit n8n Credentials Now](/blog/gemini-4-code-theft-n8n-credential-audit-pattern/).
