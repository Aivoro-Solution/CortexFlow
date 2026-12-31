---
title: "Fix n8n Prototype Pollution and Credential XSS: Patch to 2.50.9 / 3.5.6"
description: "n8n's Dec 10, 2026 update fixes 2 High flaws: prototype pollution to host code execution and stored XSS in credentials. Patch versions and audit steps."
date: 2026-12-10
category: automation
tags: ["n8n", "error-fix", "security", "prototype-pollution", "xss"]
draft: false
featured: false
image: "/og/fix-n8n-prototype-pollution-credential-xss-patch-dec-10.webp"
---

If you self-host n8n and other people have logins on it, patch today. n8n's [security update of December 10, 2026](https://community.n8n.io/t/security-update-10-december-2026/335101) fixes eight advisories, including two rated High: a prototype pollution flaw that lets a member who can create and run workflows execute code on the n8n host, and a stored cross-site scripting (XSS) flaw hidden in a shared credential. By the end of this post you will know which version your branch needs, why the 1.x line is only half-covered, and how to audit your workflows while the upgrade runs.

Quick definitions: **prototype pollution** means writing to `Object.prototype` — the shared parent object behind almost every object in a Node.js process — so one workflow changes behavior for the whole instance. **Stored XSS** means a script saved in one place (here, a credential field) runs later in another user's browser, with that user's session.

## The symptom: no error message, just a version number below the patch line

There is no execution error to search for. The symptom is your version. The December 10 update fixes the eight advisories in these versions:

| Your branch | Patch to | Notes |
|---|---|---|
| v1 | 1.123.106 | Fixes the prototype pollution flaw — but see the 1.x trap below |
| v2 | 2.50.9 | Fixes both High flaws |
| Stable (v3) | 3.5.6 | Fixes both High flaws |
| Beta (v3.6) | 3.6.1 | 3.6.0 is affected; do not stay on it |

n8n Cloud instances are patched automatically, with no action required. Self-hosted instances below those versions are the exposed ones, and the risk is highest where members you do not fully trust — contractors, clients, former staff — can still create workflows or credentials.

The two High advisories, verified on GitHub on December 10, 2026:

