---
title: "Fix n8n Error Workflow Dropping 401s: httpCode Arrives as a String"
description: "Your n8n error workflow filter for 401 never fires because execution.error.httpCode is the string \"401\", not a number. Normalize it once at entry."
date: 2026-12-09
category: automation
tags: ["n8n", "error-fix", "error-workflow", "http", "credentials"]
draft: false
featured: false
image: "/og/fix-n8n-error-workflow-httpcode-string-401.webp"
---

Your error workflow is supposed to catch dead credentials — a 401 or 403 from an API — and alert you before retries pile up. Instead the alert never arrives, and the error workflow's own executions look clean. In a measured test on n8n 2.49.9 (community.n8n.io, December 5, 2026), the cause was one type mismatch: `execution.error.httpCode` arrived as the string `"401"`, not the number `401`, so a filter comparing it to a number silently sent the exact case it was built for down the false branch. By the end of this post you will normalize that field once at the entry of your error workflow and test it with a real failure instead of sample data.

Quick definitions: an **error workflow** is a separate workflow starting with an **Error Trigger** node; n8n runs it when a production execution of a watched workflow fails. `execution.error` is the failure object it receives, carrying fields such as `message`, `stack`, and — for HTTP failures — `httpCode`. A **401** means the API rejected the credential; a **403** means it accepted the identity but refused permission.

## The symptom: the 401 filter takes the false branch

The reported setup is simple: an HTTP Request node with a Header Auth credential holding a deliberately fake value, pointed at a local stub that always answers 401. The watched workflow fails as expected. The error workflow fires. But an If node filtering for 401/403 sends the run down the false branch, and the alert is silently dropped.

Testing the same real execution three ways shows why:

```js
{{ $json.execution.error.httpCode === 401 }}          // false — value is "401"
{{ Number($json.execution.error.httpCode) === 401 }}  // true
{{ $json.execution.error.httpCode >= 400 }}           // true — range checks coerce
```

That third line is why this survives smoke tests. A range guard passes, so the workflow looks correct, while a strict equality guard — the natural way to write "is this a 401?" — fails. Inside an If node the result also depends on whether type conversion is enabled for the condition, so two error workflows that look identical can behave differently.

Two related traps came out of the same measurement:

- **Manual "Test workflow" runs carry no `httpCode` at all.** The sample data has no real `execution.error`, so the field is `undefined` and falls into the default branch. A green manual test only proves the fallback path works; it never exercises the 401 path.
- **On n8n 2.x the error workflow has to be published.** Unpublished, it does not appear in the Error Workflow dropdown, and if selected another way it never fires — no error, no execution. If your handler never runs at all, check this before debugging filters.

## The root cause: a status code typed as text

HTTP status codes are numbers, but n8n's error object carries `httpCode` as a string. Nothing warns you: the value displays as `401` in the execution view either way, and loose comparisons (`==`, `>=`) coerce it and pass. Only strict equality (`===`) and typed If conditions expose the mismatch — and they fail closed, dropping the alert instead of raising an error. Nobody watches an error workflow's own executions, so a fail-closed filter there can hide dead credentials indefinitely.

Note the limits of the evidence: one n8n version (2.49.9), one node type, a stub destination. A real provider may report differently, and non-HTTP errors have no `httpCode` at all. The fix below handles all three cases regardless.

## Step 1 - Normalize the status once, at the entry

Put a Code node immediately after the Error Trigger, before any filter, and coerce the field to a number there. Every node downstream then routes on a value with a known type:

```js
const raw = $json?.execution?.error?.httpCode;
const code = Number(raw);

return [{
  json: {
    ...$json,
    http_code: Number.isFinite(code) ? code : 0,
    http_code_raw: raw ?? null,
    is_test_run: !$json?.execution?.error,
  },
}];
```

Here is what each part does:

- `Number(raw)` turns `"401"` into `401`, so `http_code === 401` is true.
- `Number.isFinite(code) ? code : 0` maps a missing or non-numeric code to `0` instead of `NaN`, so downstream comparisons stay predictable.
- `http_code_raw` keeps the original value for logs, so you can still see exactly what n8n sent.
- `is_test_run` flags manual sample runs, which have no `execution.error` — route those to a visible "test" branch instead of letting them masquerade as real failures or throw when a later node reads the error node name.

Route on `http_code` everywhere below this node. Never read `execution.error.httpCode` directly in a filter again.

## Step 2 - Give 0 its own branch

A `http_code` of `0` means "no HTTP status" — a timeout, a connection failure, a Code node throw, or a trigger failure (which arrives as a `trigger` object instead of `execution`). Do not let `0` fall through into a "server error" branch, or timeouts get mislabeled as 5xx and routed to the wrong response. Branch explicitly:

