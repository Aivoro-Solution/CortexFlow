---
title: "Fix n8n \"Unrecognized Node Type: executeCommand\" After the 2.0 Upgrade"
description: "n8n 2.0+ fails with 'Unrecognized node type: n8n-nodes-base.executeCommand'? The node is excluded by default. Re-enable it with NODES_EXCLUDE."
date: 2026-12-03
category: automation
tags: ["n8n", "error-fix", "self-hosting", "execute-command"]
draft: false
featured: false
image: "/og/fix-n8n-execute-command-unrecognized-node-type.webp"
---

Your workflow worked yesterday. You upgraded n8n — or imported the workflow into a fresh instance — and now it dies before a single node runs, with `Unrecognized node type: n8n-nodes-base.executeCommand`. Nothing in the workflow changed; n8n 2.0 stopped loading that node by default. By the end of this post you will know why the error mentions a node type that clearly exists, how to bring the node back on a self-hosted instance, and what to do on n8n Cloud, where there is no switch to flip.

Quick definitions: the **Execute Command node** runs a shell command on the machine where n8n itself runs. `NODES_EXCLUDE` is an n8n environment variable listing node types n8n should not load at startup. That second sentence is the whole bug.

## The symptom: the workflow fails before any node runs

The reported case (n8n 2.46, default settings) is a simple workflow — a Manual Trigger feeding an Execute Command node running `ffmpeg -version`. Executing it fails immediately:

```
Error executing workflow. See log messages for details.
Execution error:
====================================
Unrecognized node type: n8n-nodes-base.executeCommand
UnrecognizedNodeTypeError: Unrecognized node type: n8n-nodes-base.executeCommand
```

Two details matter. First, the failure happens while n8n is still *building* the workflow — no node executes, no command runs. Second, the node is also missing from the editor's node panel, as if it had been uninstalled. Both point the same way: this instance never loaded the node, so as far as n8n is concerned the type does not exist.

## The root cause: n8n 2.0 excludes Execute Command by default

