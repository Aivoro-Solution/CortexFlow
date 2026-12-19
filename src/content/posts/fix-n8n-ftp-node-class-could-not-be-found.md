---
title: "Fix n8n FTP Node 'Class Could Not Be Found' on 1.123.105 and 1.123.106"
description: "n8n 1.123.105/106 cannot load the FTP node: workflows fail to activate and schedules stop silently. Roll back to 1.123.104 or move to 2.50.9."
date: 2026-12-12
category: automation
tags: ["n8n", "error-fix", "ftp", "sftp"]
draft: false
featured: false
image: "/og/fix-n8n-ftp-node-class-could-not-be-found.webp"
---

You upgrade n8n to 1.123.106, and every workflow containing an FTP node stops activating with `Class could not be found. Please check if the class is named correctly.` Worse, published workflows with schedule triggers do not fail loudly on restart — they simply never fire again. By the end of this post you will know why only the 1.x line is broken, and the two version moves that get your FTP workflows running again.

Quick definitions: the **FTP node** is n8n's built-in node for FTP and SFTP file transfer (upload, download, list, delete). A **pnpm patch** is a small code change a project applies to a third-party package at install time. An **override** forces a dependency to resolve to a different package than the one its author asked for.

## The symptom: activation fails, schedules go silent

The failure shape is exact, and it was reported on December 11, 2026 in [GitHub issue #47301](https://github.com/n8n-io/n8n/issues/47301), with a second report the same day in [#47343](https://github.com/n8n-io/n8n/issues/47343):

1. Your instance runs n8n **1.123.105 or 1.123.106** (self-hosted or Cloud).
2. Any workflow containing an FTP node — any protocol, any operation, even disconnected or deactivated — fails to activate or run:

```text
Workflow could not be activated:
Class could not be found. Please check if the class is named correctly.
```

3. On instance start, published workflows with an FTP node are not activated, so their schedule triggers silently stop firing. The error workflow, if you have one, receives a trigger-level error with `extra.className: "Ftp"` and no message.
4. Restarting the instance does not help. The reporter lost all 5 of their published SFTP workflows when their Cloud instance moved to 1.123.106.

If a workflow with a Schedule Trigger plus an SSH node activates fine but the same shape with an FTP node does not, you are looking at this bug, not at your credentials or your server.

## The root cause: half of a two-part change shipped

The FTP client library n8n uses, `@icetee/ftp`, depended on a regex library called `xregexp`. A change titled "Remove xregexp from the FTP client" (PR #40676 on master, backported to 1.x as PR #46497) removes that dependency in two parts that only work together:

1. An override — `"@icetee/ftp>xregexp": "npm:empty-npm-package@1.0.0"` — so `xregexp` resolves to an empty package.
2. A pnpm patch, `patches/@icetee__ftp@0.3.15.patch`, which rewrites the library's parser to use native JavaScript `RegExp` instead of `xregexp`.

In the published 1.123.106 image, only part 1 is in effect. The installed package directory is `.pnpm/@icetee+ftp@0.3.15` with no patch hash in its name, and `lib/parser.js` still contains the unpatched code:

```js
var XRegExp = require('xregexp').XRegExp;   // xregexp now resolves to empty-npm-package
var REX_LISTUNIX = XRegExp.cache(...)        // -> TypeError at module load
```

So the module throws the moment n8n tries to load it:

```text
TypeError: Cannot read properties of undefined (reading 'cache')
    at Object.<anonymous> (/usr/local/lib/node_modules/n8n/node_modules/.pnpm/@icetee+ftp@0.3.15/node_modules/@icetee/ftp/lib/parser.js:8:28)
```

n8n catches that load failure and reports it as "Class could not be found" — which is why the error sounds like a naming problem when it is really a packaging problem. A team member confirmed the diagnosis in the thread: the override removes `xregexp` while the 1.x package retains unpatched `parser.js` that still calls `XRegExp.cache()`. The issue is open, tracked internally as Linear GHC-9939, with no fixed 1.x release named as of December 12, 2026.

![The missing patch: the loader gate presses the FTP module along the rail, but the patch that should travel with it never arrived, so the module throws at load](/figures/fix-n8n-ftp-node-class-could-not-be-found-missing-patch.svg)

*Fig 1 — The missing patch. Notice the two rails: the override (empty xregexp) shipped on one, while the parser patch that makes the empty package safe never arrived on the other — so the FTP module throws the moment it loads, and n8n reports "Class could not be found".*

The version picture, verified by the reporter against the official Docker images:

| Image | FTP node loads |
|---|---|
| 1.123.104 | yes |
| 1.123.105 / 1.123.106 | **no** (TypeError above) |
| 2.50.9 | yes |
| 3.5.6 | yes |

The same change on master applies the patch correctly, so the 2.x and 3.x lines are unaffected. Only the 1.x backport build is broken.

## Step 1 - Confirm it is this bug (30 seconds)

If you self-host with Docker, you can prove it without touching your running instance. This loads the FTP node module inside the published image and exits:

```bash
docker run --rm --entrypoint node docker.n8n.io/n8nio/n8n:1.123.106 \
  -e "require('/usr/local/lib/node_modules/n8n/node_modules/n8n-nodes-base/dist/nodes/Ftp/Ftp.node.js')"
```

On 1.123.105/106 this prints the `TypeError: Cannot read properties of undefined (reading 'cache')` from `@icetee/ftp/lib/parser.js:8`. Run the same command with `n8nio/n8n:1.123.104` and the module loads without error. That pair of results is the whole diagnosis.

On n8n Cloud you cannot run Docker, but you do not need to: if your instance shows 1.123.105 or 1.123.106 and FTP workflows fail with exactly this message, that is enough. If instead the error says "Unrecognized node type" and the node is missing from the editor panel entirely, the node was excluded at startup rather than failing to load — see ["Unrecognized node type: executeCommand" after the 2.0 upgrade](/blog/fix-n8n-execute-command-unrecognized-node-type/) for that mechanism and its one-variable fix.

> **Warning:** Do not delete and recreate the FTP node, re-enter credentials, or rebuild the workflow. The node class itself cannot load, so no edit inside the workflow can fix it — you would only lose your configuration. The same "node will not load" symptom has other causes for community packages — stale files in the nodes directory, for instance — covered in [n8n community node install and load errors](/blog/fix-n8n-community-node-install-errors/); those fixes apply to community nodes, not to this built-in one.

## Step 2 - Pick your version move

There is no setting, environment variable, or workflow edit that fixes this. The fix is moving off the two broken builds. You have two directions:

**Option A — Roll back to 1.123.104 (fastest, smallest change).** Pin your image tag instead of floating on latest:

```yaml
# docker-compose.yml
services:
  n8n:
    image: docker.n8n.io/n8nio/n8n:1.123.104
```

Then recreate the container (`docker compose up -d`). Your database, credentials, and workflows are untouched — this is a patch-level rollback within the same release line. This is the right move if you are on 1.x deliberately and want your schedules back today.

**Option B — Move forward to 2.50.9 or 3.5.6.** Both load the FTP node correctly. This is the better long-term move, but a major-version jump deserves a backup and a test pass over your critical workflows first — do not treat it as a hotfix you rush through at midnight. If you take the 3.x route, work through the [n8n 3.0 breaking changes](/blog/n8n-3-breaking-changes/) before the move; removed legacy nodes and tighter defaults are the usual second surprise. If you were already planning the upgrade, this bug is a reason to schedule it now rather than later.

On n8n Cloud, you cannot pin a version yourself. Check whether your workspace settings offer a version choice; if not, contact n8n support and reference issue #47301 / GHC-9939 — and until the instance moves, use the bridge in Step 3 for anything time-critical.

## Step 3 - Bridge critical transfers while you wait

If a file transfer cannot wait for the version move, route around the FTP node:

- **SFTP via SSH node:** if your server accepts SSH, the SSH node (which loads fine — the reporter verified a Schedule + SSH workflow activates) can run `scp`/`sftp` commands, provided the binary and keys exist where n8n runs.
- **HTTP upload:** if the receiving system also exposes an HTTP endpoint, an HTTP Request node with the binary data attached replaces the transfer without any file protocol.
- **Split the workflow:** move the FTP step into its own workflow so the rest of your pipeline keeps running and only the transfer step waits. Remember the bug triggers on the mere presence of an FTP node, even disconnected — so the node has to leave the workflow entirely, not just be deactivated.

These are bridges, not replacements. The FTP node itself is fine on every version except 1.123.105/106.

## Step 4 - Verify it worked

After the version move:

1. Open one affected workflow and publish/activate it. Activation should succeed with no "Class could not be found" message.
2. Run the FTP node manually once (list a directory is the cheapest test) and confirm real output.
3. Check every published workflow that contains an FTP node — because schedules stopped silently, do not assume they resumed. Re-publish any that show as inactive, and confirm the next scheduled run actually executes.
4. If you have an error workflow, confirm the trigger-level `extra.className: "Ftp"` errors have stopped.

## Prevent it next time

- **Pin your n8n image tag** (`n8n:1.123.104`, not `n8n:latest` or a floating minor tag) and upgrade deliberately, after reading the release notes. Both broken builds arrived through routine patch updates.
- **Alert on absence, not just errors.** This failure mode is silent: schedules simply stop. A heartbeat check — a workflow that pings a monitor on schedule, alerting when the ping does not arrive — catches the whole class of "workflow never activated" failures.
- **Keep an error workflow attached** to production workflows. Here it was the only place the failure surfaced at all (`extra.className: "Ftp"`), and that one field is what makes this bug searchable.

## FAQ

### Does this affect SFTP, or only plain FTP?

Both. The broken module is the shared FTP client library, so the node fails to load regardless of the protocol or operation you selected. The reporter's five dead workflows were all SFTP.

### My FTP node is deactivated and the workflow still fails. Why?

n8n loads the node class for every node present in the workflow, connected or not, active or not. A second reporter confirmed that merely adding an FTP node to the canvas prevents the whole workflow from running. Remove the node entirely, or move versions.

### Will the next 1.x patch fix it?

That is the expected path — the fix is ensuring `patches/@icetee__ftp@0.3.15.patch` is applied in the 1.x build (or restoring the dependency). As of December 12, 2026 no fixed 1.x version is named in the issue, so do not wait on an unannounced release if your schedules matter. Watch [issue #47301](https://github.com/n8n-io/n8n/issues/47301) for the fixed version, then verify with the Step 1 command before upgrading.

## Key Takeaways

1. **Only n8n 1.123.105 and 1.123.106 are broken** — the FTP node cannot load, activation fails with "Class could not be found", and schedule triggers stop silently.
2. **The cause is packaging, not your workflow:** the override that empties `xregexp` shipped in the 1.x build, but the parser patch that makes that safe did not, so `@icetee/ftp` throws at load.
3. **The fix is a version move:** roll back to 1.123.104 for the smallest change, or move to 2.50.9 / 3.5.6 where the patch applies correctly. No setting or workflow edit fixes it.
4. **Verify schedules explicitly after recovering** — silent non-activation means some workflows may still be inactive until you re-publish them.

Next step: check your instance version now. If it reads 1.123.105 or 1.123.106 and you use the FTP node anywhere, pin 1.123.104 today and plan the 2.x move on your own schedule instead of the bug's.
