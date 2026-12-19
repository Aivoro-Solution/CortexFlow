---
title: "Fix n8n HTTP Request Cancel Not Aborting the Request"
description: "Stopping an n8n execution does not abort an in-flight HTTP Request V3 call. Set a timeout and make the call safe to finish. Here is how."
date: 2026-12-19
category: automation
tags: ["n8n", "error-fix", "http-request", "executions", "reliability"]
draft: false
featured: false
image: "/og/fix-n8n-http-request-cancel-does-not-abort.webp"
---

Stopping an n8n execution does not stop an in-flight **HTTP Request V3** call: the request keeps running until the remote server answers or the socket times out, so a cancelled workflow can still send the email, create the record, or charge the card. The fix today is to give the node a short **Timeout** and make the call safe to finish even after you cancel. This was reported on December 19, 2026 in [GitHub issue #48253](https://github.com/n8n-io/n8n/issues/48253), reproduced on n8n master (3.7.0). By the end of this post you will know how to prove the bug on your instance, the four settings that contain it, and the test that shows the request now dies when you stop the run.

Quick definitions: an **AbortSignal** is the standard JavaScript handle that tells an in-flight operation "stop now" — HTTP clients listen to it and tear down the socket. **Continue On Fail** is the n8n node setting that turns a node error into a regular output item so the workflow keeps going. A request is **in flight** from the moment the bytes leave n8n until the response finishes arriving — that whole window is where this bug lives.

If you have ever cancelled a runaway workflow and then watched the side effect land anyway, you have met the cousin of this bug: [duplicate webhook deliveries creating duplicate side effects](/blog/fix-n8n-webhook-duplicate-idempotency/). Cancellation feels like a safety brake. On this node version, it is a brake pedal with no linkage to the wheel.

## The symptom: execution stopped, request still running

The failure shape is exact:

1. Your workflow has an **HTTP Request (V3)** node calling a slow or streaming endpoint — an LLM generation, a report export, a payment call, a file conversion.
2. You start the execution and press **Stop** while the request is in flight.
3. The execution shows as stopped. The remote server's log shows the request **completing normally**, seconds or minutes later. No `ERR_CANCELED` ever appears on the n8n side.
4. If **Continue On Fail** is on, a cancellation-related stream or settlement error can be converted into a regular error item — and downstream nodes can still run on it.

Between items, cancellation works: the node checks the cancel signal between items and during batch delays. It is only the request already on the wire that nobody can recall. A fast endpoint hides the bug completely, because the request finishes before you can press Stop. That is why it survives testing: you test against a quick API, cancel looks fine, and the first slow production call ignores you.

> **Warning:** Treat **Stop** as "stop starting new work," not "recall work already sent," for any HTTP Request V3 call with side effects. If the call creates, charges, or sends, design as if it will complete after cancellation — because today, it will.

## The root cause: the cancel signal never reaches Axios

Inside `HttpRequestV3.node.ts`, cancellation is checked between items (lines 368–389 in the reporter's trace), but the execution cancel `AbortSignal` is never passed into the request itself. The V3 node uses the legacy request helper path — `packages/@n8n/backend-network/src/http/legacy-request.ts` into `axios/legacy.ts` — and that path's `IRequestOptions` and Axios config converter do not accept or forward an `abortSignal` at all. Axios supports a `signal` option; nothing ever hands it one. So the socket stays open until the remote side finishes or the connection times out on its own.

The expected fix, as spelled out in the issue, has three parts: add an optional `abortSignal` to `IRequestOptions` and forward it to Axios `signal`; pass `this.getExecutionCancelSignal()` from the V3 node; and re-check cancellation after the request settles and on stream errors, before **Continue On Fail** can turn a cancellation into a normal item. As of December 19, 2026 the issue is open and no fixed release is named, so the steps below are how you stay safe until it ships.

![Fig 1 — The cancel press: the cancel dial is turned to STOP, but its linkage rod ends in a gap before the ram — the cancel signal never reaches the in-flight request, so the request capsules keep travelling into the server drum on the right. Two requests that completed after cancellation lie in the tray at front-left. The orange timeout gate lever is the workaround: a short node timeout closes the socket the cancel signal cannot reach. Readout timings are the Step 1 test — cancel at 5 seconds, the request still completes at 30 seconds.](/figures/fix-n8n-http-request-cancel-does-not-abort-cancel-press.svg)

## Step 1 - Prove it with a slow endpoint

Before changing anything, confirm this is your bug. You need an endpoint that takes ~30 seconds and logs when it finishes — a test route on a server you control is ideal, because the server log is your proof.

1. Build a two-node workflow: **Manual Trigger → HTTP Request (V3)** pointed at your slow endpoint. Note the node version in the node's settings — this report is against the V3 node (`HttpRequestV3.node.ts`).
2. Run it. At about **5 seconds**, press **Stop**.
3. Watch the server log. If the request completes at ~30 seconds and your handler ran to the end, you have the bug: the execution stopped, the request did not.

Two readings confirm it further. First, nothing on the n8n side mentions cancellation of the request itself — no `ERR_CANCELED`. Second, repeat with **Continue On Fail** on and a downstream node attached: if a cancellation error item flows downstream after you stop, you have also reproduced the second half of the report.

## Step 2 - Cap the damage with a node timeout

The single most effective setting is the node's own **Timeout** (in the HTTP Request node's Options). A timeout is enforced by the client socket, so it works even though the cancel signal does not:

1. Open the HTTP Request node → **Options** → set **Timeout** to the longest legitimate duration of that call, plus a small margin. If the call normally answers in 8 seconds, 15–20 seconds is a sane cap; if it legitimately streams for 3 minutes, cap it at 4 — but then read Step 4, because a 4-minute orphan is still an orphan.
2. Re-run the Step 1 test. Stop at 5 seconds; the server should now see the connection close at your timeout instead of completing at 30 seconds.

A timeout does not make cancellation instant — it bounds how long an orphaned request can live. That bound is the difference between "the charge went through" and "the connection died before the server committed." Pick the number per call, not per workflow: a health check and a video render do not deserve the same cap.

While you are in this node, check its neighbours. The HTTP Request family has its own traps — for example, [a 401 that never triggers a token refresh because the node is set to never error](/blog/fix-n8n-http-request-never-error-401-token-refresh/) fails silently in the opposite direction. Audit timeouts and error behaviour together.

## Step 3 - Make the call safe to finish anyway

Until the fix ships, assume any in-flight call completes. Design the receiving side so completion-after-cancel is harmless:

1. **Send an idempotency key** on creates and charges — a header such as `Idempotency-Key: {{ $execution.id }}-{{ $itemIndex }}` — so a completed-after-cancel call and a later retry collapse into one effect. The full pattern, including dedup tables, is in [deduplicating webhooks and retries in n8n](/blog/fix-n8n-webhook-duplicate-idempotency/).
2. **Check before you write.** Where the API allows it, read the current state first (does this order already exist?) and skip the write if the effect already landed.
3. **Turn Continue On Fail off for side-effecting calls.** With it on, a cancellation error can become a regular item and downstream nodes — the "send confirmation" step, the "mark as paid" step — can still execute. For writes, let the error stop the branch. Keep Continue On Fail for read-only calls where an error item is genuinely useful, and route those items through an **IF** check before anything irreversible.

This step is the real fix for your data. Step 2 limits the window; Step 3 removes the harm inside the window.

## Step 4 - Replace long-held calls with a callback pattern

If a call legitimately runs for minutes — renders, exports, batch jobs — do not hold an HTTP connection open for it. Holding the connection is what makes cancellation matter:

1. Call the API's **start-job** endpoint (fast, returns a job ID).
2. Park the workflow on a **Wait** node set to resume on a webhook call, and hand the provider your resume URL (`$execution.resumeUrl`) as its completion callback.
3. The provider POSTs the result when done; the workflow wakes with the outcome.

Now there is no long in-flight request to orphan: cancelling the execution parks nothing on a socket, and the callback simply finds no waiting execution. The same resume-URL shape is the reporter-verified escape hatch in [multi-main resume conflicts leaving parent executions waiting](/blog/fix-n8n-multi-main-resume-attempt-conflicts/) — different bug, same lesson: a callback you control beats a connection you hold.

If the endpoint is yours, add the server half too: honour client disconnects (abort the handler when the socket closes) and set a server-side request timeout. A server that keeps working after the client vanished turns every orphan into full-price work.

## Step 5 - Verify the fix and watch the tracker

Re-run the Step 1 test end to end:

1. Slow endpoint, Stop at 5 seconds → server sees the connection close at your Step 2 timeout, handler does not commit.
2. Continue On Fail off on the write → no downstream node runs after the stop.
3. Repeat the call (simulating your retry) → the idempotency key makes the second attempt a no-op.

Then watch [issue #48253](https://github.com/n8n-io/n8n/issues/48253). When a release forwards the cancel signal into Axios, the Step 1 test flips: Stop at 5 seconds closes the socket at 5 seconds. Keep the timeouts and idempotency keys anyway — they also protect you from network drops, which no cancel fix will ever recall.

## What this post does not cover

The report is specific to the HTTP Request **V3** node's legacy request path, reproduced on master (3.7.0, commit `3635499d`) by tracing the code paths, not from a production incident. Other nodes that make HTTP calls through different helpers may forward cancellation correctly — the Step 1 test, run per node type you depend on, is the only reliable way to know. Cancellation between items and during batch delays already works; this post is only about the request already on the wire. And no client-side fix can recall a request the server has already committed — Step 3 exists precisely for that residue.

## Key Takeaways

1. **Stop does not recall an in-flight HTTP Request V3 call** — the cancel `AbortSignal` is never forwarded to Axios, so the request runs to remote completion or socket timeout (GH #48253, Dec 19, 2026).
2. **A short node Timeout is today's brake** — it is enforced on the socket, so it closes orphaned requests even though cancellation cannot.
3. **Make writes safe to finish**: idempotency keys, check-before-write, and Continue On Fail **off** for side-effecting calls, so a cancellation error item cannot trigger downstream effects.
4. **Do not hold connections for long jobs** — start the job, park on a Wait node, and let the provider call your resume URL back.

Next: run the Step 1 slow-endpoint test against every workflow where pressing Stop is part of your safety story — especially anything that charges, sends, or deletes. If the server log completes after your stop, apply Steps 2 and 3 before the next real run, not after.

## FAQ

### Does pressing Stop cancel anything at all in n8n?

Yes. Cancellation is checked between items and during batch delays, so queued items and later nodes do not start. What it cannot do on the HTTP Request V3 node today is abort the one request already in flight, because the cancel signal is never passed to the HTTP client. Stop prevents new work; it does not recall sent work.

### Will a node Timeout stop the server from completing the work?

Not always. A timeout closes your socket, and many servers abort the handler on disconnect — but some keep processing and commit anyway. That is why the timeout (Step 2) must pair with idempotency keys and check-before-write (Step 3): the timeout shrinks the window, and the design makes completion inside the window harmless.

### Is this fixed in a newer n8n version?

Not as of December 19, 2026. Issue #48253 is open, reproduced on master 3.7.0, and names no fixed release. The expected fix forwards `getExecutionCancelSignal()` into Axios and re-checks cancellation before Continue On Fail converts it. Watch the issue, and re-run the Step 1 test after upgrading — the socket should close at the moment you press Stop.