| `http_code` | Meaning | Typical action |
|---|---|---|
| 401, 403 | Credential dead or permission refused | Alert a human; block retries — a retry replays the dead sign-in |
| 429 | Rate limited | Wait and retry later |
| 500–599 | Provider-side failure | Retry with backoff |
| 0 | No HTTP status (timeout, network, non-HTTP error) | Alert with the error message; do not assume a status |

Route on the code only. If the 401 branch also filters on message text, a provider that returns 401 with an empty body still gets dropped — put message text in the human-review branch, not in the gate.

If your alert should also guard against spam from a workflow failing every minute, the [uptime monitor and incident escalation template](/templates/uptime-monitor-incident-escalation/) applies the same normalize-then-route pattern with escalation built in.

## Step 3 - Publish the error workflow and point workflows at it

1. Publish the error workflow (on n8n 2.x an unpublished handler never fires).
2. In each watched workflow, open **Settings → Error workflow** and select the handler.
3. Confirm the handler's first nodes are Error Trigger → the normalize Code node from Step 1 → your filters.

## Verify it worked

Do not verify with the manual Test button — its sample data has no `httpCode`, so it cannot prove the 401 path. Force a real failure instead:

1. Create a scratch workflow with an HTTP Request node using a Header Auth credential with a fake value, pointed at any endpoint that returns 401, and set its Error workflow to your handler.
2. Run it as a production execution (activate it on a schedule or webhook trigger; manual runs do not trigger error workflows).
3. Open the handler's execution: `http_code` should be the number `401`, `http_code_raw` the string `"401"`, and the run should take the 401 branch.

Then run the rest of the matrix that actually catches this class of bug: a real 500, a timeout (expect `http_code: 0` on its own branch), and a 401 with an empty body (expect the 401 branch, since routing is on code only).

## Prevent it next time

**Normalize untrusted types once at the boundary, then never compare raw fields again.** Any field that arrives from another system — an error object, a webhook payload, an API response — can carry numbers as strings, and strict comparisons will fail silently rather than loudly. One coercion node at the entry of the workflow removes the whole class. The same discipline applies to the receiving end of your alerts: assert every payload carries an execution id and a non-empty error message, and drop anything that does not, with one log line — a malformed payload becomes loud instead of silent. The instance-log side has its own version of this noise problem, where user mistakes and 4xx responses page you as errors — see [Fix n8n Error-Level Log Alerts Firing for User Mistakes and 4xx Responses](/blog/fix-n8n-error-log-alerts-user-errors/).

## FAQ

### Why does `httpCode >= 400` work but `httpCode === 401` fail?

Because `"401" >= 400` coerces the string to a number before comparing, while `===` checks type first and `"401"` is not the number `401`. Range guards passing is exactly why this bug hides through smoke tests.

### My error workflow never fires at all. Is this the same bug?

Probably not — check publishing first. On n8n 2.x the error workflow must be published to appear in the dropdown and to run; also confirm the watched workflow failed in a production execution, since manual test runs do not trigger error workflows.

### What should timeouts and non-HTTP errors do?

They have no `httpCode`, so the normalize step maps them to `0`. Give `0` its own branch that alerts with the error message instead of guessing a status class.

### Does this affect every n8n version?

The measurement is from n8n 2.49.9 with an HTTP Request node. Other versions or node types may type the field differently, which is precisely why normalizing at entry is the safe fix: it is correct whether the value arrives as `"401"`, `401`, or not at all.

## Key Takeaways

1. **`execution.error.httpCode` can arrive as the string `"401"`** — strict equality against a number fails, and a 401 filter drops the exact case it was built for.
2. **Normalize once at the entry** with a Code node (`Number(...)`, missing → `0`, keep the raw value), then route only on the normalized field.
3. **Give `0` (no HTTP status) its own branch** so timeouts are not mislabeled as server errors, and route on code only, never message text.
4. **Test with a real production failure, not sample data** — manual runs carry no `httpCode`, and on n8n 2.x the handler must be published to fire at all.

Next step: open your existing error workflow, add the normalize node after the Error Trigger, and force one real 401 through it today — if the alert branch lights up, your dead-credential safety net is actually connected. When you force that test 401, use a credential whose keys genuinely fail: the WooCommerce credential test can report 401 for valid keys, as covered in [Fix n8n WooCommerce Credential Test Failing with 401 When Your Keys Actually Work](/blog/fix-n8n-woocommerce-credential-test-401/).

Source: [community.n8n.io — What n8n 2.49.9 actually sends to an Error Workflow when a credential dies](https://community.n8n.io/t/what-n8n-2-49-9-actually-sends-to-an-error-workflow-when-a-credential-dies-i-measured-it-3-things-that-surprised-me/333693) (December 5, 2026; follow-up measurements December 8, 2026).
