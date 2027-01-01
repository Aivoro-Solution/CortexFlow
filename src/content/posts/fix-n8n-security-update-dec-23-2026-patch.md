---
title: "Fix n8n Dec 23 Security Flaws: Patch to 3.7.5 / 2.50.19"
description: "n8n fixed 7 flaws on Dec 23, 2026, 5 High. Self-hosted? Patch to 3.7.5, 2.50.19 or 1.123.112 now, or lock down members until you can."
date: 2026-12-31
category: automation
tags: ["n8n", "error-fix", "security", "self-hosting", "docker"]
draft: false
featured: false
image: "/og/fix-n8n-security-update-dec-23-2026-patch.webp"
---

If you self-host n8n, patch it today: the December 23, 2026 security update fixes seven flaws — five rated High — in n8n **3.7.5** (stable), **3.8.1** (beta), **2.50.19** (2.x) and **1.123.112** (1.x), and anything below those versions on its line is exposed. n8n Cloud instances are patched automatically, so this is a self-hosted problem only. The update was announced in the [n8n community security post of December 23, 2026](https://community.n8n.io/t/security-update-23-december-2026/339735), with one GitHub advisory per flaw.

Quick definitions: a **GHSA** is a GitHub Security Advisory, the public record of a vulnerability and its fixed versions. A **member** here means any signed-in n8n user who can create or run workflows — most of these flaws need that much access, not an anonymous internet attacker. The **encryption key** is the single instance key that protects every credential you have saved in n8n.

This is the second December batch in a row. If you patched for [the December 10 prototype-pollution and credential-XSS update](/blog/fix-n8n-prototype-pollution-credential-xss-patch-dec-10/) and stopped there, you are still below the fixed versions for this one — December 10's 3.6.1 / 2.50.9 / 1.123.106 do not cover December 23.

## Which version do I need to be on?

You need to be at or above the fixed version for your release line: 1.123.112 on 1.x, 2.50.19 on 2.x, 3.7.5 on the 3.x stable line, or 3.8.1 on the 3.8 beta line. Newer patches on the same line also count. Check what you actually run before assuming:

```bash
# npm install
n8n --version

# Docker
docker exec <your-n8n-container> n8n --version
```

You should see a version at or above your line's fixed version. If you pin an image tag in `docker-compose.yml`, check that tag too — it is what comes back after the next recreate, even if the running container is newer. Queue mode adds one more trap: the main instance, every worker and any webhook processors must all move together, or the unpatched worker keeps the hole open.

> **Warning:** Do not judge this update by its changelog. Security fixes are listed in the advisories, not as changelog headlines, so a quiet-looking patch release can still be the one that closes a High flaw.

## What are the seven flaws, in plain terms?

Five are High and two are Medium, and the pattern to notice is that ordinary workflow-building access was enough to reach the host or other people's secrets. Here is the full set, with the advisory for each:

| Severity | Advisory | What it allowed |
|---|---|---|
| High | [GHSA-35pc-7m6h-6c56](https://github.com/n8n-io/n8n/security/advisories/GHSA-35pc-7m6h-6c56) | Binary data in expressions exposed main-process memory |
| High | [GHSA-p92p-r46p-g8gw](https://github.com/n8n-io/n8n/security/advisories/GHSA-p92p-r46p-g8gw) | Disabling community packages did not stop installation or loading |
| High | GHSA-grmv-q83v-hvpr | Edit Image node color parameters allowed host code execution |
| High | GHSA-2mww-g3mx-q2gq | Code node HTTP request agent options allowed host code execution |
| High | GHSA-74cg-w924-5fhq | Onfleet node allowed code execution in the main process |
| Medium | [GHSA-w8hp-vwfm-fppx](https://github.com/n8n-io/n8n/security/advisories/GHSA-w8hp-vwfm-fppx) | MySQL SQL injection when `NO_BACKSLASH_ESCAPES` is enabled |
| Medium | GHSA-73vr-6rfj-jg48 | External-secrets project restrictions not enforced when testing or connecting credentials |

The first one deserves the most attention. When an expression — or a Merge node in Combine by SQL Query mode — read a small binary value, n8n copied the whole shared memory buffer behind that value into the sandbox instead of only the value's bytes. That buffer could hold the instance encryption key, decrypted credentials and other users' session data, and a member who could create and run workflows could use the key to sign in as the instance owner. If your instance has members you would not hand the encryption key to, this advisory alone justifies patching today.

![Fig 1 — The patch press: seven advisory plates pass under one sealing press, the five orange plates are the High flaws and the two plain plates are the Medium ones. Notice that one press stroke — one version bump per release line — seals all seven; there is no per-flaw patch to pick and choose.](/figures/fix-n8n-security-update-dec-23-2026-patch-patch-press.svg)

## Why didn't disabling community packages protect me?

Because the setting was never applied where it mattered: `N8N_COMMUNITY_PACKAGES_ENABLED=false` did not stop package installation, package updates, or loading of already-installed packages at startup, so packages on disk kept loading after a restart and the API still accepted installs. An owner or admin session could install an npm package and run its code on an instance where community packages were supposedly disabled — provided unverified packages were allowed, which was the default in 1.x and 2.x.

This is the same shape of trap as other n8n switches that look set but are not enforced, and it is why a settings audit is not a substitute for the patch. It also connects to a switch you may already rely on: if you re-enabled the Execute Command node after [it was excluded by default in n8n 2.0](/blog/fix-n8n-execute-command-unrecognized-node-type/), remember that every workflow author on that instance effectively has a shell, which raises the stakes of every member-level flaw above.

## How do I patch without breaking my instance?

Back up first, then move the whole deployment to the fixed version on your line in one go, because n8n runs pending database migrations at startup and a rollback needs a restore. The exact steps differ by install type, but the order does not: backup, bump, restart, verify.

1. **Back up the database and the encryption key.** Losing the key means losing every saved credential, patched or not. Note your current version from the check above so you know what you moved from.
2. **Docker Compose:** set the image to a fixed tag, for example `image: n8nio/n8n:3.7.5` or newer on the stable line, then pull and recreate:

```bash
docker compose pull
docker compose down
docker compose up -d
```

Pulling alone does not replace a running container — the recreate is the patch. In queue mode, apply the same tag to main, workers and webhook processors before bringing them up.

3. **npm:** install the fixed version for your line explicitly rather than trusting a dist-tag, for example `npm install -g n8n@2.50.19` or newer on 2.x, then restart the service.
4. **Verify:** run `n8n --version` (or the Docker equivalent) again and confirm the number, then run one real workflow that uses a saved credential end to end. A version string plus a working credentialed run proves both the binary and the database survived the move.

If you want the next batch to find you instead of the other way round, our [n8n Security Advisory Triage template](/templates/n8n-security-advisory-triage/) checks new GitHub advisories against your version daily and alerts on the ones that affect you.

## What if I cannot patch today?

Then shrink who can reach the flaws, because the advisories' own workarounds are all about access, not configuration magic. Restrict the instance to fully trusted users and remove workflow creation and editing rights from anyone else until you are patched — that single step blunts the binary-data, Edit Image, Code node and Onfleet flaws, which all start from building or running a workflow.

For the specific holes, the advisories name three more controls:

- Set `N8N_UNVERIFIED_PACKAGES_ENABLED=false` to refuse unverified package installs, and `N8N_COMMUNITY_PACKAGES_PREVENT_LOADING=true` plus removing unneeded community packages, so the disabled-packages flaw has nothing to load.
- If your MySQL or MariaDB server runs with `NO_BACKSLASH_ESCAPES` in `sql_mode`, remove it if you can; until then, audit active MySQL workflows for untrusted input (a webhook body is the classic route) and deactivate the risky ones. The flaw needs that server setting, so instances without it are not exposed to this one.
- For external secrets, only use providers every project member may read, and limit who can create or edit credentials, since testing or connecting a credential was the leak path.

Treat all of this as a bridge measured in days, not a fix. The advisories say the same: these workarounds do not fully remediate the risk.

## How do I stop missing these updates?

Pin exact versions, and make checking for advisories a habit with a date on it rather than a memory. December alone brought two batches — [the OAuth callback padding oracle](/blog/fix-n8n-oauth-callback-padding-oracle-patch/) was in the December 10 set — so "I patched recently" is not evidence you are current. What works: an exact image tag in Compose (never a floating `latest` you pull blindly, and never a stale pin you forget), a weekly version check against the fixed-version table above, and an alert when a new advisory lands.

One honest limit: this guide is based on the published advisories and the community post as of December 31, 2026. It does not tell you whether anyone exploited these flaws on your instance — only your own logs, member list and package inventory can speak to that, and an instance with only trusted members was at far lower risk than a shared one.

A day later, an eighth December flaw was disclosed: [CVE-2026-159204, where four AI nodes leak host headers](/blog/fix-n8n-cve-2026-159204-host-headers-leak/) — the same fixed versions above close it.

## FAQ

### I am on n8n Cloud. Do I need to do anything?

No. n8n says Cloud instances are patched automatically and no action is required. This update only requires work from self-hosted instances running below 1.123.112, 2.50.19, 3.7.5 or 3.8.1 on their respective lines. If you are not sure which you are on, the version check in this guide settles it in one command.

### I patched on December 10. Am I covered?

No. The December 10 fixes (3.6.1, 2.50.9, 1.123.106) predate these seven advisories, which were published December 23, 2026. You need the December 23 fixed versions — 3.7.5, 2.50.19, 1.123.112 or 3.8.1 beta — or any newer patch on the same line. Check your running version rather than relying on when you last upgraded.

### Does an attacker need an account for these flaws?

For the High flaws, effectively yes: they start from a member who can create or run workflows, an owner/admin session for the community-packages flaw, or credential-editing rights for the external-secrets one. That lowers the risk for a solo instance, but any instance with less-trusted members should treat this as urgent, because member access was enough to reach the host and the encryption key.

### My MySQL workflows take webhook input. Am I exposed?

Only if your MySQL or MariaDB server has `NO_BACKSLASH_ESCAPES` in its `sql_mode` — that setting is what turned escaped query values into injectable SQL. Check the server setting first. If it is on and untrusted input reaches the MySQL node, remove the setting or deactivate those workflows until you have patched to a fixed version.

## Key Takeaways

1. **Patch to your line's fixed version today** — 3.7.5 stable, 3.8.1 beta, 2.50.19 or 1.123.112; Cloud needs nothing.
2. **The binary-data flaw is the headline** — a member could read main-process memory, including the encryption key, and sign in as owner.
3. **A disabled setting is not a patch** — community packages kept installing and loading despite `N8N_COMMUNITY_PACKAGES_ENABLED=false`.
4. **If you cannot patch, restrict members first** — remove workflow-building rights from anyone not fully trusted, then apply the per-flaw controls.
5. **Verify after upgrading** — version string at or above the fixed version, plus one credentialed workflow run, on every process in queue mode.

One flaw a 1.x patch cannot close: the Pyodide Python Code node — see [fixing the n8n 1.x Python Code node host command flaw](/blog/fix-n8n-1x-python-code-node-host-commands/).

Next step: run the version check now, and if you are below your line's fixed version, schedule the backup-and-bump before you do anything else with the instance today.
