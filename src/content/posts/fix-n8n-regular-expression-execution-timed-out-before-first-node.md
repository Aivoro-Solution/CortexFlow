---
title: "Fix n8n \"Regular Expression Execution Timed Out\" Aborting Before the First Node (GH #44319)"
description: "n8n aborts with 'Regular expression execution timed out' before any node runs? It is the internal 250ms safeRegex guard. Skip it with an ID expression."
date: 2026-12-03
category: automation
tags: ["n8n", "error-fix", "self-hosting", "queue-mode"]
draft: false
featured: false
image: "/og/fix-n8n-regular-expression-execution-timed-out-before-first-node.webp"
---

A production webhook execution fails, and the execution view shows almost nothing — no node ran, no output, just a failure. In the worker logs the real error is `Regular expression execution timed out`, raised before your workflow even starts. You did not write that regular expression. n8n did. By the end of this post you will know how to confirm this exact bug, apply the verified workaround that skips the failing check, and tell it apart from a timeout in a regex you actually authored.

Quick definitions: a **regular expression (regex)** is a pattern for matching text. n8n's **`safeRegex`** guard runs regex checks inside a sandboxed context with a hard time limit, so a pathological pattern cannot hang the process. That guard is doing its job — on n8n's own internal check, against a short model ID, and it occasionally kills a valid workflow instead.

## The symptom: the execution dies with empty run data

