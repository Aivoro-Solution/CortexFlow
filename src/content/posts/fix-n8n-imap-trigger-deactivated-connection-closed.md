---
title: "Fix n8n Email Trigger (IMAP) Deactivated After a Connection Drop"
description: "Your n8n IMAP trigger dies after a brief mail-server outage and never comes back — workflow stuck in Partial Publish. Why it happens and 5 verified fixes."
date: 2026-12-07
category: automation
tags: ["n8n", "error-fix", "imap", "email", "trigger"]
draft: false
featured: false
image: "/og/fix-n8n-imap-trigger-deactivated-connection-closed.webp"
---

Your Email Trigger (IMAP) workflow ran fine for weeks. Then your mail server hiccuped for a minute — and the trigger never came back. No new emails, no executions, no error in the Executions tab. The workflow sits in a "Partial Publish" state, and the only thing that revives it is publishing it again by hand. By the end of this post you will know why a temporary connection drop permanently deactivates the trigger, which n8n versions already retry failed activations, and how to build a watchdog that re-activates the workflow for you.

Quick definitions: a **trigger node** is the first node of a workflow — the schedule, webhook, or inbox listener that starts each run. **Partial Publish** is the state a workflow enters when it is saved but its trigger failed to register, so the workflow is technically published yet nothing can start it. **Force Reconnect** is the Email Trigger (IMAP) option that periodically closes and re-opens the mail connection, measured in minutes. A **WorkflowActivationError** is the error n8n raises when a trigger fails while a workflow is being activated or running.

## The symptom: deactivated, with a promise that is not kept

The failure looks like this in the workflow's error event:

```
error
message: The trigger node "Email Trigger (IMAP)" failed at runtime and was deactivated
name: WorkflowActivationError
description: The IMAP server closed the connection without reporting an error,
usually because the server (or a proxy/firewall) periodically closes long-lived
connections, or was temporarily unavailable. n8n will automatically retry
reactivating the workflow.
cause
name: NodeOperationError
message: IMAP connection closed unexpectedly
```

Three details matter. First, the error message promises automatic reactivation — "n8n will automatically retry reactivating the workflow." Second, that retry does not happen: the reporter confirmed the trigger stays deactivated and the workflow stays in Partial Publish until it is published again by hand, even after the mail server is back. Third, this is a regression in behavior, not a new setup mistake: the reporter had observed it for about two months on n8n 3.4.4 (Docker, Postgres), and the same workflow used to survive connection drops.

This is a different failure from the IMAP trigger silently never firing on new mail — that one has no error at all and is covered in [Fix n8n Email Trigger (IMAP) Not Firing on New Emails](/blog/fix-n8n-imap-trigger-not-firing/). Here the trigger is actively killed, and the kill is permanent.

## The root cause: the connection dies, the retries run out, nobody re-registers

The Email Trigger (IMAP) holds one long-lived connection to the mail server and waits for the server to announce new mail. Mail servers, proxies, and firewalls routinely close idle connections — the error text says so itself. What happens next is a chain of three retry mechanisms, and the chain ends in a dead end.

**Layer 1 — the IMAP client retries.** The trigger's IMAP library restores a dropped connection up to six times, with a growing delay between attempts (roughly 1, 2, 4, 8, then 16 seconds). A connection that stays up for 10 seconds earns all six tries again. But if the server keeps closing the connection — for example, it accepts the login and then drops the socket immediately — the six tries are spent, the connection is marked `dropped`, and the node reports an error. This backoff landed in PR [#41827](https://github.com/n8n-io/n8n/pull/41827), which also fixed an older bug where a trigger could open hundreds of connections per second against a server like that.

