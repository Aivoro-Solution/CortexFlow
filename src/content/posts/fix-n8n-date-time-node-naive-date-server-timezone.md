---
title: "Fix n8n Date & Time Node Shifting Naive Dates by Timezone"
description: "n8n Date & Time reads 2026-04-11 14:30:00 as hour 10, 14 or 16 depending on workflow timezone. Here is why, and the offset and expression fixes."
date: 2026-12-15
category: automation
tags: ["n8n", "error-fix", "date-time", "timezone"]
draft: false
featured: false
image: "/og/fix-n8n-date-time-node-naive-date-server-timezone.webp"
---

You feed the Date & Time node `2026-04-11 14:30:00` and ask for the hour. It answers `10`. Change only the workflow timezone to Europe/Berlin and the same input answers `16`. Nothing in your data changed — the node is reading a date with no timezone offset in the **server's** timezone, then converting it to the workflow timezone, so the wall-clock hour moves. This was reported on December 15, 2026 in [GitHub issue #47634](https://github.com/n8n-io/n8n/issues/47634), reproduced on n8n master (3.6.0, commit `1dd2835`), and it affects more operations than Extract. By the end of this post you will have two fixes that work today and a test that proves which timezone your dates are really in.

Quick definitions: a **naive date** is a date-time string with no offset — `2026-04-11 14:30:00` says what the clock showed, not where. An **offset** (`-04:00`, `+02:00`, `Z` for UTC) pins that clock reading to a place on Earth. Without one, every parser has to guess a timezone, and n8n's node and n8n's expressions guess differently.

## The symptom: 14:30 becomes 10, 14 or 16

The reproduction from issue #47634 is three nodes. A Manual Trigger, a Code node returning `{ "d": "2026-04-11 14:30:00" }`, and a Date & Time node (v2) set to **Extract Part of a Date**, Date `{{ $json.d }}`, Part **Hour**. The server runs in UTC (the default Docker image) and the workflow timezone is the default, America/New_York:

| Workflow timezone | Input | `datePart` output |
|---|---|---|
| America/New_York | `2026-04-11 14:30:00` | `10` |
| UTC | `2026-04-11 14:30:00` | `14` |
| Europe/Berlin | `2026-04-11 14:30:00` | `16` |

The expected answer is `14` in every row: a naive date should be read in the workflow timezone, so its hour is the hour written in the string. And here is the tell that this is a node bug, not your configuration — the same input in an expression disagrees with the node:

```javascript
{{ "2026-04-11 14:30:00".toDateTime().hour }}
// 14
```

Extract is not the only affected operation. The issue confirms **Add to a Date**, **Round a Date** and **Get Time Between Dates** use the same parsing, so a naive start date can shift a whole schedule, a rounding boundary, or a duration by the server-to-workflow offset — silently, with a successful execution. This is the same class of silent corruption as [DateTime.diffTo() returning undefined](/blog/fix-n8n-datetime-diffto-silent-undefined/), except the value here is a plausible-looking wrong number.

## The root cause: moment parses in server time, then setZone moves the hour

The likely cause named in the issue is `parseDate` in `packages/nodes-base/nodes/DateTime/V2/GenericFunctions.ts` (line 47):

```typescript
DateTime.fromISO(moment(date).toISOString())
```

`moment(date)` reads a string with no offset in the server process's local timezone — UTC on the default Docker image. That instant is then moved into the workflow timezone with `setZone` (line 51), which is a conversion, not a relabeling: 14:30 UTC really is 10:30 in New York in April (EDT, UTC−4) and 16:30 in Berlin (CEST, UTC+2). The arithmetic is correct; the premise is wrong. The input never said UTC.

![The timezone press: an isometric machine where a naive date card slides under a server-timezone stamp before a workflow-timezone dial converts it, so the same 14:30 card leaves stamped 10 in America/New_York and 16 in Europe/Berlin. Notice the stamp being applied before the dial ever sees the card.](/figures/fix-n8n-date-time-node-naive-date-server-timezone-timezone-press.svg)

*Figure 1 — The timezone press. The node stamps a naive date with the server timezone first, then the workflow timezone dial converts that instant — so the hour you extract depends on both, not on the string.*

Two things this is **not**:

- **Not a daylight-saving bug.** April 11 is unambiguously EDT and CEST; the −4 and +2 shifts are exactly the offsets in force. Any date, any season, shifts by whatever the server-to-workflow difference is that day.
- **Not fixed by setting the workflow timezone "correctly."** The workflow timezone is the second step. As long as it differs from the server timezone, naive inputs shift. Only when the two match (UTC workflow on a UTC server) does the bug hide — which is why it survives testing and bites in production.

## Step 1 - Give the date an offset (best fix)

If you control the source, stop sending naive dates. Append the offset of the timezone the clock reading belongs to, in ISO format:

```text
2026-04-11T14:30:00-04:00   (14:30 in New York, April)
2026-04-11T14:30:00+02:00   (14:30 in Berlin, April)
2026-04-11T14:30:00Z        (14:30 UTC)
```