- [GHSA-wmc2-39vm-5q69](https://github.com/n8n-io/n8n/security/advisories/GHSA-wmc2-39vm-5q69) — Prototype Pollution via Item Data Paths Allows Members to Execute Code on the Host. Several data transformation nodes, including **Rename Keys, Aggregate, Edit Fields and Merge**, read and wrote nested item data paths with helpers that followed inherited object members. A member who could create and run workflows could change or delete members of built-in objects shared by the whole n8n process, such as `Object.prototype`, disrupting the entire instance or executing code on the host with the privileges of the n8n process.
- [GHSA-crff-57pm-j5ph](https://github.com/n8n-io/n8n/security/advisories/GHSA-crff-57pm-j5ph) — Stored Cross-Site Scripting via Credential Field Expressions in the Editor. The editor evaluated expressions in credential fields with an expression engine that did not sanitize escaped identifiers, so a member who could create or share a credential could store an expression that ran script in the browser of another user who opened that credential, with that user's n8n session.

The other six are Medium: Assistant browser-tool script execution (two advisories), a node icon endpoint serving non-icon files, Chat Trigger accepting unauthenticated messages to private chats in test mode, Source Control pull following symlinks outside its folder, and a padding oracle in the OAuth credential callback. One upgrade covers all eight on the v2 and v3 lines.

![The patch press: a workflow envelope passing under a raised stamp while the version dial sits below the patched line](/figures/fix-n8n-prototype-pollution-credential-xss-patch-dec-10-patch-press.svg)

*Fig 1 — The patch press. Notice the eight detents on the dial: eight advisories in one update, two of them High, all closed by a single version bump on v2/v3.*

## The root cause: everyday nodes trusted field paths, and the editor trusted credential expressions

Neither flaw needs an admin account or a public webhook. Both start from ordinary member rights.

For the prototype pollution flaw, the dangerous input is a **field path** — the nested name a Rename Keys, Aggregate, Edit Fields or Merge node writes to. The helpers behind those nodes followed inherited members instead of stopping at the item's own data, so a path naming something like `__proto__`, `constructor` or `prototype` reached the shared objects behind every item. That is why the advisory's audit step names exactly those three strings.

For the credential XSS flaw, the dangerous input is an **expression stored in a credential field**. Credentials are routinely shared inside a team, and opening one is a normal admin action. The editor's expression engine did not sanitize escaped identifiers, so the stored expression could run script in the opener's browser under the opener's session — the classic stored-XSS shape, with a credential as the carrier.

## Step 1 - Check your version before you change anything

In the editor, your version is shown under **Settings → About** (or in the version footer, depending on branch). From the shell on a Docker install:

```bash
docker compose exec -T n8n n8n --version
```

Compare it with the table above. Below 1.123.106, 2.50.9, 3.5.6 or 3.6.1 on your branch means affected. You should see a version at or above your branch's patch line after Step 2 — anything else means the upgrade did not take.

> **Warning:** the 1.x trap. The prototype pollution advisory lists 1.123.106 as fixed, but the credential XSS advisory lists only 2.50.9, 3.5.6 and 3.6.1 — there is no 1.x fix named for it. If you are on 1.x and members can create or share credentials, upgrading within 1.x does not close both High flaws; plan the move to 2.50.9 or later.

## Step 2 - Upgrade on your branch, then restart

Pin the patched version explicitly instead of floating on a tag you have not checked. For Docker Compose, set the image to the patched release for your branch and recreate:

```bash
# docker-compose.yml — set the n8n image to your branch's patch, e.g.:
#   image: docker.n8n.io/n8nio/n8n:2.50.9
docker compose pull n8n
docker compose up -d n8n
docker compose exec -T n8n n8n --version
```

For npm installs, install the patched version and restart the process:

```bash
npm install -g n8n@2.50.9
# then restart however you run n8n (systemd, pm2, etc.)
n8n --version
```

Swap `2.50.9` for `3.5.6`, `3.6.1` or `1.123.106` to match your branch. Queue-mode setups must upgrade workers and webhook processors to the same version as the main instance — a patched editor in front of unpatched workers leaves the execution path exposed. Back up the database and your `N8N_ENCRYPTION_KEY` before the upgrade, as with any n8n version change.

## Step 3 - Audit workflows and credentials while you wait

The advisories' own workarounds double as your audit checklist. They do not fully remediate the risk — only the upgrade does — but they tell you whether anyone already tried this:

1. **Restrict access first.** Limit the instance to fully trusted users; remove workflow creation/editing rights and credential creation/sharing rights from anyone not fully trusted until patched. Remove stale accounts outright.
2. **Search active workflows** that use Rename Keys, Aggregate, Edit Fields or Merge for unexpected field paths: `__proto__`, `constructor`, `prototype`. Export and grep to cover everything at once:

```bash
docker compose exec -T n8n n8n export:workflow --all > workflows.json
grep -nE '__proto__|constructor|prototype' workflows.json
```

A hit is not proof of an attack — `constructor` can appear in legitimate Code node source — but a hit inside a transformation node's field path that nobody on the team can explain is a finding. Treat it as an incident: disable the workflow and rotate the credentials stored in n8n.

3. **Do not open credentials** created or shared by users you do not fully trust until the instance is patched. That is the exact trigger for the stored XSS.

If your workflows also route alerts through an error workflow, our free [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) shows the approval-gate pattern for keeping a human in front of sensitive actions while you work through an incident.

## Step 4 - Verify the patch actually landed

Re-run the version check from Step 1 on every process — main, workers, webhook processors — and confirm each one reports the patched version or later. Then run one ordinary workflow end to end (a manual execution is enough) to confirm the instance came back healthy. You should see a successful execution on the new version; a version string alone does not prove workers restarted.

## Prevent it next time

- **Track the bi-weekly cadence.** This update is part of n8n's regular security communication; the December 10 post links an email opt-in. Self-hosted means patching is your job — put the check on a schedule, not on a scare. Our [n8n Security Advisory Triage template](/templates/n8n-security-advisory-triage/) does exactly that: it checks new advisories daily, tells you whether your version is affected, and sends a Telegram alert when a high or critical CVE lands.
- **Treat member rights as host rights until proven otherwise.** Both High flaws needed only member-level workflow or credential creation. Give those rights to people you would trust with the server, and remove them when projects end.
- **Keep one branch current.** The 1.x line got only one of the two High fixes this round. Staying on an old branch quietly narrows what "patched" means.
- **Audit on a schedule.** Re-run the export-and-grep from Step 3 monthly; it takes a minute and catches the field-path pattern whether or not a new advisory names it. While you audit, check presence guards too: `hasField()` returns true for inherited prototype names on every item, as covered in [Fix n8n hasField() Returning True for toString and constructor](/blog/fix-n8n-hasfield-prototype-names-always-true/).

## FAQ

### I am on n8n Cloud. Do I need to do anything?

No. The December 10 update states cloud instances are patched automatically and no action is required. The audit in Step 3 is still worth a minute if untrusted members had access, but the version is not yours to change.

### I upgraded to 1.123.106. Am I done?

For the prototype pollution flaw, yes. For the credential XSS flaw, the advisory names no 1.x fix — only 2.50.9, 3.5.6 and 3.6.1. If members can create or share credentials on your instance, move to a v2 or v3 patch release to close both.

### My grep found `constructor` in a workflow. Was I attacked?

Not necessarily. `constructor` appears in ordinary JavaScript and in some node parameters. The finding that matters is an unexplained `__proto__`, `constructor` or `prototype` field path inside a Rename Keys, Aggregate, Edit Fields or Merge node. If nobody can explain it, disable the workflow, keep the export as evidence, and rotate stored credentials.

### Can I just restrict users instead of upgrading?

Only as a short-term mitigation — both advisories say so explicitly. Restricting access lowers the risk; it does not remove the vulnerable code. Upgrade at the earliest convenience.

## Key Takeaways

1. **Patch today if you self-host:** 1.123.106, 2.50.9, 3.5.6 or 3.6.1 depending on branch; n8n Cloud is already patched.
2. **Two High flaws, member-level access:** prototype pollution through Rename Keys/Aggregate/Edit Fields/Merge field paths reaches host code execution; a stored credential expression runs script in another user's browser.
3. **1.x is only half-covered:** no 1.x fix is named for the credential XSS, so credential-sharing instances should move to 2.50.9+.
4. **Audit while you upgrade:** grep exported workflows for `__proto__`, `constructor`, `prototype` in transformation-node field paths, and do not open untrusted shared credentials until patched.

Next: check your version now, upgrade on your branch, and re-run the version check on every worker before you call it done. The same December batch includes an unauthenticated flaw that freezes the whole instance — see [Fix n8n CVE-2026-149417: Unclaimed WebSocket Upgrades Exhaust File Descriptors](/blog/fix-n8n-cve-2026-149417-websocket-file-descriptor-exhaustion/). One layer down, the Node.js runtime itself picked up a critical flaw on December 17 — if your instance runs Node 26, also check [Fix n8n CVE-2026-143945: JSON.parse Crash and RCE](/blog/fix-n8n-cve-2026-143945-node-json-parse/). A newer batch followed on December 23, 2026 — seven more advisories, five High — covered in [Fix n8n Dec 23 Security Flaws: Patch to 3.7.5 / 2.50.19](/blog/fix-n8n-security-update-dec-23-2026-patch/).
