---
title: "Karpathy Let Claude Code Run for 7 Hours and Got a 45,000-Line Map — Steal the Long-Run Pattern for n8n"
description: "\"andrej karpathy\" is trending in the US. His 7-hour Claude Code build made a 31-source US map — here is the long-run pattern n8n builders can steal safely."
date: 2026-11-29
category: news
tags: ["ai agents", "claude code", "n8n", "automation", "long-running agents"]
draft: false
featured: false
image: "/og/karpathy-usaciv-claude-code-long-run-n8n-pattern.webp"
---

"andrej karpathy" appeared in Google Trends Trending Now for the US today — 20K+ searches, up 800%, active for 16 hours when checked this evening. The searches point at a build he shared on November 26, 2026: he asked Claude Code to fill a Civilization-style game map with real United States data, and about seven hours later it worked.

A long-running agent here means a coding agent left to work through many steps in one session — downloading data, writing code, testing, and revising — instead of answering one prompt and stopping. Karpathy's run is a clean public example of where that pattern shines and where it quietly fails.

By the end of this article you will know what the build actually produced, which numbers are Karpathy's own and unverified, what the agent skipped, and how to borrow the pattern in n8n without letting a long run publish its own mistakes.

## Why "andrej karpathy" is trending now

Karpathy, a co-founder of OpenAI and former head of AI at Tesla who joined Anthropic's pretraining team in May 2026, posted the experiment on November 26. His summary was short: Opus 5.5 downloaded and parsed a large amount of public data, and seven hours and 45,000 lines of code later, it worked.

