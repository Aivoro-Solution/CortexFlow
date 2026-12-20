---
title: "Fix n8n ?.[key] Expression Returning undefined"
description: "An n8n expression like $json.users?.[key]?.toSentenceCase() returns undefined. Split the lookup from the extension method. Here is the test."
date: 2026-12-20
category: automation
tags: ["n8n", "error-fix", "expressions", "debugging", "javascript"]
draft: false
featured: false
image: "/og/fix-n8n-expression-optional-chaining-bracket-undefined.webp"
---

An n8n expression such as `{{ $json.users?.[key]?.toSentenceCase() }}` returns `undefined` even when the key exists, because n8n rewrites the bracket lookup `[key]` into a dot lookup `.key` before running it. The fix today is to split the expression in two: resolve the value with a plain lookup first, then apply the extension method to that plain value in a second step. This was reported on December 18, 2026 in [GitHub issue #48123](https://github.com/n8n-io/n8n/issues/48123), reproduced on n8n master (3.7.0). By the end of this post you will know how to prove the bug in one minute, three workarounds that return the right value today, and the search that finds every affected expression in your workflows.

Quick definitions: **optional chaining** (`?.`) means "if the value on the left is missing, stop and return `undefined` instead of throwing an error." A **computed property** is a bracket lookup where the key comes from a variable — `users[key]` — as opposed to a fixed dot lookup, `users.alice`. An **expression extension method** is an n8n-added helper such as `.toSentenceCase()` or `.sum()` that plain JavaScript does not have. All three ingredients together trigger this bug; remove any one of them and the expression works.

If your expression returns `undefined` for a different reason — a value that genuinely resolves to null inside a Code node, for example — start with [n8n Code node expressions resolving to null](/blog/fix-n8n-code-node-expressions-resolve-null/) instead. This post is only about the silent wrong-property lookup described below.

## What does the bug look like in a real workflow?

The symptom is a value that should exist coming back empty, with no error anywhere: the execution succeeds, the node output shows `undefined` or a blank field, and the data you can see in the input panel plainly contains the key you asked for. Optional chaining makes it worse, because `?.` is designed to swallow missing values quietly — so the wrong lookup and a genuinely missing key look identical in the output.

The exact reproduction from the report uses this input:

```json
{ "users": { "alice": "ALICE" } }
```

and this expression, where `k` holds the string `"alice"`:

```javascript
{{ ((k) => $json.users?.[k]?.toSentenceCase())("alice") }}
```

Expected result: `"Alice"`. Actual result: `undefined`. The same shape fails with array indexes — `$json.items?.[idx]?.sum()` — and with any n8n extension method at the end of the chain. Two clues separate this bug from a real missing key. First, the plain lookup without the extension method, `{{ $json.users?.[k] }}`, returns `"ALICE"` correctly. Second, the fixed dot version, `{{ $json.users?.alice?.toSentenceCase() }}`, also works. Only the combination — optional chain, bracket key from a variable, extension method — fails.

> **Warning:** Because the failure is silent, downstream nodes receive `undefined` and keep running. An IF node comparing against that value takes the false branch, an Edit Fields node writes an empty field, and a message node sends a blank name. Treat any `?.[` expression ending in an extension method as suspect until you have run the Step 1 test on it.

## Why does ?.[key] look up the wrong property?

The root cause is in how n8n prepares expressions for its extension methods. Before an expression runs, `extendTransform` in `packages/workflow/src/extensions/expression-extension.ts` rewrites the parsed code so extension methods like `.toSentenceCase()` work. Inside `visitChainExpression`, it rebuilds each member access with `types.builders.memberExpression(valueMemberExpression, currentNode.property)` — and never passes the original node's `computed` flag.

In the parsed tree, `users[k]` and `users.k` differ by exactly that flag: `computed: true` means "evaluate `k` and use its value as the key," while `computed: false` means "the key is literally the word `k`." Because the rebuilt node defaults to `computed: false`, the transform emits `window.chainValue1.key` instead of `window.chainValue1[key]`. Your workflow then looks for a property actually named `key` (or `k`, or `idx`) inside `users`, finds nothing, and optional chaining politely returns `undefined`. The reporter verified the emitted code directly: `extendTransform('$json.users?.[key]?.toLowerCase()')?.code` produces `window.chainValue1.key`, and the bug reproduces across all three expression engines — legacy, QuickJS, and VM — so switching engines does not help.

![Fig 1 — The key press: a key card carrying the variable key slides into the bracket slot above a row of user drawers, but the press rewrites the bracket slot into a fixed dot pin that points at the drawer literally named after the variable — which is empty, so the output tray stays empty and the result is undefined. The orange lever is the workaround: split the lookup from the extension method so the key card reaches the correct drawer. Readout uses the report's own test: key "alice", looks up .k, result undefined, expected "Alice".](/figures/fix-n8n-expression-optional-chaining-bracket-undefined-key-press.svg)

The expected fix is small: preserve `computed: true` when rebuilding `MemberExpression` and `OptionalMemberExpression` nodes, so `$json.users?.[k]?.toSentenceCase()` evaluates to `"Alice"`. As of December 20, 2026 the issue is open and no fixed release is named, so the steps below are how you get correct values until it ships.

## Step 1 - Prove it with the two-expression test

Before changing anything, confirm this is your bug. The test takes one minute and needs no workflow changes:

1. Open any node whose expression shows the wrong empty value, and note the input data in the left panel. Confirm the key you are looking up actually exists there — if it does not, you have a data problem, not this bug.
2. In a scratch Edit Fields node fed the same input, evaluate the plain lookup with no extension method: `{{ $json.users?.[$json.key] }}` (adjust the path and key source to yours). If this returns the value, your data and your key are fine.
3. Now add the extension method back: `{{ $json.users?.[$json.key]?.toSentenceCase() }}`. If the value collapses to `undefined`, you have reproduced the bug: the only difference between the two expressions is the extension method that triggers the rewrite.

One more reading confirms it: replace the variable key with the literal property name — `{{ $json.users?.alice?.toSentenceCase() }}`. If that returns the formatted value, the dot path works and only the computed bracket path is broken, which is exactly the reported defect. If step 2 already returns `undefined`, stop here and debug the data path instead — [the n8n items and expressions mental model](/blog/n8n-items-expressions-mental-model/) covers how `$json` pairing decides which item your expression actually reads.

## Step 2 - Split the lookup from the extension method

The reliable fix is to never put a computed bracket lookup and an extension method in the same optional chain. Do the lookup in one field, then format the plain result in the next:

![A bunch of metal keys on a keyring — the expression equivalent of a dynamic key: the right key exists, but the lookup must use its value, not its name](/images/fix-n8n-expression-optional-chaining-bracket-undefined/photo1.webp)

1. In an **Edit Fields (Set)** node, add a field `rawValue` with the plain lookup and no extension method: `{{ $json.users?.[$json.key] }}`. Because no extension method is present, the faulty rewrite never runs, and the bracket lookup evaluates the variable key correctly.
2. In the same node (fields evaluate in order) or a second Edit Fields node, add `displayValue` with the extension method applied to the plain field: `{{ $json.rawValue?.toSentenceCase() }}`. This chain has no computed bracket step, so nothing is rewritten incorrectly.
3. Point downstream nodes at `displayValue`. Keep `rawValue` in the item during debugging — when a value looks wrong later, you can see whether the lookup or the formatting failed.

The same split works for array indexes and numeric helpers: resolve `{{ $json.items?.[$json.idx] }}` into a field first, then apply `.sum()` or any other extension to that field. If the value you need is buried deeper — `users[key].profile.name` — resolve the whole bracket path in step 1 and format the leaf in step 2.

> **Note:** Adding a fallback such as `?? ""` or `|| "unknown"` at the end of the broken expression hides the bug instead of fixing it. The lookup still reads the wrong property; you just stop noticing. Split first, then add fallbacks for genuinely missing keys.

## Step 3 - Use a Code node when the lookup is complex

When the key logic is more than one bracket step — nested objects, keys built from other fields, loops over several keys — move the lookup into a **Code** node, which runs real JavaScript and never passes through the expression transform:

```javascript
const key = $json.key;
const value = $json.users?.[key];

return [{
  json: {
    ...$json,
    displayValue: value ? value.toLowerCase().replace(/^./, c => c.toUpperCase()) : undefined,
  },
}];
```

Here `users?.[key]` is ordinary JavaScript optional chaining with a computed key, and it returns `"ALICE"` for the report's input. The manual sentence-case line replaces `.toSentenceCase()` because n8n extension methods do not exist inside the Code node — write the formatting with standard JavaScript string methods, or return the raw value and format it in a following Edit Fields node as in Step 2. A Code node also gives you a place to log the key and the looked-up value while debugging, which the expression editor does not. If you then hit paired-item errors wiring the Code node's output downstream, [fixing "Cannot resolve paired item"](/blog/fix-n8n-cannot-resolve-paired-item/) covers the usual causes.

## Step 4 - Audit every workflow for ?.[ patterns

One fixed expression is not enough if the pattern is copy-pasted across workflows. The dangerous shape is specific — an optional chain containing a bracket lookup with a variable key, in an expression that also uses an extension method — so you can search for it mechanically:

1. Export your workflows (n8n CLI `export:workflow` or the editor's download) and search the JSON for the bracket-after-question-mark pattern:

```bash
grep -rn "?\.\[" workflows/
```

2. For each hit, check whether the same expression also calls an extension method — `.toSentenceCase()`, `.sum()`, `.toDateTime()`, and the other helpers listed in the expression editor. A `?.[` lookup with no extension method is not affected by this bug; leave it alone.
3. Apply the Step 2 split to each affected expression, then re-run the Step 1 test on one known input per workflow.

While you are auditing silent-`undefined` expressions, check the neighbouring trap too: [DateTime diffTo silently returning undefined](/blog/fix-n8n-datetime-diffto-silent-undefined/) produces the same "empty value, no error" symptom through a completely different mechanism, and the two are easy to confuse in a long workflow.

![Two house keys on a keyring — auditing expressions means checking each dynamic key lookup picks the key it claims to pick](/images/fix-n8n-expression-optional-chaining-bracket-undefined/photo2.webp)

## Step 5 - Verify the fix and watch the tracker

Re-run the Step 1 test end to end on the fixed workflow:

1. Input `{ "users": { "alice": "ALICE" } }` with key `"alice"` → `rawValue` shows `"ALICE"` and `displayValue` shows `"Alice"`.
2. Change the key to one that does not exist, such as `"bob"` → both fields return `undefined`, which is now correct behaviour: the key is genuinely missing, and your fallback handling (if any) should take over.
3. Run the production path once with real data and check the first downstream node that consumes the value — the branch, message, or record that previously received the silent `undefined`.

Then watch [issue #48123](https://github.com/n8n-io/n8n/issues/48123). When a release preserves the `computed` flag in the transform, the original one-line expression starts returning `"Alice"` again. You can simplify back to a single expression at that point — but keep the Step 1 test in your notes, because it is the fastest way to confirm the fix actually reached your instance after upgrading.

## What this post does not cover

The report is specific to optional chains with a computed identifier key (`?.[k]`, `?.[idx]`) in expressions that use an n8n extension method, reproduced on master 3.7.0 across the legacy, QuickJS, and VM engines. Plain bracket lookups without an extension method, fixed dot lookups, and non-optional chains were not shown to fail — the Step 1 test is how you tell your case apart. The report also does not cover bracket lookups with a string literal key (`?.["alice"]`), so test that shape on your own instance before relying on it. And if your expression returns `undefined` because the input item itself is not what you think it is, no expression fix will help — that is a data-flow problem, not this bug.

## Key Takeaways

1. **`?.[key]` plus an extension method silently reads the wrong property** — the expression transform drops the `computed` flag, so `[k]` becomes `.k` and the lookup returns `undefined` (GH #48123, Dec 18, 2026).
2. **Split the expression**: resolve the bracket lookup into a plain field first, then apply `.toSentenceCase()`, `.sum()`, or any extension method to that field in a second step.
3. **A Code node sidesteps the bug entirely** — real JavaScript optional chaining with a computed key works; format with standard string methods or a following Edit Fields node.
4. **Audit with `grep "?\.\["`** on exported workflows, and fix only the hits that also use an extension method — plain bracket lookups are unaffected.

Next: run the Step 1 two-expression test on the workflow where you first noticed the blank value. If the plain lookup returns data and the extension version does not, apply the Step 2 split before the next production run — every run until then is writing `undefined` somewhere downstream.

*Images: Pittigrilli (CC BY-SA 4.0) and Alejandro Navarro López (CC0), via Wikimedia Commons.*

## FAQ

### Does this bug affect expressions without optional chaining?

The reported defect lives in `visitChainExpression`, the code path that rewrites optional chains, so a plain computed lookup such as `$json.users[key]` without `?.` is not the reported failure. The Step 1 test settles it for your case: if the plain lookup returns the value and only the `?.[…]?.method()` version fails, you are looking at this bug.

### Why does the plain lookup work but the formatted one fail?

Because the faulty rewrite only runs when the expression uses an n8n extension method such as `.toSentenceCase()`. Without an extension method, n8n never rebuilds the member access, so `[key]` stays a computed lookup and returns the value. Adding the extension method triggers the rebuild that drops `computed: true` and turns `[key]` into `.key`.

### Is this fixed in a newer n8n version?

Not as of December 20, 2026. Issue #48123 is open, reproduced on master 3.7.0 across all three expression engines, and names no fixed release. The expected fix preserves the `computed` flag when rebuilding member expressions in `expression-extension.ts`. After upgrading, re-run the Step 1 test — the original expression should return `"Alice"` for the report's input.

### Can I just remove the ?. and keep the extension method?

Removing optional chaining changes the failure mode rather than fixing the lookup: if the parent object is ever missing, the expression throws instead of returning `undefined`, and the report does not establish that non-optional computed chains are rewritten correctly in every case. The split in Step 2 keeps the safe `?.` behaviour and is verified by the Step 1 test, so prefer it.
