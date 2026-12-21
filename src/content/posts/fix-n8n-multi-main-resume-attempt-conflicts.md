---
title: "Fix n8n Multi-Main Parent Executions Stuck 'Waiting' or Marked 'Crashed' by Resume-Attempt Conflicts"
description: "Multi-main n8n parents stay 'waiting' or get marked 'crashed' after a sub-workflow finishes. The resume-attempt race in GH #44778, and the fixes."
date: 2026-12-06
category: automation
tags: ["n8n", "error-fix", "executions", "multi-main", "wait-tracker"]
draft: false
featured: false
image: "/og/fix-n8n-multi-main-resume-attempt-conflicts.webp"
---

You run n8n in multi-main mode — several n8n main processes sharing one PostgreSQL database, with one leader running the background sweeps. A parent workflow waits for a sub-workflow, the child finishes successfully, and then the parent either sits on `waiting` forever or gets marked `crashed` even though nothing in your workflow failed. By the end of this post you will know which cross-process race does this, how to confirm it from your logs and environment, and the two changes that stop it.

Quick definitions: a **parked parent** is a parent execution that called a sub-workflow with "Wait for Sub-Workflow Completion" and is stored in the database until the child finishes. The **resume budget** is `N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS` — how many times n8n may claim that parked execution to resume it before giving up. The leader's **parked-parent sweep** is a periodic background check that looks for parked parents whose children have finished.

## The symptom: a finished child, then `waiting` or `crashed`

The setup is specific, and every part of it matters:

1. Multiple mains with PostgreSQL.
2. A parent workflow with an Execute Workflow node set to wait for sub-workflow completion.
3. A child workflow containing a Wait node, with `saveDataSuccessExecution: "none"` (Save Successful Production Executions set to "Don't Save").
4. The child finishes at the exact moment the leader's sweep is inspecting the parent, while a follower main handles the child's completion.

What you see depends on your resume budget:

- **Budget of 2:** the parent stays `waiting` and the log shows `Parent execution not claimable`. No process ever resumes it.
- **Budget of 1** (`N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS=1`): the parent is marked `crashed` with a resume-limit warning, even though the child succeeded.

