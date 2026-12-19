---
title: "n8n v3 Is Now the Default — Run This Upgrade Checklist Before 3.4.1 Touches Production"
description: "\"n8n v3\" is rising in Trends. v3 became the default on Dec 1; pin 2.x, run the Migration Report, back up, and upgrade one-way safely."
date: 2026-12-06
category: automation
tags: ["n8n", "n8n v3", "upgrade", "migration", "self-hosting", "ai agents"]
draft: false
featured: false
image: "/og/n8n-v3-stable-default-upgrade-checklist-341.webp"
---

"n8n v3" is a rising related query for "n8n" in Google Trends Explore (US, past 7 days, +250%, checked December 6, 2026), and it is Breakout in the US past-30-days view. The dated event behind the searches is simple: n8n v3 became the default version on December 1, 2026, and n8n announced the stable state on December 2, 2026.

That matters because the risk changed. During the beta, v3 was a choice you made on purpose. Now a self-hosted instance that follows the `latest` or `stable` Docker tag can pull v3 as part of a routine update, while n8n Cloud still leaves the major-version move to you. The upgrade is one-way, so the safe move is not "upgrade now" or "wait forever." It is: pin first if you auto-update, run the Migration Report, fix what it flags, back up, rehearse on staging, then upgrade production once.

By the end of this checklist you will know which version line you are on, whether your workflows are ready for 3.x, and which December additions need a manual check even if the report looks clean.

## What changed on December 1

