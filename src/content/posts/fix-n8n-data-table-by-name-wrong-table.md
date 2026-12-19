---
title: "Fix n8n Data Table \"By Name\" Reading or Writing the Wrong Table"
description: "n8n's Data Table By Name mode matches substrings, so it can silently use the wrong table. Switch to By ID and audit colliding table names."
date: 2026-11-30
category: automation
tags: ["n8n", "error-fix", "data-tables", "database"]
draft: false
featured: false
image: "/og/fix-n8n-data-table-by-name-wrong-table.webp"
---

Your workflow asks for the `demo_name` table and gets rows from `DEMO_NAME_kopie` instead — no error, no warning, just the wrong data. Worse, which table wins can flip after someone edits a row, so the same workflow returns different results on different days. This is a confirmed n8n bug in how the Data Table node resolves a table "By Name" (GitHub issue #45684, filed November 30, 2026). By the end of this post you will know how to confirm you have it, switch your nodes to an exact lookup, and verify the right table answers every time.

Quick definitions: a **Data Table** is n8n's built-in structured storage — small tables with named columns that live inside n8n itself, read and written by the Data Table node. The node's **Data table** field is a resource locator with three modes: pick **From List**, reference **By ID**, or reference **By Name**. Only the By Name mode has this bug.

## The symptom: correct workflow, wrong table, no error

The reported case (n8n 2.34.4, self-hosted Docker) uses two tables with the same column:

- `demo_name` with a row where `value = A`
- `DEMO_NAME_kopie` with a row where `value = B`

A Data Table node set to Resource `Row`, Operation `Get row(s)`, mode `By Name`, value `demo_name` returns **`B`** — the row from the other table. Then the reporter updates the row in `demo_name` to `A2`, runs the same workflow again, and now it returns `A2`. Nothing in the workflow changed; the table that was updated most recently wins.

That flip is the signature of this bug. There is no error message to search for, because from n8n's point of view nothing failed. The danger is not limited to reads: the same lookup runs before row inserts, updates, upserts, and deletes, so a workflow can silently write to — or delete from — a table it never named.

## The root cause: "By Name" is a substring search, not a lookup

In `packages/nodes-base/nodes/DataTable/common/utils.ts`, the `resolveDataTableId` function handles the name mode like this:

```ts
if (resourceLocator.mode === 'name') {
  const response = await aggregateProxy.getManyAndCount({
    filter: { name: resourceLocator.value.toLowerCase() },
    take: 1,
  });
  // ...
  return response.data[0].id; // No check that response.data[0].name equals the requested name
}
```

Two choices combine into the bug. First, the `name` filter is the same one behind the "List data tables" operation's **Filter by Name**, which the documentation describes as matching tables whose names *contain* the specified text, case-insensitive. So filtering for `demo_name` matches both `demo_name` and `DEMO_NAME_kopie`. Second, the code takes only the first result (`take: 1`) and uses its ID without ever checking that the returned name equals the name you asked for. Whichever matching table the list returns first — in practice, the most recently updated one — is the table your workflow uses.

For contrast, the **Create table** operation with **Reuse Existing Tables** performs the same kind of lookup and then explicitly compares the table name for equality. The node operations that resolve an existing table by name skip that comparison. The issue is open and tracked in Linear as of November 30, 2026; no fixed release has been named yet, so the workarounds below are the fix for now.

## Pick your fix

| Fix | What changes | Trade-off |
|---|---|---|
| **A. Reference the table By ID (preferred)** | The node uses the table's unique ID; no name matching happens | IDs are per instance — re-pick the table when promoting a workflow to another instance |
| **B. Pick the table From List** | Selecting the table in the dropdown stores its ID, same as A | Same as A; the editor shows the name, but the stored value is the ID |
| **C. Rename colliding tables** | No table name is a substring of another, so By Name can only match one table | Fragile — the next `_copy` or `_backup` table reintroduces the collision |

Fix A and B are the same underlying change: both store the table ID, so `resolveDataTableId` never enters the name branch. Use C only as a second layer of defense, or when an expression must supply the table name at runtime.

## Step 1 - Confirm you have this bug

List the data tables in the project and compare names case-insensitively. You have the bug's precondition if your By Name value appears inside another table's name — `orders` next to `orders_backup`, `demo_name` next to `DEMO_NAME_kopie`, and so on.

To prove it, run the reporter's marker test in a throwaway workflow: put a distinct value in a row of each colliding table, run a `Get row(s)` node in By Name mode, and see which marker comes back. Then update a row in the *other* table and run it again. If the returned marker flips, the lookup — not your data — is choosing the table.

## Step 2 - Switch every Data Table node to By ID

Open each Data Table node that uses By Name and change the **Data table** field:

1. Set the mode to **By ID**.
2. Paste the table's ID. You can copy it from the table's URL in the editor, which has the form `/projects/<project>/datatables/<id>` — the last segment is the ID.
3. Alternatively, set the mode to **From List** and pick the exact table from the dropdown; n8n stores the selected table's ID.

Repeat this for every Data Table node in the workflow — reads and writes alike, including Table operations such as Delete a data table. Then save and publish the workflow so production executions run the corrected version.

## Step 3 - Audit your other workflows

One fixed workflow does not mean the instance is clean. Export a workflow's JSON from the editor and search it for the Data Table parameter:

```bash
grep -n "dataTableId" workflow.json
```

Replace `workflow.json` with your exported file. For each hit, check the mode stored with it: `"mode": "name"` means that node still resolves by substring and needs Step 2; `"mode": "id"` or `"mode": "list"` means it already stores an exact ID. Work through every workflow that touches data tables, starting with the ones that write or delete rows.

## Step 4 - Verify the fix worked

Run the marker test again after the switch. With the node in By ID mode, `Get row(s)` must return the target table's marker. Now update a row in the *other* colliding table — the action that used to flip the result — and run the workflow once more. The returned marker must not change.

For write operations, insert a clearly labeled test row through the fixed node, open both tables, and confirm the row landed only in the target table. Delete the test row when you are done.

## Prevent it next time

Make By ID (or From List) your default for Data Table nodes, and treat By Name as the exception for expression-driven lookups. When you do need By Name, enforce a naming rule for the project: no table name may appear as a substring of another table name, ignoring case. That means avoiding the natural copy names — `orders` plus `orders_copy` is exactly the collision shape. Name copies so neither contains the other, for example `orders_live` and `orders_archive`. The same prefix-collision shape bites node names: [renaming a node silently rewrites references to similarly-named nodes](/blog/fix-n8n-rename-node-rewrites-similar-references/), so default pairs like `Code` and `Code1` deserve the same no-prefix rule.

Finally, re-run the Step 4 marker check whenever a new table is added to a project whose workflows still use By Name. The bug needs only one new colliding name to come back. If your Data Table node instead fails loudly with a multiple-matches error, that is a different problem — see [Fix n8n Data Table "Multiple Matches Found" Errors](/blog/fix-n8n-data-table-multiple-matches-found/).

## Key Takeaways

1. **By Name is a substring search.** `resolveDataTableId` filters tables by "name contains" (case-insensitive), takes the first result, and never checks for an exact name match (GH #45684).
2. **The failure is silent and unstable.** Reads and writes land on whichever colliding table was updated most recently, so results flip without any workflow change.
3. **By ID is the fix.** Reference the table by its ID — copied from the `/projects/<project>/datatables/<id>` URL — or pick it From List, which stores the ID.
4. **Audit by searching exports.** `grep -n "dataTableId" workflow.json` finds the nodes; any with `"mode": "name"` still need the switch.

Next step: open your most important Data Table workflow today, check the mode on each Data Table node, and switch any By Name node to By ID — then run the marker test to prove the right table answers.

*Sources: [GH #45684 — Data Table node: "By Name" lookup uses substring matching instead of exact match](https://github.com/n8n-io/n8n/issues/45684).*