The reported case ([GitHub issue #44319](https://github.com/n8n-io/n8n/issues/44319), filed November 18, 2026) is a self-hosted queue-mode instance — separate editor, webhook, and worker containers — on n8n 2.34.6 with PostgreSQL. A production webhook execution aborted after 839 ms. `startData` and `runData` were empty and the node execution stack was empty: no workflow node ever ran.

The persisted execution error only contained the queue/Bull failure stack. The useful stack had to be recovered from the worker and webhook container logs:

```
Error: Regular expression execution timed out
  at run (n8n-workflow/src/safe-regex.ts:131:32)
  at Object.test (n8n-workflow/src/safe-regex.ts:149:11)
  at checkConditions (n8n-workflow/src/node-helpers.ts:345:20)
  at displayParameter (n8n-workflow/src/node-helpers.ts:450:24)
  at getParameterIssues (n8n-workflow/src/node-helpers.ts:1528:22)
  at WorkflowExecute.checkReadyForExecution (n8n-core/src/execution-engine/workflow-execute.ts:897:30)
```

Read that stack bottom-up: `checkReadyForExecution` is n8n's preflight — it validates node parameters *before* execution starts. Inside it, `displayParameter` checks whether a parameter should be shown, `checkConditions` evaluates a display condition, and that condition runs `safeRegex.test`. When the guard times out there, the whole execution aborts in preflight. That is why the execution view is empty: there was never anything to show.

## The root cause: a 250 ms guard on n8n's own model-name check

The installed `safe-regex.js` uses a fixed constant, `REGEX_TIMEOUT_MS = 250`, and runs the pattern with `script.runInContext(vmContext, { timeout: REGEX_TIMEOUT_MS })`. The module reads no environment variable for that timeout — there is no supported knob to raise it. The reporter checked current master and found the same constant, while being careful not to claim every newer version reproduces the failure.

The pattern that timed out is not yours. It belongs to the OpenAI Chat Model node (v1.2/v1.3) and the OpenAI text/message node (v1.8): the `reasoningEffort` / `reasoning_effort` property only appears for reasoning models, so its display condition carries a `_cnd.regex` predicate over the configured model ID:

```
(^o1([-\d]+)?$)|(^o[3-9].*)|(^gpt-5.*)
```

The input is a short, fixed model ID such as `gpt-5.4` — not message text, not a user-supplied pattern. The timeout is intermittent and the reporter has no deterministic trigger; CPU pressure on the worker (the affected worker had a 2 CPU limit, with cumulative cgroup throttling counters) is a hypothesis, explicitly not a proven diagnosis. The honest summary: a 250 ms wall-clock guard on a trivial internal check can fire when the process is briefly starved of CPU, and the failure is total — the execution aborts and the persisted error does not even name the node, property, or model being checked.

## Step 1 - Confirm you have this bug, not your own regex timeout

Before changing anything, check three things:

1. **The execution is empty.** Open the failed execution: if no node ran and `runData` is empty, the failure happened in preflight, which matches this bug. If a node did run and failed, you have a different problem.
2. **The log stack goes through `safe-regex.ts` and `node-helpers.ts`.** Search your worker logs for `Regular expression execution timed out` and confirm the frames include `displayParameter` / `checkConditions` / `checkReadyForExecution`. The persisted execution error may only show the queue stack, so the container logs are the source of truth.
3. **The workflow contains an affected model node with a fixed model ID.** An OpenAI Chat Model v1.2/v1.3 or OpenAI text/message v1.8 node whose model resource locator holds a static ID (list mode or ID mode) is the configuration the reporter identified across three real node setups.

If all three hold, you have GH #44319. If the timeout instead comes from a regex inside your own Code node or a node parameter you wrote, fix that pattern — this workaround will not help, and should not. And if nodes do run but an expression reading a node's error output returns `null` in a production webhook, that is the separate [2.46 regression where error-output expressions return null across the VM isolate boundary](/blog/fix-n8n-error-output-expression-null-2-46-regression/).

## Step 2 - Skip the internal check with an ID-mode expression

The verified workaround: switch the model resource locator to **ID mode** and set its value to an expression that returns the same constant ID:

```
={{ "gpt-5.4" }}
```

Replace `gpt-5.4` with your configured model ID, unchanged. Why this works: `displayParameter` treats expression values as unresolved, so it skips the `safeRegex.test` call entirely — the preflight never runs the model-name predicate, and the 250 ms guard has nothing to time out on. The reporter verified the path with six isolated baseline/candidate helper checks: no parameter issues on either side, and n8n's own `getSimpleParameterValue` resolved all three candidate IDs and resource locators back to their original values, with normalized node options unchanged. The model the node calls at runtime is identical; only the preflight path changes.

Apply it to every affected node in the workflow — each static model locator is its own preflight regex call. Then re-run the workflow (or wait for the next webhook) and confirm the execution proceeds past preflight into actual node runs.

> **Warning:** This workaround verifies the skip path, not the root cause, and not sustained production effectiveness — the reporter states both limits explicitly. It removes one known trigger (the model-name predicate on static IDs). If timeouts recur from a different internal check, you will see the same symptom with a different property in the stack.

## Step 3 - Reduce the odds while you wait for a fix

There is no environment variable for the 250 ms timeout, so do not go hunting for one. What you can do:

- **Give queue workers CPU headroom.** The guard is wall-clock, so a worker pinned at its CPU limit is exactly where a trivial check can exceed 250 ms. The reporter's worker was limited to 2 CPU with throttling counters present. Raising worker CPU or reducing parallel load does not fix the bug, but it makes the intermittent trigger rarer. Treat this as risk reduction, not a cure — the correlation is unproven.
- **Alert on empty executions.** A failed execution with no run data is this bug's fingerprint. An error workflow or log alert keyed on `Regular expression execution timed out` in worker logs catches it even though the persisted execution error hides the cause.
- **Track the issue, not a version guess.** GH #44319 asks maintainers to confirm a tracked fix or supported mitigation for this internal preflight path. A related draft refactor, PR #38490, separates user regex patterns from n8n's own but explicitly does not change default engine behavior, so it is not a confirmed fix. Upgrade when a release actually addresses the preflight path — and re-test before removing the expression workaround.

## Verify it worked

Send a test webhook (or execute the workflow manually) and check two things. The execution should show node runs with real output instead of an empty failure, and the worker logs should show no new `Regular expression execution timed out` stack through `safe-regex.ts`. Because the original failure is intermittent, one green run proves the workaround path, not permanence — watch the next several production executions before calling it settled.

## Prevent it next time

1. **Prefer expression IDs for model locators in production workflows** on affected node versions. It costs nothing at runtime and keeps static-ID preflight regex checks out of the execution path.
2. **Keep worker CPU headroom in queue mode.** Wall-clock guards across the platform assume the process gets scheduled promptly; a throttled worker turns trivial checks into failures. The same expression-engine overhead can also show up as [alternating webhook latency spikes from VM isolate cold starts](/blog/fix-n8n-webhook-vm-isolate-latency/) rather than a timeout.
3. **Log the stack, not just the status.** The persisted execution error dropped the useful frames. Shipping worker logs somewhere searchable is what made this bug diagnosable at all.

## FAQ

### Is there an environment variable to raise the 250 ms timeout?

No. The installed `safe-regex.js` hardcodes `REGEX_TIMEOUT_MS = 250` and reads no environment variable for it, and the reporter found the same constant on current master. The expression workaround in Step 2 is the supported-by-evidence path today.

### Does the expression change which model gets called?

No. The expression returns the same constant ID, and the reporter's checks confirmed n8n resolves it back to the original value with node options unchanged. The only difference is that preflight treats the value as unresolved and skips the regex predicate.

### My timeout comes from a regex in my own Code node. Is this the same bug?

No. This bug is specifically n8n's internal `displayOptions` validation aborting in preflight with empty run data. A timeout from your own pattern means the pattern or its input needs work — simplify the regex, bound the input, or move the matching into a Code node with explicit limits.

### Which versions are affected?

The reporter reproduced the path on n8n 2.34.6 (queue mode, Docker Swarm, PostgreSQL) and found the 250 ms constant still present on master, but did not reproduce a production failure on the latest release and does not claim every newer version is affected. If your logs show the Step 1 stack, treat your version as affected regardless of the number.

## Key Takeaways

1. **The abort happens in preflight, not in your workflow** — empty `runData` plus a `safe-regex.ts` → `displayParameter` → `checkReadyForExecution` stack is the fingerprint (GH #44319).
2. **The 250 ms `safeRegex` guard is hardcoded** — no environment variable raises it, and the pattern that times out is n8n's own model-name predicate on a short static ID.
3. **The workaround is an ID-mode expression returning the same model ID** — `={{ "gpt-5.4" }}` makes preflight skip the regex call while the runtime model stays identical.
4. **CPU headroom reduces the odds but is unproven as a cause** — treat it as risk reduction while you track the issue for a real preflight fix.

Next: if your queue-mode workers are also where executions silently stall, read our guide to [fixing a parent execution stuck on "Waiting" after a sub-workflow finishes](/blog/fix-n8n-parent-execution-stuck-waiting-sub-workflow/) — a different queue-mode failure with the same empty-execution feel.