[n8n's December 2 announcement](https://blog.n8n.io/n8n-v3-is-here/) says version 3.4.1 is the first stable release of n8n v3. As of December 1, v3 is the default on n8n Cloud, Docker Hub, and GitHub. Version 2.x moves into maintenance, and 1.x support ends on January 31, 2027.

| Version line | Status on December 6, 2026 | What it means for you |
| --- | --- | --- |
| 3.x | Stable; new features ship here | The target line, but only after the report and backup are done |
| 2.x | Maintenance; security and critical bug fixes | Supported until at least December 1, 2027 |
| 1.x | Support ending | Upgrade to 2.x first; there is no direct 1.x to 3.x path |

The important operational detail is the Docker tag behavior. n8n says the `latest` and `stable` tags now point to v3. If your self-hosted deployment updates automatically, pin a 2.x version until your Migration Report is clean. Cloud is different: n8n Cloud does not move you between major versions automatically.

**Prerequisites:** admin access to your n8n instance, a backup location you can restore from, a test or staging instance for the first 3.x boot, and Docker-based deployment if you self-host. The Migration Report is available under **Settings > Migration Report** on version 2.39 or later; the latest 2.x has the newest report.

**Example terminology:** `<pinned-2x-tag>` is the exact 2.x image tag you already run or the latest 2.x tag you choose after testing; `<backup-path>` is the folder or object-storage location for your full backup; `<staging-url>` is the editor URL of your non-production instance.

## Step 1 - Pin 2.x before anything updates itself

Start by removing the surprise. On n8n Cloud, do nothing yet: Cloud updates stay within your major version until you choose v3. On self-hosted Docker, check whether your deployment follows `latest` or `stable`. Those tags now point to v3, so replace them with an explicit 2.x tag until the report is clean.

```yaml
services:
  n8n:
    image: docker.n8n.io/n8nio/n8n:<pinned-2x-tag>
```

The `image` line is the whole point of this step. It turns version selection into a reviewed change instead of a side effect of the next pull. Keep the rest of your Compose file unchanged for now; changing deployment shape and major version in the same move makes failures harder to assign.

You should see: your deployment config names an explicit 2.x tag, and a routine restart still boots the same 2.x instance.

## Step 2 - Update to the latest 2.x and open the Migration Report

Next, update within 2.x first. The [v3.0 Migration Tool docs](https://docs.n8n.io/changelog/v30-migration-tool) describe the report as a scan of the workflows and instance settings that n8n 3.0 changes. Open **Settings > Migration Report** and read both tabs: **Workflow issues** and **Instance issues**.

Permissions matter here. Instance owners and admins see every workflow and the Instance issues tab. Other users see only workflows they can edit, so an empty report for a non-admin is not proof that the instance is ready. Use **Export CSV** if you need to share the work list; the export includes the workflows and issues visible in the report.

You should see: a compatibility summary, a last-updated time for the full scan, and either a concrete issue list or empty Workflow and Instance tabs. If both tabs are empty, still read the breaking-changes additions in Step 4 before upgrading.

![Anatomy figure: the migration gate](/figures/n8n-v3-stable-default-upgrade-checklist-341-migration-gate.svg)

*Figure 1 — The migration gate: a 2.x workflow carriage rolls toward an inspection gantry whose five paddles are the Migration Report impact levels. Notice the vault beside the rails: the full backup comes before the lit one-way pawl. The readout carries the real numbers: December 1, 2026, v3.4.1, 5 impact levels, and a 1-way upgrade.*

## Step 3 - Fix impact levels in order, then refresh

Work the report by impact, not by whichever workflow is easiest. The report uses five levels: **Upgrade blocked**, **Executions will fail**, **Executions might fail**, **Behavior changes**, and **Capability removed**. Fix the first two groups before anything else, because they decide whether the instance starts and whether workflows run after the upgrade.

For issues n8n can migrate automatically, use **Migrate** on one workflow or select several and use the bulk action bar. The docs are explicit about the safety boundary: n8n saves the migrated result as a new workflow version, and a published workflow keeps running its current version until you publish the new one. Test migrated workflows before publishing them; automatic migration covers node changes, not whether the output still matches your expectation.

Use **Notify owners** when the fix belongs to someone else, and **Mark won't fix** only for workflows you truly plan to leave behind. A workflow that has not run in over 12 months may be offered as a won't-fix candidate, but that is an ownership decision, not a cleanup shortcut.

You should see: after fixes, an owner or admin selects **Refresh**, the full scan reruns, and no unresolved issues remain. The compatibility count should match the total workflow count in the report.

## Step 4 - Manually check the December additions

The stable announcement added a few items that deserve a direct check. The full list is in the [v3.0 breaking changes docs](https://docs.n8n.io/changelog/v30-breaking-changes), and our earlier [n8n 3.0 breaking-changes checklist](/blog/n8n-3-breaking-changes/) covers the beta-era list. For the December stable move, check these first:

- **AI Transform nodes are not converted during the upgrade.** Migrate them to Code nodes from the Migration Report before upgrading. If an AI Transform node never generated code, replace it with a Code node by hand.
- **Some published workflows will not activate.** Workflows that still use a removed node do not activate when 3.0 starts, so their triggers stop firing until fixed.
- **Slack Trigger workflows need a signing secret.** Add the secret to the Slack API credential before upgrading; otherwise already published Slack Trigger workflows do not activate after the upgrade.
- **A Content Security Policy is enforced by default.** This matters if your reverse proxy injects scripts or sets its own `Content-Security-Policy` header. Remove proxy-injected scripts and conflicting headers before the upgrade, or set the CSP variables deliberately.
- **Older AI Agent versions have no automatic migration.** AI Agent node versions below version 2 and the older agent modes do not map cleanly to the current node. Update those workflows to the latest AI Agent node and review behavior afterward.

Two configuration changes also catch production instances: the Code task runner timeout default drops from 300 seconds to 60 seconds, and unverified community packages are off by default. If a Code task legitimately runs longer than a minute, set `N8N_RUNNERS_TASK_TIMEOUT` explicitly. If you depend on unverified community nodes, either move to verified nodes or set `N8N_UNVERIFIED_PACKAGES_ENABLED=true` as a conscious exception.

You should see: every flagged workflow either migrated and tested, marked won't fix by its owner, or left on a pinned 2.x instance with a named reason.

## Step 5 - Back up, rehearse on staging, then upgrade

Take a full backup before the production move. n8n is blunt about the reason: moving to 3.x is one way, and going back means restoring your backup. If you are still on 1.x, upgrade to 2.x first, run the report there, and only then plan 3.x.

Self-hosted instances must be on Docker-based deployment for 3.0; npm and `npx n8n` installs are no longer supported. If that is your starting point, do the deployment move separately first. Our [npm-to-Docker migration guide](/blog/n8n-npm-to-docker-migration/) keeps the data folder and encryption key intact before the major-version jump.

Upgrade staging first. Boot it on 3.x, open the editor, run one scheduled workflow, run one webhook workflow, and run one AI Agent workflow end to end. Check that published workflows activate, especially Slack Trigger workflows and any workflow that used a removed node before migration.

You should see: staging starts on 3.x, the editor loads, triggers fire, and the test workflows produce the same business result they produced on 2.x.

## Step 6 - Verify production like a release, not a restart

After the production upgrade, verify the things users notice. Confirm the editor loads, one scheduled workflow fires on time, one webhook receives a test event, and one agent workflow completes with the expected output. If you use Chat Hub, remember that 3.0 turns it off by default; re-enable it only as a 3.x bridge by adding `chat-hub` to `N8N_ENABLED_MODULES`, knowing n8n 4.0 removes the feature.

Watch the first day for behavior changes the report could only flag, not prove: multi-output nodes with **Always Output Data**, Gmail Trigger workflows below version 1.4, custom chat clients on the Chat Trigger WebSocket, and Compression workflows that decompress archives above 256 MiB or 1,000 entries. These are not reasons to avoid v3. They are reasons to keep the backup and the staging notes close until the first full business cycle passes.

**Limit:** this checklist is pattern-verified from n8n's official December 2 announcement and current v3.0 docs, not live-tested against your instance. The Migration Report is necessary, but n8n still tells you to review breaking changes the tool cannot detect. Our [n8n v3 Migration Drift Auditor template](/templates/n8n-v3-migration-drift-auditor/) automates that second look, auditing every workflow for removed node versions and silent trigger changes and drafting a fix plan per finding. Treat a clean report as permission to rehearse, not as proof that production is safe.

## FAQ

### Do I have to upgrade to n8n v3 right now?

No. Version 2.x keeps receiving security and critical bug fixes until at least December 1, 2027. The reason to run the report now is that `latest` and `stable` already point to v3 for self-hosted Docker users who auto-update.

### Will n8n Cloud upgrade me automatically?

No. n8n Cloud updates stay within your major version, and you choose when to move to v3. The automatic-tag risk is mainly for self-hosted deployments that follow `latest` or `stable`.

### Can I roll back from 3.x to 2.x?

No. Moving to 3.x is one way. Going back means restoring the full backup you took before the upgrade, which is why the backup and staging rehearsal come before production.

### What if the Migration Report is empty?

Check both tabs as an instance owner or admin. If Workflow issues and Instance issues are both empty, the tool found nothing to fix, but you should still review the v3.0 breaking changes for items the tool cannot detect.

### I am still on n8n 1.x. What should I do?

Upgrade to 2.x first, then run the Migration Report and plan 3.x. Support for 1.x ends on January 31, 2027, and there is no direct 1.x to 3.x path.

## Key Takeaways

1. **The trend is tied to a real default flip** — "n8n v3" rose +250% in the US past 7 days after v3 became the default on December 1, 2026.
2. **Pin before you report** — self-hosted `latest` and `stable` tags now point to v3, so explicit 2.x tags prevent a surprise major upgrade.
3. **The Migration Report is the gate** — run it on the latest 2.x, fix by impact level, refresh, and test migrated workflows before publishing them.
4. **December added manual checks** — AI Transform conversion, Slack signing secrets, CSP enforcement, and older AI Agent versions need direct attention.
5. **Rollback means restore** — back up fully, rehearse on staging, and only then move production to 3.x.

Next: pin your self-hosted image tag today, update to the latest 2.x, and export the Migration Report CSV. If the report is clean, spend the saved time on the staging rehearsal instead of skipping it.
