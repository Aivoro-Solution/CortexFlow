---
title: "Fix n8n Data Table \"Not Readable\" Error After Moving a Workflow"
description: "n8n's Data Table node reports the table is not readable when workflow and table sit in different projects. Re-pick the table From List to fix it."
date: 2026-12-05
category: automation
tags: ["n8n", "error-fix", "data-tables", "projects"]
draft: false
featured: false
image: "/og/fix-n8n-data-table-not-readable.webp"
---

Your Data Table node worked yesterday. Today it fails with a "not readable" error, even though the table still exists and the ID in the node looks correct. The usual trigger is not a broken table — it is a project mismatch: the workflow now runs in a different project than the table it points at. By the end of this post you will know how to confirm that in under a minute, re-point the node at a table it can actually reach, and audit the rest of the workflow for the same trap.

Quick definitions: a **Data Table** is n8n's built-in structured storage — small tables with named columns that live inside n8n itself, read and written by the Data Table node. A **project** is n8n's grouping for workflows, credentials, and data tables; every data table belongs to exactly one project. The node's **Data table** field is a resource locator: pick **From List**, reference **By ID**, or reference **By Name**.

## The symptom: the table exists, the node cannot read it

The reported case (community.n8n.io thread 328014, November 11, 2026) is a Data Table node failing with a not-readable error while the table is plainly visible in the editor. The accepted explanation in the thread is that the node is looking for the table in the wrong place, not that the ID is malformed.

Two setup changes produce this failure:

- The workflow was duplicated or moved into another project, but its Data Table nodes still carry table IDs from the original project.
- The table ID was copied from somewhere else — another workflow, another project, a doc — and pasted into the node with By ID mode.

A third, look-alike cause: the table was deleted and recreated. The new table gets a fresh ID, so the old ID stored in the node points at nothing the workflow can read, and the failure looks identical.

## The root cause: data tables are project-scoped

Data tables belong to a project, and the Data Table node only finds tables inside the project the workflow is running from. A table ID is therefore not a global address — it only resolves inside its own project. When a workflow moves to a new project, its stored IDs travel with it, but the tables do not, so every lookup lands outside the project boundary and fails as not readable.

This is also why the failure survives a careful visual check. The ID string in the node is unchanged and correctly formatted; what changed is the project context around it. The node is not reporting corruption. It is reporting that, from this workflow's project, that table is not reachable.

![Isometric figure of two project cabinets separated by a boundary wall; the workflow block stops at the wall because the highlighted data-table drawer sits in the other project](/figures/fix-n8n-data-table-not-readable-project-cabinets.svg)

*Fig 1 — The project cabinets: the workflow block stops at the project boundary wall because the lit data-table drawer lives in the other project. Notice that nothing is broken — the drawer is simply on the wrong side of the wall, which is why re-picking the table inside the workflow's project is the fix.*

Note the boundary of this bug: it fails loudly. If your Data Table node instead returns rows from the *wrong* table without any error, that is the separate By Name substring bug covered in [Fix n8n Data Table "By Name" Reading or Writing the Wrong Table](/blog/fix-n8n-data-table-by-name-wrong-table/). If a lookup dies with a multiple-matches error, see [Fix n8n "Multiple Matches Found" Error: Data Table Get Row(s) Breaks Item Pairing](/blog/fix-n8n-data-table-multiple-matches-found/).

## Step 1 - Confirm the project mismatch

Open the failing Data Table node and set the **Data table** field mode to **From List**, then open the dropdown. The list is already filtered to the tables this workflow can reach, which makes it a one-step diagnostic:

- **Your table appears in the list:** the table is in the right project, but the stored reference is stale — most likely the table was deleted and recreated, so the node holds the old ID. Go to Step 2.
- **The list is empty, or your table is missing from it:** the table lives in another project. Go to Step 3.

Do not retype the ID by hand as a test. A pasted ID carries no project information, so it cannot distinguish the two cases — the dropdown can.

## Step 2 - Re-pick the table From List

With the mode still set to **From List**, select the table from the dropdown. Picking from the list stores the table's current ID for this project, which replaces any stale or copied ID in one action.

If you prefer By ID mode, copy the ID from the table's URL in the editor, which has the form `/projects/<project>/datatables/<id>` — the last segment is the ID. Check the `<project>` segment while you are there: it tells you which project the table actually belongs to, which is the fact Step 1 was testing.

Repeat this for every Data Table node in the workflow, reads and writes alike, then save and publish so production executions run the corrected version.

## Step 3 - Put the workflow and the table in the same project

If the dropdown was empty, no ID edit will fix the node — the table is simply not in this workflow's project. Move one side so they match:

- **Move the workflow** into the project that holds the table, if the table is shared by other workflows there.
- **Move the table** into the workflow's project, if this workflow is its main consumer.

After the move, open the node again and pick the table From List as in Step 2, so the stored reference is the ID as resolved inside the now-shared project. Moving a workflow between projects is exactly the action that created this bug, so treat the re-pick as part of the move, not an optional cleanup.

## Step 4 - Audit your other workflows

One repaired workflow does not mean the instance is clean — any workflow duplicated or moved in the same session carries the same stale references. Export a workflow's JSON from the editor and search it for the Data Table parameter:

```bash
grep -n "dataTableId" workflow.json
```

Replace `workflow.json` with your exported file. Each hit is a Data Table node reference; open the nodes it names and confirm each one resolves From List inside the workflow's project. Start with workflows that write or delete rows, since those fail the same way but with higher stakes.

## Step 5 - Verify the fix worked

Run the workflow once with the repaired node. A `Get row(s)` operation must return the table's rows instead of the not-readable error. To make the check unambiguous, add a clearly labeled marker row to the table first, run the workflow, and confirm the marker comes back — then delete the marker row.

For write operations, insert a labeled test row through the fixed node, open the table, and confirm the row landed there. If the node still fails after a From List re-pick inside a matched project, you are looking at a different problem than the one in this post; re-check the exact error text before changing anything else.

## Prevent it next time

Make **From List** your default way to reference data tables. The dropdown only offers tables the workflow can reach, so it cannot produce a cross-project reference in the first place. Reserve pasted IDs for cases where you have just read the ID off the table's own `/projects/<project>/datatables/<id>` URL — and even then, glance at the project segment.

Two habits close the remaining gaps. After duplicating or moving a workflow between projects, re-pick every Data Table node before the first production run. After deleting and recreating a table, update every node that referenced it, because the recreated table has a new ID even when the name and columns are identical. While you are auditing table references, check date columns too: a [Data Table import storing dates in the last workflow's timezone](/blog/fix-n8n-data-table-import-timezone-last-workflow/) fails silently where this error fails loudly, so a table can be perfectly readable and still hold shifted instants.

## Key Takeaways

1. **Not readable usually means wrong project, not a broken table.** Data tables belong to a project, and the node only finds tables inside the workflow's project (community.n8n.io t/328014).
2. **The From List dropdown is the diagnostic.** If your table is listed, the stored ID is stale; if the list is empty, the table is in another project.
3. **Re-picking From List is the fix for stale IDs.** It stores the current ID as resolved in this project — including after a table was deleted and recreated.
4. **Project moves need a re-pick.** After moving or duplicating a workflow, re-select its tables; audit exports with `grep -n "dataTableId" workflow.json`.

Next step: open the workflow that failed, switch its Data Table node to From List, and check whether your table is in the dropdown — that one look tells you which fix you need.

*Sources: [community.n8n.io t/328014 — Data Table Not Readable](https://community.n8n.io/t/data-table-not-readable/328014/4).*