With an offset present, `moment(date)` has nothing to guess: the instant is pinned, and the node's conversion to the workflow timezone is the correct, intended behavior. Extract Hour in a New York workflow on the first string returns `14`; in a Berlin workflow it returns `20`, which is right — those are the same moment.

> **Warning:** hard-coding `-04:00` year-round is its own bug. New York is `-05:00` in winter. If your source can emit an offset, it should compute it per date; if it cannot, use Step 2 instead of guessing offsets in an expression.

## Step 2 - Parse with an expression instead of the node

If the naive string comes from an API, a spreadsheet or a database you do not control, and it means "wall-clock time in my workflow timezone," parse it where n8n already does that correctly — in an expression. `toDateTime()` reads the naive string in the workflow timezone, as the issue's `14` proves:

```javascript
{{ $json.d.toDateTime().hour }}
```

For the other affected operations, do the arithmetic in the expression too, then hand the node (or the next node) a value that already carries an offset:

```javascript
{{ $json.d.toDateTime().plus({ days: 1 }).toISO() }}
{{ $json.d.toDateTime().startOf('day').toISO() }}
```

`toISO()` emits the offset, so anything downstream — including the Date & Time node itself — parses an unambiguous instant. The trade-off is readability: a chain of expression math is harder for a teammate to audit than a node with labeled fields. Keep the expression in one Edit Fields (Set) node named for what it does, and let the rest of the workflow stay visual.

## Step 3 - Align server and workflow timezones only as a stopgap

Self-hosted, you can make the bug invisible by running the server process in the same timezone as your workflows. In Docker Compose, set `TZ` on the n8n service to match your `GENERIC_TIMEZONE`:

```yaml
environment:
  - GENERIC_TIMEZONE=America/New_York
  - TZ=America/New_York
```

Then `moment(date)` guesses New York, `setZone` converts New York to New York, and naive dates keep their hour. Understand what you are trading: `TZ` is process-wide, so log timestamps and every other workflow on the instance inherit it, and the moment one workflow needs a different timezone, that workflow's naive dates shift again. On n8n Cloud you cannot set the server timezone at all. Treat this as a bridge for a single-timezone instance, not the fix — and note it in your runbook, because removing it later re-breaks every naive date at once.

## Verify it worked

Build the issue's three-node test in a throwaway workflow: Code node returning `{ "d": "2026-04-11 14:30:00" }`, then your fixed path, then check the hour:

1. **Offset path:** change the input to `2026-04-11T14:30:00-04:00`, keep Extract Hour, workflow timezone America/New_York. Output must be `14`. Switch the workflow timezone to Europe/Berlin: output must become `20` — conversion working as intended.
2. **Expression path:** `{{ $json.d.toDateTime().hour }}` must return `14` under America/New_York, UTC **and** Europe/Berlin. If the answer moves with the workflow timezone, something upstream is still feeding the node a naive string.
3. **Regression check:** run one real production input through the fixed path and compare against the value you know is right — a known appointment, invoice time or log line. The synthetic test proves the mechanism; the real input proves your source means what you think it means.

## Prevent it next time

- **Audit for naive dates at the edges.** Export your workflows and grep for Date & Time nodes; for each one, check whether its input can arrive without an offset. APIs and databases that emit `YYYY-MM-DD HH:mm:ss` with no offset are the usual suspects. Data Table CSV imports have their own variant of the trap — [Data Table imports storing dates in the last workflow's timezone](/blog/fix-n8n-data-table-import-timezone-last-workflow/) — where the guessed zone comes from instance history rather than the server.
- **Standardize on offset-carrying ISO strings between systems.** `2026-04-11T14:30:00-04:00` survives every parser. A naive string survives only parsers that guess the way you hoped.
- **Watch issue #47634 before removing workarounds.** As of December 15, 2026 there is no fixed release named; the older report (#25496) was closed by the stale bot without a fix. When a fix ships, the node will read naive dates in the workflow timezone — at which point Step 3's `TZ` alignment becomes unnecessary and Step 2's expressions become optional, but Step 1's offsets stay correct forever.

## Key Takeaways

1. **The Date & Time node reads naive dates in the server timezone, then converts** — so `2026-04-11 14:30:00` extracts as hour `10` in New York, `14` in UTC and `16` in Berlin on a UTC server.
2. **Expressions and the node disagree:** `"2026-04-11 14:30:00".toDateTime().hour` returns `14`, because expressions read naive strings in the workflow timezone.
3. **Extract, Add, Round and Get Time Between Dates share the parsing** — the shift is silent and the execution succeeds, so check schedules and durations, not just extracted parts.
4. **Fix by pinning the instant:** send offsets from the source if you can; otherwise parse with `toDateTime()` and emit `toISO()` before the node sees the value. Matching `TZ` to `GENERIC_TIMEZONE` only hides it on single-timezone instances.

Next step: grep your exported workflows for Date & Time nodes, run the three-node test against one real input, and fix the naive feeds before the next schedule quietly moves by four hours.
