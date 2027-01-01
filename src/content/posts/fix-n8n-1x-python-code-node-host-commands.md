---
title: "Fix n8n 1.x Python Code Node Host Command Flaw"
description: "On n8n 1.x, the Pyodide Python Code node can run host commands. Disable Python, switch to native task runners, or move to 2.x before support ends Jan 31."
date: 2027-01-01
category: automation
tags: ["n8n", "error-fix", "security", "python", "self-hosting"]
draft: false
featured: false
image: "/og/fix-n8n-1x-python-code-node-host-commands.webp"
---

If you still run n8n 1.x, set `N8N_PYTHON_ENABLED=false` today unless you have already switched Python to the native task runner: the legacy Pyodide Python in the Code node has a sandbox bypass, [GHSA-62r4-hw23-cc8v](https://github.com/n8n-io/n8n/security/advisories/GHSA-62r4-hw23-cc8v), that lets anyone who can create or modify a workflow execute arbitrary commands on the host with the n8n process's privileges. Updating within 1.x does not remove it — the safe Python implementation became the default only in n8n 2.0.0, and [1.x support ends January 31, 2027](https://blog.n8n.io/n8n-v3-is-here/), so this month is the window to close it for good. Patching the rest of December's flaws, covered in [the December 23 security update guide](/blog/fix-n8n-security-update-dec-23-2026-patch/), does not close this one.

Quick definitions: **Pyodide** is CPython compiled to WebAssembly — it was n8n's Python engine from 1.0, with no real Python executable. A **task runner** is a separate process that executes Code node scripts away from the main n8n process. **Native Python** is the task-runner-based Python that arrived as an option in 1.111.0 and became the default in 2.0.0, where Pyodide was removed entirely.

## Am I affected?

You are affected if you run n8n 1.x with Python enabled in the Code node and have not enabled the native runner. The advisory is precise about the attacker: an authenticated user with permission to create or modify workflows — not an anonymous visitor, and not someone who only runs workflows. On a solo instance where you are the only editor, the practical risk is far lower; on a shared instance with members, agencies or clients editing workflows, treat it as host access waiting to be used.

Check your version and your current Python mode before changing anything:

```bash
# Docker
docker exec <your-n8n-container> n8n --version

# Is the native runner configured? (empty output = still on Pyodide)
docker exec <your-n8n-container> printenv N8N_NATIVE_PYTHON_RUNNER N8N_RUNNERS_ENABLED N8N_PYTHON_ENABLED
```

You should see a 1.x version and, if the second command prints nothing, you are on the vulnerable default. This is the same family of surprise as [the Execute Command node disappearing after the 2.0 upgrade](/blog/fix-n8n-execute-command-unrecognized-node-type/): code execution in n8n is powerful by design, so where it runs matters as much as whether it runs.

![Fig 1 — The sandbox press: three lit orange plates are the three exits from the Pyodide flaw — disable Python, enable the native task runner, or move to 2.x. Notice the stamp head above them: the January 31, 2027 end of 1.x support is what makes waiting the one option that expires.](/figures/fix-n8n-1x-python-code-node-host-commands-sandbox-press.svg)

## Why doesn't updating 1.x fix it?

Because there is no patched Pyodide to update to. The advisory's "patch" is a different engine: native Python in task runners, optional from 1.111.0 and default from 2.0.0, with Pyodide removed in 2.0. So the newest 1.x still ships the vulnerable engine as its default Python — the fix is a configuration change now and a major-version move this month, not a patch release.

That distinction matters after December: the [CVE-2026-159204 host-header leak](/blog/fix-n8n-cve-2026-159204-host-headers-leak/) and the seven December 23 flaws all closed with a version bump on your line. This one does not, which is exactly why it is easy to miss while feeling fully patched.

## How do I fix it step by step?

Pick one of the three exits, in this order of effort. The first takes one environment variable and a restart:

1. **Disable Python (fastest).** Set `N8N_PYTHON_ENABLED=false` (available since 1.104.0) in your Compose file or service environment, then recreate the container — editing the file alone does not change a running process:

```bash
docker compose up -d --force-recreate n8n
```

JavaScript in the Code node keeps working; only Python steps stop. Audit first if you are unsure whether anything uses Python: export workflows and grep for the Python language setting before you flip it in production.

2. **Or disable the whole Code node**, if nobody should run code at all: `NODES_EXCLUDE=["n8n-nodes-base.code"]`, then restart. Note the exact quoting — this variable takes a JSON array as a string, and a malformed value can stop n8n from starting cleanly.

3. **Or switch to native Python on 1.x** (1.111.0+), if Python steps must keep running. The advisory names two variables, and the docs' external-mode setup adds the broker settings around them:

```yaml
# n8n service environment
- N8N_RUNNERS_ENABLED=true
- N8N_RUNNERS_MODE=external
- N8N_RUNNERS_BROKER_LISTEN_ADDRESS=0.0.0.0
- N8N_RUNNERS_AUTH_TOKEN=<a-long-random-secret>
- N8N_NATIVE_PYTHON_RUNNER=true
```

```yaml
# sidecar service: image version must match your n8n image
task-runners:
  image: n8nio/runners:1.123.112
  environment:
    - N8N_RUNNERS_TASK_BROKER_URI=http://n8n-main:5679
    - N8N_RUNNERS_AUTH_TOKEN=<the-same-secret>
```

Here's what each key does: `N8N_RUNNERS_ENABLED=true` turns task runners on (required on 1.x, deprecated from 2.0); `N8N_NATIVE_PYTHON_RUNNER=true` routes Python to the native runner instead of Pyodide; external mode runs code in the sidecar container rather than as a child of n8n; the broker address and shared token let the two containers talk. In queue mode, every worker needs its own sidecar.

> **Warning:** Native Python is a breaking change for scripts. It supports only `_items` / `_item`, requires bracket access (`item["json"]["field"]`, not dot access), and only imports libraries the runners image includes and allowlists. Test your Python steps on a copy before switching production.

4. **Verify.** Re-run the `printenv` check, open a workflow with a Python Code node, and confirm the behaviour you chose: Python unavailable, or the step running under the native runner. Then run one important production workflow end to end.

If you want the next advisory to find you instead, our [n8n Security Advisory Triage template](/templates/n8n-security-advisory-triage/) checks new GitHub advisories against your version daily and alerts on the ones that affect you.

## What is the permanent fix before January 31?

Move to 2.x in January, because 1.x support ends January 31, 2027 and there is no direct 1.x-to-3.x path — you go through 2.x, which keeps getting security fixes until at least December 1, 2027. On 2.x the native runner is the default and Pyodide is gone, so the flaw's engine no longer exists on your instance.

Do it in the order n8n recommends: update to the latest 1.x first and back up the database and encryption key, upgrade to the latest 2.x, open **Settings > Migration Report** (available from 2.39), fix what it flags, test on staging, then production. Our [n8n v3 migration drift auditor template](/templates/n8n-v3-migration-drift-auditor/) helps track what changed between versions once you are on 2.x and looking at 3.x, and the [n8n 3.0 breaking changes guide](/blog/n8n-3-breaking-changes/) covers the step after that. One honest limit: this guide follows the advisory and docs as of January 1, 2027; it cannot tell you whether anyone already used the bypass on your instance — only your member list, workflow history and host logs can speak to that.

## How do I prevent the next sandbox surprise?

Treat "who can edit a workflow" as "who can run code", because in n8n those are nearly the same permission. Concretely: keep workflow-editing rights to people you would trust with a shell, run task runners in external mode in production, pin exact versions instead of floating tags, and put the January 31 date on a calendar with an owner — an end-of-support deadline only helps if someone is assigned to beat it.

## FAQ

### Does updating to the latest 1.x fix the Python flaw?

No. The newest 1.x closes December's patchable flaws, but its default Python is still Pyodide, which is the vulnerable engine. You must disable Python, enable the native task runner, or move to 2.x where native Python is the default and Pyodide is removed.

### Will disabling Python break my JavaScript Code nodes?

No. `N8N_PYTHON_ENABLED=false` disables only Python support in the Code node; JavaScript steps keep running. Workflows whose Code nodes are set to Python will fail at that step, so grep your exported workflows for Python steps before flipping it in production.

### Is a solo self-hosted instance at risk?

Much less: the advisory requires an authenticated user who can create or modify workflows. If you are the only editor and your account is secured, there is no second person to exploit it. The January 31, 2027 support deadline still applies, so plan the 2.x move anyway.

### Can I jump straight from 1.x to 3.x?

No — n8n states there is no direct path from 1.x to 3.x. Upgrade to 2.x first, clear the Migration Report there, and only then move to 3.x, remembering that the 3.x move is one-way and rollback means restoring your backup.

## Key Takeaways

1. **The Pyodide Python in n8n 1.x lets workflow editors run host commands** — updating within 1.x does not remove it.
2. **Fastest fix:** `N8N_PYTHON_ENABLED=false` and restart; JavaScript Code nodes are unaffected.
3. **Keep Python safely on 1.x** with the native task runner (`N8N_RUNNERS_ENABLED=true` + `N8N_NATIVE_PYTHON_RUNNER=true`, external sidecar, matching image versions) — and test scripts, because native Python changes the syntax rules.
4. **Permanent fix:** move to 2.x before 1.x support ends January 31, 2027; there is no direct 1.x-to-3.x path.

Next step: run the version and `printenv` checks above on your instance today, pick your exit, and put the 2.x upgrade on the January calendar while there is still a month of support left.
