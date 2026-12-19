---
title: "Fix n8n 409 'There is a conflict with one of the webhooks' After Unpublishing the Old Copy"
description: "n8n returns 409 when a new copy of a webhook workflow publishes after the old one was unpublished. Archive the old workflow first — reporter-verified."
date: 2026-12-11
category: automation
tags: ["n8n", "error-fix", "webhook", "deployment", "409"]
draft: false
featured: false
image: "/og/fix-n8n-webhook-409-conflict-unpublish-copy.webp"
---

You unpublish the old workflow, publish its replacement on the same webhook path, and n8n answers `409 {"message":"There is a conflict with one of the webhooks."}` — even though nothing published uses that path any more. By the end of this post you will know why the old workflow's registration keeps blocking the new one, and the one extra API call that makes the deploy succeed on the first attempt.

Quick definitions: a **webhook path** is the URL suffix a Webhook node listens on, for example `my-hook` in `https://your-n8n/webhook/my-hook`. **Publishing** a workflow (also called activating it) registers that path so n8n answers it. A **409** is HTTP's "conflict" status — the server understood the request but refuses it because the resource state conflicts with it.

## The symptom: 409 on the new copy, 200 on the old one

The failure shape is specific, and it only shows up in a particular deploy pattern — replacing a workflow through the [n8n public API](https://docs.n8n.io/api/) by creating a *new* workflow (a new workflow ID) instead of updating the old one in place. The reporter hit it on n8n 3.4.3, self-hosted Docker with PostgreSQL, and documented it in [GitHub issue #47063](https://github.com/n8n-io/n8n/issues/47063), opened December 10, 2026:

1. Workflow A is published with a Webhook node on path `my-hook`, method POST.
2. Workflow B is created through the API: a copy of A, new ID, same path `my-hook`.
3. `POST /api/v1/workflows/{A}/deactivate` returns 200. A is unpublished.
4. Immediately, `POST /api/v1/workflows/{B}/activate` returns **409 "There is a conflict with one of the webhooks."**
5. The 409 lasts: four attempts over about 17 seconds were all refused.
6. `POST /api/v1/workflows/{A}/activate` — publishing the *old* workflow again — succeeds immediately.
7. A new attempt a few minutes later usually succeeds.

The same deploy stopped the reporter's production deploys three times in one week. A related thread on the [n8n community forum](https://community.n8n.io/t/self-conflicting-webhook-path-after-unpublish-cannot-republish-same-workflow-self-hosted-ce/329412) describes the same self-conflict after unpublishing.

## The root cause: the old registration outlives the unpublish

When you publish a workflow, n8n stores a webhook registration for its path. The publish check that produces the 409 ignores a stored registration only when it belongs to the **same workflow ID** being published. After workflow A is unpublished, its registration appears to stay stored for a while — so the new workflow B, with a different ID, conflicts with it, while A itself is allowed straight back in.

That explains every part of the symptom: the 409 persists for 15–20 seconds or more (the stale registration has not cleared yet), the old workflow republishes instantly (same ID, so the check skips its own registration), and a retry minutes later usually works (the registration has finally cleared). The issue is open as of December 10, 2026, with no fixed release named — so the fix below is a deploy-order workaround, not a version upgrade.

> **Warning:** Do not "fix" a stuck deploy by deleting the old workflow. The reporter keeps old versions archived on purpose, and deleting the only copy of a production workflow to free a webhook path trades a retryable 409 for an unrecoverable loss. Archive it instead — that is the step that actually clears the block.

## Step 1 - Confirm the path really is free

Before changing your deploy, rule out the boring cause: another published workflow still holding the path. List your workflows through the API and check which ones are active and which webhook paths they use:

```bash
curl -s -H "X-N8N-API-KEY: <your-api-key>" \
  "https://<your-n8n-host>/api/v1/workflows?limit=100" \
  | python3 -c "
import json, sys
for w in json.load(sys.stdin)['data']:
    if w.get('active'):
        print(w['id'], w['name'])
"
```

If no active workflow uses the path and the new copy still gets a 409, you are looking at the stale-registration bug, not a real conflict. If an active workflow *does* hold the path, fix that first — the 409 is doing its job.

## Step 2 - Archive the old workflow before publishing the new copy

This is the fix, verified by the reporter with timestamps from their deploy log. The order matters: **unpublish, then archive, then create and publish the new copy.** Archiving clears the stale registration immediately, where unpublishing alone leaves it behind for a while.

```bash
N8N_HOST="https://<your-n8n-host>"
API_KEY="<your-api-key>"
OLD_ID="<old-workflow-id>"

# 1. Unpublish the old workflow
curl -s -X POST -H "X-N8N-API-KEY: $API_KEY" \
  "$N8N_HOST/api/v1/workflows/$OLD_ID/deactivate"

# 2. Archive the old workflow — this is the step that frees the path
curl -s -X POST -H "X-N8N-API-KEY: $API_KEY" \
  "$N8N_HOST/api/v1/workflows/$OLD_ID/archive"

# 3. Create the new copy (new workflow ID, same webhook path)
curl -s -X POST -H "X-N8N-API-KEY: $API_KEY" \
  -H "Content-Type: application/json" \
  -d @workflow-b.json \
  "$N8N_HOST/api/v1/workflows"

# 4. Publish the new copy — succeeds on the first attempt
curl -s -X POST -H "X-N8N-API-KEY: $API_KEY" \
  "$N8N_HOST/api/v1/workflows/<new-workflow-id>/activate"
```

Here's what each step does:

- **Deactivate** stops the old workflow from executing, but its webhook registration lingers — that is the bug.
- **Archive** moves the old workflow out of the active set entirely, and the reporter's deploy log shows the publish succeeding one second later: archived at 13:04:45.546, new workflow created at 13:04:45.688, publish attempt at 13:04:46.000 returned OK.
- **Create, then activate** the new copy. Because the old registration is gone, the publish check finds no conflict.

With the old order (create new → unpublish old → publish new) the same deploy failed three times in one week. With archive inserted between unpublish and publish, the first run after the change succeeded immediately.

You should see the activate call return 200 with the workflow marked active. If it still returns 409, wait 60 seconds and retry once — the registration may still be draining on a loaded instance — but if the archive step ran, a retry should not be needed.

## Step 3 - Verify the new workflow owns the path

Send a real request to the webhook and confirm the new workflow answers it:

```bash
curl -s -X POST "https://<your-n8n-host>/webhook/my-hook" \
  -H "Content-Type: application/json" \
  -d '{"ping": true}'
```

You should see the response your new workflow produces — not the old workflow's, and not a 404. Then check the executions list in the n8n editor: the execution should belong to the new workflow ID. If the old workflow answers instead, its registration survived — re-check that the archive call returned 200 and that you archived the right ID. If the new workflow ID answers but with the old logic, the publish itself may not have landed: check the [draft vs published trap where workflow changes do not take effect in production](/blog/fix-n8n-workflow-changes-not-taking-effect/), and on Postgres the rarer [publishing silently failing when a trigger node ID exceeds 36 characters](/blog/fix-n8n-publish-silently-fails-long-trigger-node-id/).

## Step 4 - Make every deploy use the archive-first order

If your deploys create a new workflow per release instead of updating in place, bake the order into the deploy script so nobody has to remember it at 2 a.m.:

1. Deactivate the old workflow.
2. Archive the old workflow.
3. Create the new workflow.
4. Activate the new workflow.
5. If activation returns 409 anyway, retry with backoff (30 s, then 60 s) and alert — do not loop forever, and do not delete anything to force it through.

If you update the *same* workflow in place instead of creating a copy, this bug does not bite: the publish check ignores a registration that belongs to the same workflow ID. The archive-first order is only needed for the copy-and-replace deploy pattern.

![The webhook path gate: the old workflow's registration token still sits in the path slot after unpublish, blocking the new copy until the archive lever pulls it out](/figures/fix-n8n-webhook-409-conflict-unpublish-copy-path-gate.svg)

*Fig 1 — The path gate. Notice the old workflow's token still sitting in the webhook path slot after unpublish: the publish check only ignores a registration when it belongs to the same workflow ID, so the new copy is refused until the archive lever pulls the old token out.*

## What this does not fix

The archive-first order is a workaround for a bug that is still open. It does not change n8n's behavior, and it does not help if a *different* published workflow genuinely holds the path — that 409 is correct and must be resolved by unpublishing the real holder. The reporter also asked n8n for two upstream improvements: free the old workflow's webhook registration when it is unpublished, and name the workflow that still holds the path in the 409 body. Until one of those lands, the deploy order is the fix.

There is also a timing caveat: the 409 does not happen every time. It depends on timing, which is why it is easy to dismiss as a flake the first time it hits. Three failed production deploys in one week is the pattern to watch for — if your copy-and-replace deploys fail intermittently with this exact 409, assume it is this bug and switch the order. A different webhook failure is silent rather than loud: [Allowed Origins being ignored on dynamic webhook paths](/blog/fix-n8n-webhook-cors-ignored-dynamic-paths/) serves the webhook but drops the CORS allowlist.

## Key Takeaways

1. **A 409 after unpublishing is usually a stale registration, not a real conflict** — the old workflow's webhook registration lingers after deactivation, and the publish check only ignores registrations belonging to the same workflow ID.
2. **Archive the old workflow before publishing the new copy** — deactivate, archive, create, activate. The reporter's deploy log shows the publish succeeding one second after the archive.
3. **Verify with a real webhook call** — the activate call returning 200 is not enough; confirm the new workflow ID answers the path.
4. **In-place updates never hit this** — the bug only affects copy-and-replace deploys that create a new workflow ID for the same webhook path.

Next: if your deploys create a new workflow per release, add the archive step to the deploy script today — the next 409 will arrive on the deploy you least want it on. Watch [GitHub issue #47063](https://github.com/n8n-io/n8n/issues/47063) for the upstream fix; when it lands, the archive step becomes optional rather than required.
