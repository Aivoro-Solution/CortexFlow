---
title: "Fix n8n HITL Says Approved but Workflow Never Resumes"
description: "Your Slack or Telegram approval says Request approved, but the n8n workflow never resumes. Claim the execution before trusting the message."
date: 2026-12-21
category: automation
tags: ["n8n", "error-fix", "human-in-the-loop", "slack", "telegram", "executions"]
draft: false
featured: false
image: "/og/fix-n8n-hitl-approval-approved-but-not-resumed.webp"
---

Your Slack or Telegram approval message flips to "Request approved" — but the n8n workflow never resumes, and nothing downstream runs. The fix today is to stop treating the chat message as the record: claim the approval in your own store first, and only trust an approval after the resumed workflow proves it claimed a still-waiting execution. This was reported on December 19, 2026 in [GitHub issue #48251](https://github.com/n8n-io/n8n/issues/48251), reproduced on n8n master (3.7.0, commit `3635499d`). By the end of this post you will know how to prove the race on your instance, the guard pattern that makes approvals safe today, and the test that shows a double click can no longer lie to you.

Quick definitions: **HITL** (Human-in-the-Loop) is an approval step where a workflow pauses and waits for a person to click Approve or Deny in Slack or Telegram before continuing. A **waiting execution** is a paused run whose database status is `waiting` — only that status should be resumable. The **resume claim** is the conditional database update that flips `waiting` to running exactly once; it is the moment an approval becomes real.

If you have ever watched a parent run sit on "waiting" while its child already finished, you have met this bug's neighbour: [a parent execution stuck on waiting after a sub-workflow finishes](/blog/fix-n8n-parent-execution-stuck-waiting-sub-workflow/). That one is a resume that never arrives. This one is the mirror image — an approval that looks accepted, with no resume behind it.

## Why does the message say approved when nothing resumed?

The short answer: n8n edits the Slack or Telegram message to "Request approved" *before* the database resume claim succeeds. If the claim then rejects the resume — a second click, or a cancellation racing the click — the chat already says approved, but the execution never runs again. The message is written first and verified second, which is exactly backwards for an approval.

The failure shape is specific:

1. Your workflow pauses on a Slack or Telegram HITL approval (or a Wait node resuming on a webhook call), and the execution enters `status: 'waiting'`.
2. Two approvers click at nearly the same time, one approver double-clicks, or someone cancels the execution while a click is in flight.
3. The chat message is edited to "Request approved" and the decision is logged.
4. The conditional database update — resume only if the execution is still `waiting` — rejects the losing attempt. The workflow does not resume. The chat still says approved.

There is a second, quieter half. Executions that were batch-cancelled, or marked `crashed` after exhausting resume attempts, can still accept a late waiting-webhook or HITL callback and dispatch the node — even though they are no longer waiting. So a click on an old approval message for a cancelled run may do something, or appear to, long after you thought that run was dead.

> **Warning:** Until this is fixed, "Request approved" in Slack or Telegram proves only that someone clicked. It does not prove the workflow resumed. Never let a human — or a downstream system — treat the edited message as the approval record.

## What is the root cause in the code?

The root cause is ordering plus a missing status check, in two places. First, the waiting-webhook and HITL routes check several conditions before dispatching, but they never require the execution to actually be in `waiting` status. Second, the Slack and Telegram handlers edit the chat message during dispatch, before the conditional claim that decides whether the resume is allowed.

In the reporter's trace against master `3635499d` (n8n 3.7.0):

- `packages/cli/src/webhooks/waiting-webhooks.ts` (`:407-455`) and `packages/cli/src/webhooks/hitl-interaction-webhooks.ts` (`:65-97`) check `running`, suspension, a stored error, and `finished` — but not `execution.status === 'waiting'`.
- Batch cancellation (`execution-cancel.service.ts` / `execution.repository.ts:530-562`) and resume-limit crashes (`execution-crash.service.ts`) update only `status`, `stoppedAt`, and `waitTill = null`, leaving `finished: false` and no stored error. Those executions slip past every existing check.
- `packages/cli/src/webhooks/webhook-helpers.ts` (`:626-639`, `:1304-1317`) runs `invokeWebhook()` before the conditional database update with `expectedStatus: 'waiting'` in `workflow-runner.ts` / `active-executions.ts`.
- Inside that invocation, `SlackHitlWebhook.ts` (`:195-230`) and `Telegram/hitl/webhook.ts` (`:163-195`) edit the message to "Request approved" and log the decision.

The expected fix, as spelled out in the issue, has two parts: both routes should require `execution.status === 'waiting'` before dispatching, and the authorized message edits and decision logging should happen only after the resume claim succeeds — keeping the authorization checks before the claim, so a denied or unauthorized click leaves the run waiting. As of December 21, 2026 the issue is open and no fixed release is named, so the steps below are how you stay correct until it ships.

![Fig 1 — The claim press: the stamp marks the chat card approved before the claim gate turns, so a double click or a cancellation race can leave a card stamped approved in the tray while the execution drum never receives the resume. The orange claim lever is the workaround: claim the approval in your own store first, then trust the stamp.](/figures/fix-n8n-hitl-approval-approved-but-not-resumed-claim-press.svg)

## Step 1 - Prove it with a double click and a cancel race

Before changing anything, confirm this is your bug. You need a throwaway approval workflow whose post-approval step writes somewhere you can count — a Data Table row, a spreadsheet append, or a message to a test channel.

1. Build: **Manual Trigger → Slack or Telegram HITL approval → append a row** (or send yourself a test message). Publish the workflow — waiting executions only exist for published, production runs.
2. Run it so the execution is `waiting` and the approval message appears. Click **Approve** twice, as fast as you can, ideally from two devices or two approvers.
3. Compare three things: the chat message, the execution's status in the Executions list, and your row count. The bug's signature is a mismatch — the message says approved, but the row was written zero times (the claim rejected the resume you thought won) or the execution shows cancelled/crashed while the message still says approved.
4. Repeat with the race: start a run, cancel the waiting execution from the Executions list, then click Approve on the still-visible message. If the node dispatches for the cancelled run — or the message flips to approved with no resume behind it — you have reproduced the second half.

Two readings confirm it further. First, the execution record and the chat message disagree about what happened. Second, a single, unhurried click on a fresh run works perfectly — this bug needs concurrency or a stale message, which is why it survives ordinary testing.

## Step 2 - Claim the approval in your own store first

The durable workaround is to move the source of truth out of the chat message and into a record you control, claimed exactly once before the real action runs. The pattern is the same one that protects any webhook from duplicate deliveries — if you already use [an idempotency gate for webhook retries](/blog/fix-n8n-webhook-duplicate-idempotency/), you are applying the same idea to human clicks.

1. Before sending the approval request, write a row to a Data Table, Postgres table, or spreadsheet with a unique `action_id`, the material fields being approved (amount, recipient, record ID), status `PENDING`, the approver, and an expiry time. Write this row *before* the chat message exists, so a crash mid-send still leaves an auditable pending approval.
2. Put the `action_id` in the approval message, so every click can be tied back to exactly one row.
3. Make the first node after the wait a claim check: re-read the row and proceed only if it is still `PENDING`, unexpired, the clicker matches the stored approver, and the material fields still match what was approved. Flip the row to `EXECUTING` before running the real action — that flip is your claim, and a second click now finds a row that is no longer `PENDING` and stops.
4. Send the real action with an idempotency key derived from the `action_id` (for example `Idempotency-Key: {{ $json.action_id }}`), so even if two claims race past the read, the receiving system collapses them into one effect.

If you want this pattern ready-built, our [Fail-Closed Human Approval Guard template](/templates/approval-timeout-fail-closed-guard/) implements exactly this flow: PENDING logged before notify, a claim check that treats anything ambiguous as not-a-yes, an `EXECUTING` claim before the action, and an expiry sweep so silence never becomes approval. One honest limit, stated in the template itself: a spreadsheet claim is only as atomic as the sheet, so the idempotency key on the action call is your second line of defence — your action API must honour it.

## Step 3 - Treat cancelled and crashed approvals as still clickable

Because a batch-cancelled or crashed waiting execution can still accept a late callback, cancelling a run does not retire its approval message. Design as if every approval message ever sent remains clickable forever.

1. Never rely on cancellation alone to kill a pending approval. When you cancel or abandon a run, also flip its approval row to a final state (`EXPIRED` or `BLOCKED`) in your store, so the Step 2 claim check rejects any late click.
2. Give every approval an expiry, and re-raise a *fresh* approval — new `action_id`, new snapshot of the material fields — instead of reusing an old message. A late yes against stale numbers is how an approval for 100 executes against 10,000.
3. Tell approvers plainly: if the workflow did not visibly continue, the approval did not happen, whatever the message says. Ask them to report a stuck approval rather than clicking again — a second click is exactly what this bug feeds on.
4. Watch for the neighbouring failure while you are here: on multi-main setups, resume attempts themselves can conflict and leave a parent waiting or crashed, as covered in [multi-main resume-attempt conflicts](/blog/fix-n8n-multi-main-resume-attempt-conflicts/). If approvals misbehave only under load or only on one main, check that guide before blaming the click.

## Step 4 - Verify the guard with the same races

Re-run the Step 1 tests against the guarded workflow. The pass criteria are counts, not feelings:

1. **Double click:** two fast approvals produce exactly one row flip to `EXECUTING`, exactly one action call with the same idempotency key, and one downstream effect. The second click changes nothing.
2. **Cancel race:** cancel the waiting execution, mark its approval row `EXPIRED`, then click Approve. The claim check rejects it, no action runs, and your store shows why.
3. **Late click:** click an approval message after its expiry. The row is `EXPIRED` (or held for re-raise), and nothing executes against stale fields.
4. **Happy path still works:** a single timely approval by the right approver executes once and lands in `DONE`. A guard that blocks real approvals is just a different outage.

Then watch [issue #48251](https://github.com/n8n-io/n8n/issues/48251) for the release that requires `status === 'waiting'` before dispatch and moves the message edit after the claim. When it ships, re-run this test set on the new version; you can then retire the extra guard for the message-ordering half, but keep the expiry and idempotency habits — they protect you from every other duplicate-delivery path.

## What this post does not cover

The report is specific to v1 waiting webhooks and the Slack/Telegram HITL resumption paths on n8n master 3.7.0 (commit `3635499d`), reproduced via unit and handler execution against the files named above. It does not cover the standalone Agents chat approval flow, email-based approvals, or third-party approval nodes, each of which has its own resumption path. If your approval message never appears at all, or the workflow never enters `waiting`, you have a different bug — start with the trigger and credential checks instead.

## FAQ

### Does upgrading n8n fix this today?

Not as of December 21, 2026. Issue #48251 is open with no fixed release named, and the reproduction is against master 3.7.0. Upgrading keeps you current for when the fix lands, but the claim-first guard in Step 2 is what makes approvals safe today.

### Can a denied approval also be wrong?

The report centres on approvals: the message is edited to "Request approved" and the decision logged before the claim. The safe assumption is that any chat-side state written during dispatch can disagree with the execution record under a race — which is why your own store, not the message, must be the record for both outcomes.

### Is a double click really enough to trigger this?

A double click is one of the two reported triggers; the other is a click racing a cancellation. Both work because the message edit happens before the conditional claim decides the winner. A single unhurried click on a fresh, still-waiting execution is the path that works — which is why the bug hides until production concurrency arrives.

### What if I only use Wait nodes with webhook resumes?

You are still in scope. The first half of the report is about v1 waiting webhooks: a batch-cancelled or crashed execution without a stored error is not rejected before dispatch, because the route never requires `status === 'waiting'`. The Step 2 claim check and Step 3 expiry habits protect webhook resumes exactly as they protect chat approvals.

## Key Takeaways

1. **The chat message is written before the resume is verified** — "Request approved" proves a click, not a resume, until issue #48251 is fixed.
2. **Cancelled and crashed waiting executions can still accept late callbacks** — cancelling a run does not retire its approval message.
3. **Claim first, act second:** write a `PENDING` row before notifying, flip it to `EXECUTING` before the action, and send an idempotency key so double clicks collapse into one effect.
4. **Expire and re-raise, never reuse** — a late yes must fail against fresh fields, not execute against stale ones.
5. **Verify with races, not happy paths:** double click, cancel race, and late click must each produce exactly zero or one effect — counted, not assumed.

Next: audit one production approval workflow this week. Find where its decision is recorded, and if the answer is "the Slack message," add the claim row before the next approver double-clicks.

## Sources

- [GitHub issue #48251 — Waiting webhooks and HITL interactions accept non-waiting executions and mutate Slack/Telegram messages before atomic resume claim](https://github.com/n8n-io/n8n/issues/48251) (published December 19, 2026; reproduced on master commit `3635499d`, n8n 3.7.0). File and line references above are from the issue's trace.
