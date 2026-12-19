---
title: "Fix n8n Data Table Import Storing Dates in the Last Workflow's Timezone"
description: "Same CSV row 2026-02-01 09:00 stores as 09:00Z, 03:30Z or 14:00Z depending on the last workflow run. Here is the leak, and the offset fix."
date: 2026-12-16
category: automation
tags: ["n8n", "error-fix", "data-tables", "timezone"]
draft: false
featured: false
image: "/og/fix-n8n-data-table-import-timezone-last-workflow.webp"
---

Import the same one-row CSV into an n8n Data Table twice and you can get two different instants. After a UTC workflow runs, `2026-02-01 09:00` is stored as `2026-02-01T09:00:00.000Z`. After an Asia/Kolkata workflow runs, the identical row is stored as `2026-02-01T03:30:00.000Z`. Nothing in the CSV changed — the timezone of the last workflow that ran on the instance leaked into your import. This was reported on December 15, 2026 in [GitHub issue #47759](https://github.com/n8n-io/n8n/issues/47759), reproduced on n8n 3.6.0 (master, commit `1dd2835`). By the end of this post you will know how to prove it on your instance and how to make imports deterministic today.

Quick definitions: a **naive date** is a date-time string with no offset — `2026-02-01 09:00` says what the clock showed, not where. A **Data Table** is n8n's built-in table storage, with typed columns including a date type. An **offset** (`+05:30`, `-05:00`, `Z` for UTC) pins a clock reading to a place, so no parser has to guess.

## The symptom: one CSV, three stored times

The reproduction in issue #47759 is clean enough to run yourself. Create a Data Table "Shifts" with a string column `shift` and a date column `startsAt`, then import this file:

```csv
shift,startsAt
Morning shift,2026-02-01 09:00
```

What lands in the table depends only on which workflow ran most recently on the instance:

| Last workflow timezone | CSV value | Stored value |
|---|---|---|
| UTC | `2026-02-01 09:00` | `2026-02-01T09:00:00.000Z` |
| Asia/Kolkata | `2026-02-01 09:00` | `2026-02-01T03:30:00.000Z` |
| America/New_York (default) | `2026-02-01 09:00` | `2026-02-01T14:00:00.000Z` |

The arithmetic is correct in every row: 09:00 in Kolkata (UTC+5:30) really is 03:30 UTC, and 09:00 in New York in February (EST, UTC-5) really is 14:00 UTC. The bug is the premise — your import never said which timezone the clock reading belonged to, and n8n answered with whatever zone a previous, unrelated workflow left behind. On a shared instance, one user's workflow settings change how another user's data is stored. The insert-rows REST endpoint, `POST /projects/:projectId/data-tables/:id/insert`, shows the same behaviour, so API imports are not a safe detour.

This is a sibling of the [Date & Time node shifting naive dates by server timezone](/blog/fix-n8n-date-time-node-naive-date-server-timezone/) — same naive-date trap, different guessing mechanism. There the node guessed the server zone; here the importer guesses the last workflow's zone.

## The root cause: a process-wide Luxon default that is never restored

The likely cause named in the issue is two lines that set a global. When n8n evaluates expressions for a workflow, `WorkflowDataProxy` sets Luxon's process-wide default zone and does not restore it afterwards:

```typescript
// packages/workflow/src/workflow-data-proxy.ts:160
Settings.defaultZone = this.timezone;
```

The expression runtime does the same at `packages/@n8n/expression-runtime/src/runtime/context.ts:204`. Luxon is the date library n8n uses; `Settings.defaultZone` is a single value for the whole Node.js process, not per workflow, per user, or per request. Once a workflow with timezone Asia/Kolkata evaluates an expression, the process default is Asia/Kolkata until some other workflow overwrites it.

The Data Table service then parses your CSV date strings with Luxon **without specifying a zone** — `tryToParseDateTime`, reached through `validateFieldType` — so it silently inherits that leftover default. It does not use the instance timezone (`GENERIC_TIMEZONE`, America/New_York by default in the report) and it does not use UTC. It uses history.

![The leftover dial: an isometric import press where a CSV card slides under a timezone dial left set by the previous workflow, so the same 09:00 row is stamped 09:00, 03:30 or 14:00 UTC depending on where the dial was left. Notice the dial belongs to the last workflow, not to the import.](/figures/fix-n8n-data-table-import-timezone-last-workflow-leftover-dial.svg)

*Figure 1 — The leftover dial. The import press stamps each naive date with the timezone dial the last workflow left behind — UTC gives 09:00Z, Asia/Kolkata gives 03:30Z, America/New_York gives 14:00Z, from one identical CSV row.*

Two things this is **not**:

- **Not your CSV formatting.** `2026-02-01 09:00` is a perfectly readable naive date. The file is identical in all three rows; only instance history differs.
- **Not fixed by setting `GENERIC_TIMEZONE`.** The reporter's instance had it unset (default America/New_York), yet imports followed UTC and Asia/Kolkata workflows. The instance zone is not consulted on this path, so aligning it does not make imports deterministic.

## Step 1 - Put the offset in the CSV (best fix)

If you control the source file, stop sending naive dates. Append the offset of the timezone the clock reading belongs to, in ISO format:

```csv
shift,startsAt
Morning shift,2026-02-01T09:00:00+05:30
```

That row is 09:00 in Kolkata no matter what ran before it, and it stores as `2026-02-01T03:30:00.000Z` every time — because now the string itself carries the answer. For a UTC reading, write `2026-02-01T09:00:00Z`. This is the only fix that is immune to the leak rather than merely steering it, and it also protects you if the file is ever imported somewhere else.

If the CSV comes from a system you do not control, add the offset in a preprocessing step before import — a spreadsheet formula, a small script, or an n8n workflow that reads the file, rewrites the date column with the known source offset, and inserts the rows. The key is that the offset is added **explicitly from knowledge of the source**, never guessed from the value.

> **Warning:** Do not "fix" already-imported rows by adding a blanket offset. Rows imported after different workflows carry different shifts, so a single correction will corrupt the rows that were already right. Re-import from source with offsets, or audit row by row against the source file.

## Step 2 - If you must import naive dates, pin the leftover zone first

When the file cannot be changed and you know which timezone its readings belong to, you can set the leftover dial deliberately: run a throwaway workflow whose timezone is that zone, with an expression that forces evaluation, immediately before importing.

1. Create a workflow with a Manual Trigger and an Edit Fields node setting a field to `{{ $now.toISO() }}`.
2. In **Workflow settings**, set **Timezone** to the zone your CSV readings belong to — for example `Asia/Kolkata`.
3. Execute it once. This leaves `Settings.defaultZone` set to Asia/Kolkata.
4. Import the CSV straight away, before any other workflow runs on the instance.

Be honest about what this is: a stopgap that races every other workflow on the instance. A scheduled workflow firing between steps 3 and 4 changes the dial again, silently. On a single-user instance with schedules paused it works; on a shared instance it is a coin flip with extra steps. Prefer Step 1.

## Step 3 - Verify with the two-import test

Prove the fix the same way the bug was reported — import the same row twice with different history in between:

1. Run a workflow set to UTC, then import your (offset-carrying) CSV.
2. Run a workflow set to Asia/Kolkata, then import the same CSV again.
3. Compare the two stored `startsAt` values.

With offsets in the file, both rows store the identical instant. If they differ, an offset is still missing somewhere — check for rows where the source wrote a bare date like `2026-02-01`, which is naive at midnight and shifts the same way.

The same test works for the REST path: insert the same payload via `POST /projects/:projectId/data-tables/:id/insert` after each workflow and compare. Offset-carrying values should be identical both times.

## Prevent it next time

- **Treat naive dates as unfinished data.** Any date entering n8n — CSV, webhook, API — should carry an offset or a `Z`. If a source cannot provide one, record its timezone next to the integration and append the offset at ingestion.
- **Audit existing Data Tables with date columns.** If rows were imported from naive CSVs on a busy instance, some may be shifted by hours. Compare a sample against source files before trusting schedules or reports built on them. If the audit turns up a node that cannot read its table at all after a workflow move, that is a different failure — the [Data Table "not readable" error after moving a workflow to another project](/blog/fix-n8n-data-table-not-readable/) — not a timezone shift. This silent-corruption class is worth a guard workflow; the [webhook payload contract guard template](/templates/webhook-payload-contract-guard/) shows the validate-at-ingestion pattern you can adapt for file imports.
- **Watch issue #47759 for the real fix.** The correct repair is on n8n's side: restore `Settings.defaultZone` after expression evaluation, or parse Data Table dates in one fixed zone (instance timezone or UTC). As of December 16, 2026 the issue is open with no fixed release named, so Steps 1–2 are your protection until it lands.

## FAQ

### Does this affect dates inserted by a workflow, or only CSV import?

The report confirms CSV import and the insert-rows REST endpoint. A workflow inserting a date it constructed with an explicit offset — for example `{{ $now.toISO() }}` in its own timezone — sends an unambiguous value, so there is nothing to guess. The risk is specifically naive strings reaching the Data Table parser.

### My instance timezone is set correctly. Why are imports still shifting?

Because this code path never reads the instance timezone. It reads Luxon's process-wide `Settings.defaultZone`, which the last expression evaluation set to that workflow's timezone. Correct instance settings and shifting imports coexist until the leak is fixed upstream or your values carry offsets.

### Is restarting n8n a fix?

Only until the first workflow runs. A restart clears the leftover zone, but the next expression evaluation sets it again — to that workflow's timezone. Restarting before an import just makes the result depend on boot order instead of run order.

## Key Takeaways

1. **The same naive CSV date stores as different instants** — 09:00Z, 03:30Z or 14:00Z for `2026-02-01 09:00` — depending on the last workflow's timezone (issue #47759, n8n 3.6.0).
2. **The cause is a leaked global:** expression evaluation sets Luxon's process-wide `Settings.defaultZone` and never restores it, and Data Table parsing inherits it.
3. **Offsets in the file are the real fix** — `2026-02-01T09:00:00+05:30` imports identically regardless of instance history, via CSV or REST.
4. **Pinning the zone with a throwaway workflow is only a stopgap** — any scheduled run in between silently re-aims the dial.
5. **Verify with the two-import test** and audit previously imported naive rows before trusting them.

Next: check your other date columns for the same trap in the [Date & Time node naive-date guide](/blog/fix-n8n-date-time-node-naive-date-server-timezone/), then grep your import files for bare `YYYY-MM-DD HH:mm` values and give them offsets.