The result is [usaciv](https://karpathy.ai/usaciv/), a browser map of the United States drawn like a strategy game. Coverage on November 29 picked the story up again, which matches the Trending Now signal starting roughly 16 hours before this evening's check.

## What the 7-hour build actually produced

Karpathy said he used the Claude Code desktop app with Opus 5.5 on medium reasoning and ultracode turned on, on his regular subscription. The agent reconciled 31 public data sources — including Census, BEA, BLS, EIA, NOAA, USGS, DoD, NPS, FAA, FEMA, and CDC data — onto one 25 km hexagonal grid.

| Output | What Karpathy reported |
| --- | --- |
| Data sources | 31 public sources reconciled onto one 25 km hex grid |
| Map views | 19 lenses (income, education, population, disasters, and more) |
| City view | 524 metropolitan areas |
| Explorer | Tables and scatter plots for 3,100+ counties |
| Game terms | Gold yield is GDP; San Jose gets a Campus district, Detroit is Motor City |
| Source | MIT-licensed zip linked from the app's help menu |

The important part is not the game skin. It is the pipeline underneath: heterogeneous government datasets, each published at a different geographic scale, had to be downloaded, parsed, allocated to shared hex cells, and presented through one interface. That is the same shape as many n8n data jobs — several APIs in, one normalized record out — except the agent also wrote the application around it.

![An isometric long-run press: 31 source hoppers feed a hex-grid press bed, a clock drum turns through seven hours, code stacks up on the output side, and the orange coverage-check gate is the part to notice — it is what should have caught the missing states before the map shipped.](/figures/karpathy-usaciv-claude-code-long-run-n8n-pattern-longrun-press.svg)

The figure is the lesson in one machine. Generation is the press; it runs fine on its own. The coverage gate at the end is the part Karpathy's run did not have — and the part your n8n version must build first.

## The catch: half a quota, and states quietly missing

Karpathy reported two limits himself. First, the run used about half of his weekly Claude quota, so continuation had to wait for someone else. A seven-hour run is not free just because nobody typed the code; it spends the same allowance a week of normal work would.

Second, in his words, Claude decided to skip a few states and territories. The map works, and the omission is easy to miss precisely because everything else looks complete. Tests written from transformed data rarely catch records that never arrived, unless coverage is defined independently of the implementation.

Treat the headline numbers with the same care. The seven hours and 45,000 lines are Karpathy's own figures; the reporting read for this article did not independently audit the code or each of the 31 sources, and no session log, token count, or data-accuracy metric was published. usaciv is a demonstration, not a benchmark.

## Steal the pattern for n8n: the 5-part long-run setup

You do not need a game map to use this. Any n8n workflow that lets an agent gather, normalize, and publish data over many steps can borrow the same structure.

### Step 1 - Write the coverage list before the agent starts

List every source, region, or record type the run must include, in a place the agent cannot edit — a Set node, a config table, or a pinned data item. For usaciv that list would have named every state and territory. In n8n, compare the final output against this list with an IF node; a missing entry stops the run instead of shipping a smaller result.

### Step 2 - Normalize onto one shared grid early

Karpathy's agent reconciled everything onto 25 km hexes before building views. Do the equivalent: define one record shape first (the same fields, the same keys, the same units), then make every source conform to it. An agent that invents a new shape per source produces output nobody can verify.

### Step 3 - Cap the run like a quota, not a hope

Set a hard ceiling before you start: maximum executions, maximum items, maximum model calls. Karpathy stopped at half a weekly quota because the quota existed. In n8n, count calls in a Code node or a counter table and route to a stop branch when the cap is hit — the same discipline as the capped automations in the [OpenCode automation safety pattern](/blog/opencode-240-automations-n8n-safety-pattern/).

### Step 4 - Separate thinking from acting, then approve the plan

Let the agent draft the full output first — the normalized table, the proposed changes — and hold publication behind a Wait node approval. Reviewing a plan is cheaper than auditing 45,000 lines after the fact. The [Sequential Thinking MCP scratchpad pattern](/blog/sequential-thinking-mcp-server-n8n-agent-scratchpad/) covers the same separation for agent reasoning.

### Step 5 - Log what was skipped, not just what was done

Append every source the run could not fetch, every record it dropped, and every cap it hit to a log you actually read. Karpathy disclosed the missing states in his post; your workflow should disclose them in its own output, next to the result, every time.

For the always-on version of this discipline — a scheduled agent that keeps re-checking its own work — see the [Stitch Loop always-on pattern](/blog/google-stitch-loop-always-on-agent-n8n-pattern/). The loop is the same; only the clock changes.

## Limits worth knowing before you copy this

usaciv proves a frontier model can finish a large interactive build in one session. It does not prove the data is accurate, the run is reproducible, or the same approach survives production traffic — there is no API, no SLA, and no published accuracy check. The figures in this article are Karpathy's reported numbers and the reporting that quoted his November 26 post; the map itself was opened only to confirm it loads.

Long runs also concentrate risk. One session that downloads, transforms, and publishes has no natural checkpoint where a human notices a wrong assumption early. The five steps above exist to add those checkpoints back without giving up the speed.

## FAQ

### How long did Karpathy's Claude Code build take?

About seven hours, by Karpathy's own account, producing roughly 45,000 lines of code. He used the Claude Code desktop app with Opus 5.5 on medium reasoning and ultracode enabled, on his regular subscription.

### What data does usaciv use?

Karpathy listed 31 real data sources, including Census, BEA, BLS, EIA, NOAA, USGS, DoD, NPS, FAA, FEMA, and CDC. Elevation, jobs, power plants, ports, universities, and disasters are reconciled onto one 25 km hex grid, with 19 lenses, a city view for 524 metro areas, and an Explorer for 3,100+ counties.

### What did the agent get wrong?

Karpathy said Claude skipped a few states and territories. The run also used about half of his weekly Claude quota. No independent audit of the code or data accuracy has been published.

### Can I run the same pattern in n8n?

Yes, in structure: define coverage first, normalize to one record shape, cap model calls, draft before publishing, and log skips. The agent writes and gathers; n8n holds the caps, the approval gate, and the log.

## Key Takeaways

1. **"andrej karpathy" trended at 20K+ US searches because a 7-hour agent run produced a finished product** — 31 sources, one 25 km hex grid, 19 lenses, 524 metros, 3,100+ counties.
2. **The numbers are Karpathy's own** — seven hours and 45,000 lines were reported, not independently audited, and the run spent half his weekly quota.
3. **The failure mode is silent omission** — the agent skipped a few states and territories, and nothing in the finished map announced the gap.
4. **Coverage must be defined outside the agent** — a fixed checklist the output is compared against catches what self-written tests cannot.
5. **In n8n, the agent drafts and the workflow governs** — caps, a Wait-node approval, and a skip log turn a long run from a demo into something you can ship.

Next step: pick one data workflow you run weekly, write its coverage list down, and add the IF-node check that fails the run when an expected source is missing.