This is [GitHub issue #44778](https://github.com/n8n-io/n8n/issues/44778) (reported against n8n 2.49.0, Linear GHC-9836, still open as of December 6, 2026, with no fixed release named). The reporter reproduced both gaps deterministically in a targeted integration test against the real `ExecutionRepository` and `ResumeAttemptService` on SQLite, and n8n team members confirmed the root cause in the thread. It is a sibling of the single-main race covered in [Fix n8n Parent Execution Stuck on 'Waiting' Forever After a Sub-Workflow Finishes](/blog/fix-n8n-parent-execution-stuck-waiting-sub-workflow/) — that article's PR #44765 covers local contention only, and this issue tracks the cross-process gaps it deliberately left out.

## The root cause: one `conflict` answer for two different situations

Resuming a parked parent starts with a claim: a main process atomically increments the execution's `resumeAttempts` counter, but only if the row is still `waiting` and the counter still has the value it read — a compare-and-set. The code lives in three places: `claimResumeAttempt` in `packages/@n8n/db/src/repositories/execution.repository.ts`, `claim` in `packages/cli/src/executions/resume-attempt.service.ts`, and `claimParent` in `packages/cli/src/wait-tracker.ts`.

**Gap 1 — the ambiguous conflict.** `claimResumeAttempt` returns a single `conflict` outcome for two very different cases: the row actually left `waiting` (someone else owns the resume), or the counter changed concurrently while the row is still `waiting` (nobody owns it, and retrying is safe). `ResumeAttemptService.claim` turns both into `ExecutionAlreadyResumingError` with `local: false`, and `WaitTracker.claimParent` does not retry that error. So in the second case the follower walks away from a parent that no process is resuming, and the parent stays `waiting`.

**Gap 2 — the sweep spends the budget.** The leader's parked-parent sweep takes a `resumeAttempts` slot just to inspect the parent. With a budget of 1, that inspection uses the only attempt. When the follower then claims the same parent to actually resume it, it gets `exhausted`, and `ResumeAttemptService.claim` marks the parent `crashed` — before the sweep has even released its inspection attempt.

![Isometric figure of a claim press: two levers for the leader sweep and a follower main race for the single slot on an attempt counter wheel above a parent execution card](/figures/fix-n8n-multi-main-resume-attempt-conflicts-claim-press.svg)

*Figure 1 — The claim press as a machine: two levers — the leader's parked-parent sweep and a follower main — race for the single slot on the attempt counter. Notice the lit pointer resting on the only slot: the sweep spends it just to inspect the parent, so the follower's real resume claim comes back exhausted and the parent is marked crashed. Readout: max attempts 1, sweep takes 1, follower exhausted, parent crashed.*

The team-confirmed upstream direction splits the two cases: return a distinct `version_conflict` when the row is still `waiting` so the claim can retry with backoff, and stop letting sweep inspections spend the resume budget at all (a dedicated lease instead of the counter). The reporter has implemented a proposed fix along those lines — bounded retry, a five-minute `parkedParentLeaseExpiresAt` lease released in `finally`, and a raw `ALTER TABLE` migration — and it is awaiting review before a PR, with team feedback still being folded in (retry only when the counter decreased, count expired-lease takeovers as strikes so a poison-pill parent cannot loop forever, and fence the post-inspection resume on still owning the lease). Until that ships, the fixes below are yours to apply.

## Step 1 - Confirm you have this exact bug

Check three things before changing anything:

1. **The logs, on every main.** Search leader and follower logs around the child's finish time for `Parent execution not claimable` (Gap 1) or a parent marked `crashed` with the resume-limit warning right after a successful child (Gap 2). One main's logs alone will not show the whole race.
2. **The budget.** Check `N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS` on every main. A value of `1` confirms Gap 2 exposure; mismatched values across mains make both gaps harder to reason about.
3. **The chain shape.** The child shows `success`, the parent shows `waiting` or `crashed`, the child contains a Wait node, and its Save Successful Production Executions is "Don't Save".

> **Note:** If you run a single main, this is not your bug — the cross-process conflict cannot happen. A single-main parent stuck on `waiting` after a successful child is the race in [the earlier article](/blog/fix-n8n-parent-execution-stuck-waiting-sub-workflow/), with different fixes. And a waiting state in the editor after a successful test submission — the [Form Trigger editor stuck on “Waiting for you to submit the form”](/blog/fix-n8n-form-trigger-editor-stuck-waiting-submit/) — is a missing push notification, not a parked execution at all.

## Step 2 - Never run multi-main with a resume budget of 1

If any main has `N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS=1`, raise it to `2` on **every** main and restart or redeploy them all:

```bash
N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS=2
```

Set it in the same place your other n8n environment variables live (Docker Compose `environment:` block, Kubernetes env, or your deployment's env config), identically on the leader and every follower. With two attempts, the sweep's inspection takes one slot and the follower's real claim still has the second, so the false `exhausted` crash in Gap 2 cannot fire.

Be precise about what this does not do: it does not fix Gap 1. With a budget of 2, a lost compare-and-set while the row is still `waiting` can still be misread as "another process owns this" and abandon the parent. That is why critical chains need Step 3.

## Step 3 - Take critical chains off the parked-parent path

For chains where a stranded parent costs real money or real time, stop using "Wait for Sub-Workflow Completion" and hand the result back explicitly:

1. In the **parent**, add a Wait node set to **"On Webhook Call"** where the Execute Workflow node used to wait. The Wait node exposes a resume URL through the `$execution.resumeUrl` expression.
2. Pass `$execution.resumeUrl` into the **sub-workflow** as an input (for example, a `resumeUrl` field on the Execute Workflow node's input).
3. In the **parent**, call the sub-workflow with Execute Workflow set to **not** wait for completion (`waitForSubWorkflow: false`).
4. At the end of the **sub-workflow**, add an HTTP Request node that POSTs its result to the `resumeUrl` it received. The parent's Wait node receives the POST and resumes with the result as its output.

This is the restructure the reporter of the single-main race verified in production, and it sidesteps this bug for the same reason: the parent parks on a webhook, not on a sub-execution, so `claimParent` and the parked-parent sweep never touch it. The child's execution row can still be deleted immediately (`saveDataSuccessExecution: "none"`) because the result travels in the POST body, not through the database.

> **Warning:** The resume URL is a capability URL — anyone who can POST to it can resume that waiting execution. Treat it like a credential: pass it only to the sub-workflow that needs it, never log it, and never expose it in a response or a shared workflow.

## Step 4 - Deal with parents that are already stuck or crashed

A parent abandoned by Gap 1 will not resume on its own, and a parent marked `crashed` by Gap 2 cannot be resumed at all. Stop any `waiting` parent from the Executions tab, apply Steps 2 and 3, then start a fresh execution of the parent workflow. Check the logs for the Step 1 fingerprints first, so you are re-running a confirmed race victim and not a chain that is legitimately still waiting on a slow child.

## Step 5 - Watch for the upstream fix

Issue #44778 (Linear GHC-9836) is open with a proposed fix implemented but not yet in a PR as of December 6, 2026, and no fixed version has been named. Watch the issue for a release containing the fix — the shape to look for is the `version_conflict` split plus a dedicated sweep lease — then upgrade all mains together. After upgrading, you may keep the budget at 2; there is no reason to return to 1 in multi-main.

## Verify the fix worked

Run the parent–child chain several times under your real multi-main setup and check:

1. Every parent reaches `success` shortly after its child finishes — none left on `waiting`, none marked `crashed`.
2. No `Parent execution not claimable` lines and no resume-limit crash warnings in any main's logs for those runs.
3. `N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS` reads the same value (2, not 1) on the leader and every follower.
4. For restructured chains, the parent's Wait node output contains the exact result the sub-workflow POSTed.

Because the race needs the child to finish inside the sweep's inspection window, a single clean run proves little. Run the chain repeatedly — the failure is timing-dependent, and so is the confirmation.

## Prevent it next time

- **Audit the budget wherever mains are defined:** `N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS=1` and multi-main should never coexist. Treat a `1` in any main's env as a configuration bug.
- **Alert on the log lines, not the status:** a parent stuck on `waiting` looks like a parent legitimately waiting. Alert on `Parent execution not claimable` and on executions marked `crashed` with the resume-limit warning. Scaling execution handling has a sibling silent failure worth alerting on too: [cancelling a queued execution breaking your concurrency limit](/blog/fix-n8n-cancelling-queued-execution-breaks-concurrency-limit/), where the next queued run starts while every slot is still full.
- **Keep critical chains on the resume-URL pattern** until the GHC-9836 fix ships in a release you run — it removes the race instead of narrowing it.
- **Upgrade mains together:** mixed versions across mains make claim behaviour differ per process, which is the last thing a cross-process race needs.

## FAQ

### Does raising the budget to 2 fully fix this?

No. It closes Gap 2, the false `crashed` marking, because the sweep can no longer spend the only attempt. Gap 1 — a lost compare-and-set misread as another process owning the resume — can still abandon a parent on `waiting`. Only the upstream `version_conflict` split fixes Gap 1; until it ships, Step 3 is the complete protection for chains that matter.

### I run one main. Am I affected?

No. Both gaps need two processes racing on the same execution row. Single-main instances have a different, already-documented race with the same symptom — see [Fix n8n Parent Execution Stuck on 'Waiting' Forever After a Sub-Workflow Finishes](/blog/fix-n8n-parent-execution-stuck-waiting-sub-workflow/) and PR #44765.

### Why did this only start after we scaled to multiple mains?

Because the claim is a cross-process compare-and-set on a shared database row. On one main, local contention is retried (that is what PR #44765 adds); across mains, the `local: false` conflict path in #44778 is not retried, and the leader's sweep and a follower's resume can collide on the same counter.

Related: if an approval message says approved but the run never continues, see [HITL approvals that say approved without resuming](/blog/fix-n8n-hitl-approval-approved-but-not-resumed/) — the chat message is edited before the resume claim succeeds.

## Key Takeaways

1. **Two gaps, one counter:** `claimResumeAttempt` returns one `conflict` for "row left waiting" and "counter changed while still waiting", and the second case abandons a parent nobody owns (GH #44778, GHC-9836).
2. **A budget of 1 turns inspection into a crash:** the leader's sweep spends the only resume attempt, the follower gets `exhausted`, and the parent is marked `crashed` after a successful child.
3. **Raise `N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS` to 2 on every main** — it closes the crash gap, but not the abandoned-`waiting` gap.
4. **Critical chains should bypass the parked-parent path:** parent waits on a webhook, child POSTs its result to `$execution.resumeUrl`, and the claim race never runs.
5. **No fixed release yet as of December 6, 2026:** a proposed fix (version-conflict retry plus a dedicated sweep lease) is implemented and awaiting PR review — watch #44778.

Next: check `N8N_EXECUTIONS_MAX_RESUME_ATTEMPTS` on every main today — if any of them says `1`, you are one unlucky sweep window away from a parent marked `crashed` for a child that succeeded.
