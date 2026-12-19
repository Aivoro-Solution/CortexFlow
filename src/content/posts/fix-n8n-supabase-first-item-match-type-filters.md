---
title: "Fix n8n Supabase Delete and Update Filtering With the First Item's Match Type"
description: "n8n Supabase Delete or Update hits the wrong rows in a batch: Must Match is read from item 1 and its filters carry over. Here is the fix."
date: 2026-12-19
category: automation
tags: ["n8n", "error-fix", "supabase", "database", "data-safety"]
draft: false
featured: false
image: "/og/fix-n8n-supabase-first-item-match-type-filters.webp"
---

Your n8n Supabase **Delete** or **Update** works perfectly with one item — then deletes or updates the wrong rows when a batch flows through. Nothing errors. The execution is green, and the damage is in your table. This was reported on December 18, 2026 in [GitHub issue #48183](https://github.com/n8n-io/n8n/issues/48183) (found by code review on n8n master, Linear GHC-10000). By the end of this post you will know how to prove the bug is hitting you, three workarounds that make multi-item Supabase writes safe today, and the two-item test that keeps it from coming back.

Quick definitions: an **item** is one record flowing through an n8n workflow — a node that receives five items normally runs its logic once per item. **Must Match** (the node's `matchType` parameter) decides how Supabase filter conditions combine: **All Filters** means AND, **Any Filter** means OR. **PostgREST** is the REST API layer Supabase puts in front of PostgreSQL; the n8n Supabase node builds PostgREST query strings (`?status=eq.done&...`) from your filter conditions.

## The symptom: right with one item, wrong with two

The failure shape is exact, and it needs an expression to show up:

1. Your Supabase node (resource **Row**) receives **two or more items**.
2. **Must Match** is set by expression, for example `{{ $json.match }}`, and the items disagree — item 1 says `allFilters`, item 2 says `anyFilter`.
3. Item 2 is filtered with **item 1's match type**. Its own conditions are combined with AND when they should be OR, or the reverse.
4. On **Delete** and **Update**, item 2's request can also still carry **item 1's filters**, so both sets of conditions go out together.

A single item never shows this. Fixed (non-expression) values never show it either, because every item reads the same value anyway. That is why the bug survives manual testing: you test with one item, it works, you publish, and the first real batch writes to the wrong rows.

Three more parameters have the same defect:

| Operation | Parameter read from item 1 | What goes wrong |
|---|---|---|
| Create, Update | **Data to Send** (`dataToSend`) | Every row is written with item 1's column mapping |
| Delete, Update, Get Many | **Must Match** (`matchType`) | AND/OR comes from item 1, conditions from the current item |
| Get Many | **Limit** (`limit`) | Every item returns item 1's row count |
| Delete, Update | the query string itself | The previous item's filters are not cleared |

> **Warning:** Treat any multi-item Supabase **Delete** or **Update** that uses an expression in Must Match as unsafe until you apply a workaround below. A wrong AND/OR on a delete does not fail loudly — it deletes a different set of rows than the one you see in the editor.

## The root cause: parameters read at index 0 inside a per-item loop

Inside the Supabase node's per-item loop, several parameters are read with `getNodeParameter(..., 0)` — the first item — instead of the current item index. The filter conditions next to them (`filters.conditions`) are already read per item. So the node mixes two items in one request: conditions from the item being processed, match type from item 1.

Delete and Update add a second fault: the query string variable (`qs`) is not reset between items. With a fixed match type this goes unnoticed, because each item replaces the same keys. The moment the match type can differ per item, an `allFilters` item followed by an `anyFilter` item sends both filter sets in one request.

The fix is written and waiting: [PR #46510](https://github.com/n8n-io/n8n/pull/46510) ("Read row parameters with the current item index", open since December 6, 2026) reads the parameters at the current index and resets the query per item, with a regression test at `nodes/Supabase/tests/Supabase.perItem.test.ts`. As of December 19, 2026 it is not merged, so no released n8n version contains it yet. The workarounds below are how you stay correct until it ships.

![Fig 1 — The item press: a conveyor carries items 1, 2 and 3 into the Supabase press, but the Must Match dial is wired to the first item's tag, so every row is stamped with item 1's AND/OR setting. The orange reset lever is the workaround — run one item per execution so the dial always reads the item under the press.](/figures/fix-n8n-supabase-first-item-match-type-filters-item-press.svg)

## Step 1 - Prove it with the two-item test

Before changing anything, confirm this is your bug. It takes one minute and mirrors the reporter's reproduction:

1. Add a **Manual Trigger** and a **Code** node (or an **Edit Fields** node) that outputs two items:

```json
[
  { "match": "allFilters", "status": "done", "owner": "a" },
  { "match": "anyFilter", "status": "done", "owner": "b" }
]
```

2. Connect a Supabase node: resource **Row**, operation **Get Many** (read-only, so the test cannot damage data), **Must Match** set to `{{ $json.match }}`, with two conditions — `status equals {{ $json.status }}` and `owner equals {{ $json.owner }}`.
3. Run it against a table where you know the rows. Item 2 should return rows matching **either** condition. If it returns only rows matching **both**, item 2 used item 1's `allFilters` — you have the bug.

For Delete and Update, run the same shape against a throwaway table and check which rows were touched. If item 2's execution also removed a row that only item 1's conditions match, the query-string carryover is hitting you too.

## Step 2 - Make multi-item writes safe (pick one)

### Option A - One item per execution (best default)

Put a **Loop Over Items** node (Split In Batches) directly before the Supabase node and set **Batch Size** to `1`. Each execution of the Supabase node now receives exactly one item, so "the first item" is always the current item, and the query string starts empty every time. Both faults disappear without changing your expressions.

The cost is speed: a 500-item batch becomes 500 node executions. For deletes and updates, correctness is worth more than the seconds saved. For Get Many with a per-item Limit, batch size 1 is also the only option that keeps per-item limits.

### Option B - Split by match type, fixed values per branch

If only the match type varies, route items before they reach Supabase:

1. Add an **IF** node: `{{ $json.match }}` equals `allFilters`.
2. True branch → Supabase node with **Must Match: All Filters** (fixed, no expression).
3. False branch → a second Supabase node with **Must Match: Any Filter**.

Fixed values are read identically for every item, so the index-0 read is harmless. The conditions inside each node can stay expressions — they were always per-item. This keeps full batch speed, but it does not fix per-item **Data to Send** or **Limit**; those still need Option A.

### Option C - Call PostgREST directly with HTTP Request

For full per-item control, replace the Supabase node with an **HTTP Request** node. Each item builds its own URL, so nothing is shared between items:

```text
PATCH https://<your-project-ref>.supabase.co/rest/v1/<table>?status=eq.done&owner=eq.a
Headers:
  apikey: <your-supabase-api-key>
  Authorization: Bearer <your-supabase-api-key>
  Content-Type: application/json
  Prefer: return=representation
Body (JSON): { "archived": true }
```

Here is what each part does:

- `PATCH` updates, `DELETE` deletes, `GET` reads — the HTTP method is the operation.
- The query string is the filter: `status=eq.done` means "status equals done"; join conditions with `&` for AND, or use `or=(status.eq.done,owner.eq.a)` for OR.
- `apikey` and `Authorization` carry the same Supabase key the Supabase node uses; which key (anon vs service role) decides whether Row Level Security applies, exactly as with the node.
- `Prefer: return=representation` makes the response return the affected rows, so you can verify what was touched.

> **Note:** Use the same key type your Supabase credential uses. Switching to a service-role key in the HTTP node silently bypasses Row Level Security — a much bigger change than this bug fix.

If you instead drop to the Postgres node for custom SQL against the same database, watch for its own parameter trap: [Postgres query parameters splitting on commas inside values](/blog/fix-n8n-postgres-comma-query-parameter/) turns one bind value into two. And keep the two-item test from Step 1 in your toolbox generally — it is the same test that exposes the Data Table lookup throwing ["Multiple matches found" only when a second item arrives](/blog/fix-n8n-data-table-multiple-matches-found/).

## Step 3 - Verify the fix with the same two items

Re-run the Step 1 test through your chosen workaround:

1. Item 1 (`allFilters`) returns or touches only rows matching **both** conditions.
2. Item 2 (`anyFilter`) returns or touches rows matching **either** condition — and no row that matches only item 1's conditions.
3. For Create/Update, send two items with different **Data to Send** mappings and confirm each row got its own columns. For Get Many, send limits 1 and 5 and confirm the counts differ.

All three checks passing means every item is now processed with its own parameters.

## Prevent it next time

- **Watch the fix.** Issue #48183 (Linear GHC-10000) and PR #46510 are the trackers. When the PR merges and lands in a release, upgrade and remove the workaround — batch-size-1 loops are safe to keep, but they cost speed you no longer need to spend.
- **Audit the same pattern elsewhere.** This is a bug class, not a Supabase-only fault. The same first-item read was reported the same week in Notion v2 (#48185), Salesforce upsert (#48181), AWS DynamoDB (#48180), Elasticsearch (#48182) and Intercom (#48184), with fixes queued in PRs #46512, #46505 and #46506. If those nodes take expression-driven parameters from multi-item input, apply the same two-item test. Database nodes carry their own parameter traps in the same audit — the [Microsoft SQL node mistaking $123 in a bracketed table name for a missing query parameter](/blog/fix-n8n-mssql-bracketed-identifier-dollar-sign/) is the SQL Server member of this family.
- **Keep a two-item regression test.** Any workflow where a node's behavior depends on per-item expressions should be tested with at least two items that disagree. One-item tests structurally cannot catch this class of bug.

What this post does not cover: the reporter found the bug by reading the node code and reproducing it with a unit test on master (3.7.0), not from a production incident, and the PR's four regression tests fail without the change and pass with it. The workarounds follow directly from the mechanism — one item per execution makes index 0 correct by construction — but if your instance behaves differently on the Step 1 test, trust your test over this article and report it on #48183.

## FAQ

### Does this affect single-item workflows?

No. With one item, index 0 is the current item, and the query string starts empty. The bug needs two or more items plus an expression in Must Match, Data to Send, or Limit.

### My Must Match is fixed, not an expression. Am I safe?

For the match type, yes — every item reads the same fixed value. But check the other parameters: an expression in **Data to Send** (Create/Update) or **Limit** (Get Many) still reads item 1's value for every item. The Delete/Update filter carryover also needs a per-item match type to become visible, so a fully fixed configuration is unaffected.

### Is there a fixed n8n version?

Not as of December 19, 2026. PR #46510 is open and unmerged. Until it ships, Option A (Loop Over Items, batch size 1) is the safest default for Delete and Update.

## Key Takeaways

1. **The Supabase node reads Must Match, Data to Send and Limit from item 1** for every item, while conditions are per-item — so item 2's filter silently changes meaning.
2. **Delete and Update also carry the previous item's filters** when the match type varies per item. Wrong-row writes are the risk, not errors.
3. **Batch size 1 fixes everything today**: one item per execution makes the first item the current item and resets the query each time.
4. **Fixed values are safe; expressions are the trigger.** Split by match type or call PostgREST directly when you need per-item control at batch speed.
5. **Test with two disagreeing items.** One-item tests cannot catch this bug class — in Supabase or in the five other nodes reported with it.

Next step: run the two-item test from Step 1 against your busiest Supabase Delete or Update workflow today. If item 2 misbehaves, add the Loop Over Items node before the next scheduled run — then follow PR #46510 so you know when the workaround can come out.