**Layer 2 — n8n re-registers the trigger.** When the trigger reports the error, n8n registers the trigger again at once. If the server still cannot be reached, registration fails — and after 5 failed registrations n8n stops trying. The trigger stays off until the workflow is published again. That stop-after-5 behavior is tracked in issue [#41541](https://github.com/n8n-io/n8n/issues/41541), and PR #41827 deliberately does not change it.

**Layer 3 — activation retries, but only for activation.** PR [#43708](https://github.com/n8n-io/n8n/pull/43708) (merged November 20, 2026; shipped in the 2.50.0 and 3.4.0 pre-releases on November 24) retries a *failed activation* on a doubling clock — first retry after 1 minute, doubling each time up to a 4-hour cap, for up to 25 retries over 72 hours. That covers the case where the mail server is down at the moment you publish. It does not cover this bug: a trigger that was already active, then dropped at runtime. The reporter hit the deactivation on n8n 3.4.4, which already contains that retry code — and the workflow still stayed dead.

The open bug is GitHub issue [#46503](https://github.com/n8n-io/n8n/issues/46503) (filed December 6, 2026, Linear ticket GHC-9910, still open as of this writing). The n8n team is investigating whether a reactivation is scheduled and fails, or is never scheduled at all — the distinction decides where the fix lands. Until a release ships it, the fixes below are the way to survive the bug.

![Isometric figure of a reconnect press: a spring-loaded probe hangs raised above an empty mail socket, a six-notch restore dial on the beam rests on its last notch, and a rail of five registration slots is spent](/figures/fix-n8n-imap-trigger-deactivated-connection-closed-reconnect-press.svg)

*Figure 1 — The reconnect press as a machine: the spring probe is the IMAP connection pressing into the mail socket. A dropped connection spends one of six restore tries (backoff 1, 2, 4, 8, 16 seconds); when the server keeps closing the socket, n8n re-registers the trigger up to five times and then stops. The probe locks raised — Partial Publish — until a human or a watchdog presses it back down. Readout: 6 restore tries, 5 registrations, then dropped.*

## Step 1 - Confirm the workflow is in Partial Publish, not just quiet

Open the workflow in the editor. A deactivated trigger shows the workflow as published with a warning state — the trigger node carries the failure, and the workflow list shows it in Partial Publish rather than cleanly active. Do not trust the absence of executions: a dead trigger creates no executions, so the Executions tab stays empty either way.

Then read the real reason from the instance log. The WorkflowActivationError payload carries an empty `context` object, so the UI never shows the underlying IMAP failure. On a self-hosted instance:

```bash
docker logs -f <your-n8n-container> 2>&1 | grep -i imap
```

You should see a line beginning `Email Read Imap:` with the actual cause — usually `IMAP connection closed unexpectedly`, an auth rejection, or a mailbox error. That line decides whether you are looking at this bug (connection closed) or a different one (bad credentials, wrong mailbox). If it shows an authentication rejection on a `163.com` or `126.com` mailbox, check the provider-specific cause first: the [Email Trigger (IMAP) 'Cannot Connect' failure on NetEase 163.com / 126.com mailboxes](/blog/fix-n8n-email-trigger-netease-imap-connection/), where mailbox passwords are rejected in favour of a 16-character authorization code. On n8n Cloud you cannot reach these logs; support can pull them if you send the workflow ID and the exact failure time with timezone.

## Step 2 - Recover right now: publish the workflow again

There is no in-app "resume trigger" button. Re-publishing re-registers the trigger from scratch:

1. Open the workflow.
2. Click **Publish** (or deactivate, then activate) — the trigger reconnects and the workflow leaves Partial Publish.
3. Send a test email and confirm a new execution appears.

This is the entire immediate fix, and it is also the proof that the bug is what you think it is: if re-publishing revives the trigger and nothing else changed, the trigger was deactivated, not misconfigured. The problem is that it only lasts until the next connection drop, which is why the remaining steps exist.

## Step 3 - Upgrade to a version with activation retries

If you are below n8n 2.50.0 (2.x line) or 3.4.0 (3.x line), upgrade. Those versions include the PR #43708 activation retry: a trigger that fails to activate is retried up to 25 times over 72 hours instead of dying on the first failure.

```bash
docker exec <your-n8n-container> n8n --version
```

You should see `2.50.0` or later, or `3.4.0` or later. Check the [n8n release notes](https://docs.n8n.io/release-notes/) for the exact version that carries the fix for [#46503](https://github.com/n8n-io/n8n/issues/46503) once it ships — as of December 7, 2026, no release names that fix yet.

> **Warning:** Upgrading is a partial fix, not the fix. It protects you when the mail server is down at publish time. It does not protect an already-running trigger from the runtime drop described in this post — that case is still open as GHC-9910. Do not upgrade and then assume the problem is gone; build the watchdog in Step 5 anyway.

## Step 4 - Set Force Reconnect so idle connections never age out

The trigger's **Force Reconnect Every Minutes** option (under the node's Options) closes the IMAP connection on a timer and opens a fresh one. Each forced reconnect also rescans for unread mail the server never announced, which is a second benefit. The reporter's node already had it set to 60 minutes — and still deactivated, because Force Reconnect only helps while the trigger is alive. Once n8n deactivates the workflow, there is no node left to reconnect.

Set it to **15–30 minutes**. The reasoning:

- Mail servers and firewalls typically close idle connections after 30–60 minutes. A reconnect every 15 minutes keeps the connection younger than most idle timeouts.
- Do not set it to 5 minutes. Every reconnect is a full logout and login, and at 5 minutes that is about 288 reconnections a day against 32 at the default 45 — each one a chance to hit a throttling or dirty-disconnect path on a managed mail provider. One community report traced repeated silent failures to exactly this: a 5-minute setting against a provider that held the old connection slot for a few minutes after a dirty disconnect.
- Keep **Fetch Only New Emails** on. Each reconnect rescans the mailbox; without it, every rescan returns all your unread mail again.

This step reduces how often the drop happens. It does not change what happens after a drop — that is Steps 5 and 6.

## Step 5 - Build a watchdog workflow that re-activates the trigger

Until the upstream fix ships, the reliable recovery is a second workflow that watches the first one through n8n's own Public API and re-publishes it when it goes dead. The API is the same one the editor uses: `GET /api/v1/workflows/{id}` returns the workflow including its `active` flag, and `POST /api/v1/workflows/{id}/activate` publishes it. Both calls authenticate with an API key in the `X-N8N-API-KEY` header.

**Prerequisites:** a self-hosted instance or a Cloud plan that includes the Public API (it is not on the Cloud free trial), and the ID of the workflow to watch — copy it from the workflow's URL, the part after `/workflow/`.

**Step 5.1 - Create the API key.** In n8n, go to **Settings → n8n API → Create an API key**. Store it as a Header Auth credential (header name `X-N8N-API-KEY`, value the key). Never paste the key into a node parameter as plain text.

**Step 5.2 - Build the watchdog.** A Schedule Trigger every 15 minutes → HTTP Request `GET https://<your-n8n-host>/api/v1/workflows/<workflow-id>` → IF node on `{{ $json.active }}` is false → HTTP Request `POST https://<your-n8n-host>/api/v1/workflows/<workflow-id>/activate` → a notification node (Telegram, Slack, or email) that says which workflow was re-activated and when. The activate call needs no body.

**Step 5.3 - Test it the honest way.** Deactivate the watched workflow by hand, wait for the next 15-minute cycle, and confirm two things: the watchdog's execution shows the activate call returning `200` with `"active": true`, and the watched workflow's trigger fires on the next test email. If the activate call returns `400`, the workflow has no trigger node or an invalid configuration — that is a different problem, and re-publishing by hand will surface the real error.

A 15-minute check interval means the longest your inbox automation is dark is 15 minutes plus the mail server's own outage. That is the difference between a missed email and a missed morning.

## Step 6 - Attach an Error Trigger so deactivation pages you

The WorkflowActivationError is delivered to the workflow's **Error Trigger** — the same mechanism that catches failed executions. A community thread from August 2026 confirms the error trigger fires on this exact deactivation, even though the regular Executions tab shows nothing.

In the affected workflow's settings, set **Error Workflow** to a small workflow whose first node is an Error Trigger, followed by a notification (Telegram or email) containing `{{ $json.message }}` and `{{ $json.name }}`. The message you receive will be the `The trigger node "Email Trigger (IMAP)" failed at runtime and was deactivated` text — enough to know, within a minute, that the watchdog has work to do or that the mail server is down.

This step does not fix anything by itself. It converts a silent, hours-long outage into a one-minute alert, which is what makes Steps 2 and 5 fast instead of forensic. The same heartbeat-and-alert pattern generalizes beyond IMAP — the [12-point checklist for self-hosted n8n failing silently](/blog/n8n-self-hosted-silent-failures-checklist/) covers the other silent-failure shapes worth paging on.

## Verify it worked

Run this checklist after the fixes are in place:

1. **Re-publish the workflow** (Step 2) and send a test email. A new execution should appear within seconds.
2. **Confirm the version** (Step 3): `n8n --version` shows 2.50.0+ or 3.4.0+.
3. **Confirm the reconnect interval** (Step 4): the IMAP node's Options show Force Reconnect at 15–30 minutes, with Fetch Only New Emails on.
4. **Confirm the watchdog** (Step 5): deactivate the workflow by hand, wait one cycle, and watch it come back active on its own.
5. **Confirm the alert** (Step 6): the deactivation in step 4 should also deliver an Error Trigger notification.

If step 4's manual deactivation does not trigger the watchdog, check the watchdog's own executions first — an expired API key is the most common cause, and it fails silently in exactly the way this bug does.

## Prevent it next time

- **Keep the connection young.** Force Reconnect at 15–30 minutes, never 5, and never off on a mailbox that sits idle for hours.
- **Watch the watcher.** The watchdog is itself a workflow: give it its own Error Trigger notification, or it can die quietly and take the safety net with it.
- **Check the server side once.** If drops cluster at the same time of day, ask the mail provider (or check the proxy/firewall) for the idle-connection timeout. The error text's "periodically closes long-lived connections" is usually a real timeout you can measure, not a vague excuse.
- **Track the upstream fix.** Watch [issue #46503](https://github.com/n8n-io/n8n/issues/46503) (Linear GHC-9910) and the release notes. When a release names the fix, upgrade, keep the watchdog for a week as a safety net, and only then consider removing it.

## FAQ

### Is this the same as the IMAP trigger "not firing" bug?

No. The not-firing bug is silent — no error, no deactivation, the workflow looks active and simply never runs. This bug is loud at the moment it happens (a WorkflowActivationError) and then silent forever after, because the workflow is deactivated. The fixes are different too: the not-firing bug is usually fixed by switching Format to Resolved or resetting the UID watermark; this one needs re-activation, and only a watchdog makes that automatic.

### Does Force Reconnect fix the deactivation?

No. It lowers the odds of a drop by keeping the connection fresh, but once n8n deactivates the workflow there is no trigger left to reconnect. The reporter's node had Force Reconnect set to 60 minutes and still deactivated.

### Does upgrading to 2.50.0 or 3.4.0 fix it?

Partly. Those versions retry a failed *activation* up to 25 times over 72 hours. They do not yet fix a trigger that was already running and then dropped — the reporter was on 3.4.4 when it happened. Treat the upgrade as one layer, not the solution.

### Why does the error promise automatic reactivation if it never happens?

That is the heart of the bug report. The description text was written for the retry behavior n8n intends; the runtime-drop path does not actually schedule that retry. The n8n team is investigating whether the reactivation is queued and fails, or never queued — see the discussion on [#46503](https://github.com/n8n-io/n8n/issues/46503).

## Key Takeaways

1. **A brief mail-server outage can permanently deactivate your IMAP trigger.** The workflow lands in Partial Publish, creates no executions, and only a manual re-publish revives it.
2. **The error message's promise of automatic reactivation does not hold for runtime drops.** That gap is open bug [#46503](https://github.com/n8n-io/n8n/issues/46503) (GHC-9910), filed December 6, 2026.
3. **Upgrade to 2.50.0 or 3.4.0+ for activation retries, but do not stop there** — the retry covers failed activations, not triggers that drop while running.
4. **Set Force Reconnect to 15–30 minutes** to keep the connection younger than server idle timeouts, and keep Fetch Only New Emails on.
5. **Build the watchdog.** A 15-minute Schedule Trigger that checks `GET /api/v1/workflows/{id}` and calls `POST /api/v1/workflows/{id}/activate` when `active` is false is the only automatic recovery until the upstream fix ships — and an Error Trigger notification makes sure you hear about it in a minute, not a morning.

Next: if your inbox automation is business-critical, apply the same watchdog pattern to every trigger-based workflow on the instance — webhook and schedule triggers can be deactivated the same way, and the API check costs one HTTP call per workflow per cycle.