The official [n8n v2.0 breaking changes](https://docs.n8n.io/2-0-breaking-changes/) page states it plainly: n8n disables the `ExecuteCommand` and `LocalFileTrigger` nodes by default because they pose security risks — they let workflow authors run arbitrary commands and access the file system. The mechanism is `NODES_EXCLUDE`, whose default value now lists both node types:

```bash
NODES_EXCLUDE='["n8n-nodes-base.executeCommand", "n8n-nodes-base.localFileTrigger"]'
```

An excluded node is never loaded, so any workflow referencing it fails with exactly the error above. The docs' migration path is equally direct: if you need these nodes, remove them from the disabled list by updating `NODES_EXCLUDE` — for example `NODES_EXCLUDE="[]"` to enable all nodes, or remove only the specific nodes you need.

That last option is the one to take. You almost certainly need Execute Command back; you rarely need Local File Trigger back too, and every node you re-enable is attack surface you chose on purpose.

![Anatomy figure: the excluded-slot gate](/figures/fix-n8n-execute-command-unrecognized-node-type-excluded-slot.svg)

*Figure 1 — The excluded-slot gate as a machine: a node block reaches the registry gate, but two node types are excluded by default in n8n 2.0, so the Execute Command block stops before loading. Notice the lit orange stamp — removing `executeCommand` from `NODES_EXCLUDE` and restarting is what lets the block dock. Readout: 2 excluded by default, remove 1, restart.*

## Pick your fix

| Fix | What changes | Trade-off |
|---|---|---|
| **A. Re-enable only Execute Command (preferred)** | `NODES_EXCLUDE` keeps `localFileTrigger` excluded; the node loads again | Every workflow author on the instance gets a shell on the n8n host |
| **B. Enable everything** | `NODES_EXCLUDE="[]"` | Also re-enables Local File Trigger — broader than needed |
| **C. Replace the shell step (Cloud, or shared instances)** | An HTTP Request node calls a service that does the work | You run or pay for that service; no shell on the n8n host |

Fix A is two lines and a restart. Fix C is the only option on n8n Cloud, where Execute Command is not available at all and environment variables are not yours to set.

## Step 1 - Re-enable Execute Command with NODES_EXCLUDE

On a self-hosted instance, set `NODES_EXCLUDE` to a list that no longer contains `n8n-nodes-base.executeCommand`. The narrowest version keeps Local File Trigger off:

```bash
NODES_EXCLUDE='["n8n-nodes-base.localFileTrigger"]'
```

Where you set it depends on how you run n8n:

- **Docker Compose:** add it under `environment:` for the n8n service in your compose file, then recreate the container:

```bash
docker compose up -d
```

- **Plain Docker:** pass it on the run command with `-e NODES_EXCLUDE='["n8n-nodes-base.localFileTrigger"]'` and recreate the container.
- **npm / direct process:** export it in the shell or service unit that starts n8n, then restart the process.

Two things to get right. The value is a JSON-style list inside quotes — keep the inner double quotes and the square brackets exactly as shown, or n8n will not parse the list. And a restart is mandatory: node loading happens at startup, so editing the variable on a running instance changes nothing until n8n restarts.

> **Warning:** Re-enabling Execute Command gives every user who can edit workflows a shell on the machine running n8n, with n8n's own permissions. On a single-user instance that is usually an acceptable, deliberate trade. On a shared or client instance, prefer Fix C and keep the node off.

## Step 2 - Verify the node loads and the workflow runs

Restart n8n, open the editor, and check two things. The Execute Command node should be back in the node panel, and your workflow should execute past the point where it previously died.

Run the workflow with a harmless command first — `echo ok` or, if your workflow uses ffmpeg, `ffmpeg -version`. You should see the command's output and an exit code of 0 in the node's output. That confirms the node type loads and the workflow builds.

If the workflow now runs but the node reports something like `/bin/sh: 1: ffmpeg: not found`, you have cleared this bug and hit the next one: the node runs commands in n8n's own environment, and the binary is not installed there. Install it where n8n runs — on the host for npm installs, or by extending the Docker image for container installs. Our guide to [running Python and FFmpeg inside dockerized n8n](/blog/run-python-ffmpeg-dockerized-n8n/) covers the custom-image route step by step.

## Step 3 - On n8n Cloud, replace the shell step

n8n Cloud does not offer Execute Command, and there is no environment variable to change — Fix A and B do not exist there. The working pattern is to move the command out of n8n: run the tool (ffmpeg, a script, a converter) in a small service you control, and call it from an HTTP Request node with the inputs in the request body and the result in the response.

The same pattern is worth considering on self-hosted instances with multiple workflow authors. The shell then lives in a service whose only job is that one task, instead of inside the automation platform that holds everyone's credentials.

## Prevent it next time

Three habits keep this class of failure from surprising you again:

1. **Read the breaking-changes page before a major upgrade.** This change was documented in the v2.0 breaking changes before release; the error only looks mysterious if the upgrade happened without that page. For the current major, our [n8n 3.0 breaking changes guide](/blog/n8n-3-breaking-changes/) is the checklist to run through before upgrading.
2. **Set `NODES_EXCLUDE` explicitly instead of inheriting the default.** An explicit value in your compose file or service unit records which nodes you deliberately allow, so a future default change cannot silently remove a node your workflows need — or silently restore one you wanted off.
3. **Pin your n8n version and upgrade deliberately.** A floating `latest` tag turns every restart into a potential breaking-change event. Pin, read the changelog, then move.

## FAQ

### Why does the error say "unrecognized" when the node clearly exists?

Because on your instance it does not — yet. Excluded nodes are never loaded at startup, so when n8n builds a workflow that references `n8n-nodes-base.executeCommand`, the type is absent from its registry and it reports the type as unrecognized. Removing the node from `NODES_EXCLUDE` and restarting loads it again. Do not confuse this with a built-in node whose class fails to load at all — the [FTP node "Class could not be found" failure on 1.123.105/106](/blog/fix-n8n-ftp-node-class-could-not-be-found/) is a packaging bug where the module throws during loading, and no environment variable fixes that one; only a version move does.

### Is `NODES_EXCLUDE="[]"` safe?

It enables every node, including Local File Trigger. It works, but it is broader than most people need. Prefer listing only what stays off — `NODES_EXCLUDE='["n8n-nodes-base.localFileTrigger"]'` — so the nodes you re-enable are a deliberate choice.

### The node is back, but my command says "not found". Is that the same bug?

No — that is progress. The node loaded and ran; the binary it calls (ffmpeg, python3, a CLI tool) is not installed in the environment where n8n runs. Install it on the host or in a custom Docker image, as covered in Step 2.

## Key Takeaways

1. **n8n 2.0 disables Execute Command by default** through `NODES_EXCLUDE`, so workflows using it fail with "Unrecognized node type" before any node runs.
2. **The fix is one variable and a restart:** `NODES_EXCLUDE='["n8n-nodes-base.localFileTrigger"]'` re-enables Execute Command while keeping the file trigger off.
3. **"Command not found" after the fix is a different problem** — the binary must exist where n8n runs.
4. **On n8n Cloud there is no switch** — replace the shell step with an HTTP Request to a service you control.
5. **Re-enabling the node is a security decision,** not just a config change: every workflow author gains a shell on the n8n host.

Still on 1.x? The Python Code node there has its own host-command flaw — see [fixing the n8n 1.x Python Code node host command flaw](/blog/fix-n8n-1x-python-code-node-host-commands/) before 1.x support ends January 31, 2027.

Next: if your Execute Command step runs ffmpeg or Python inside Docker, work through [running Python and FFmpeg inside dockerized n8n](/blog/run-python-ffmpeg-dockerized-n8n/) — it builds the custom image this fix assumes.
