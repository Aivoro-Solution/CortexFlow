---
title: "Perplexity Time Machine Freezes the Web at a Date — Backtest Your n8n Agent Without Hindsight"
description: "Perplexity Time Machine adds snapshot_as_of to Search and Context: search the web as it was up to 365 days ago. Wire it into n8n for honest agent backtests."
date: 2026-11-30
category: news
tags: ["perplexity", "n8n", "ai-agents", "evaluation", "backtesting"]
draft: false
featured: false
image: "/og/perplexity-time-machine-n8n-agent-backtest.webp"
---

"perplexity" is rising in US searches this week (+600% as a rising related query for "n8n" in Google Trends Explore, past 7 days, checked November 30, 2026). The dated event behind the interest is a launch aimed squarely at agent builders: on November 25, 2026, Perplexity shipped Time Machine, a cutoff that lets its Search API and Context API answer from the web as it was on a chosen date instead of the live web.

The problem it solves is one every agent evaluator hits. Ask an agent today what was knowable before an earnings call, and search returns pages that already report the result. The agent looks smart, but it is reading the answer key. Time Machine takes the answer key away — and that makes it a useful backtesting tool inside an n8n workflow.

## What Time Machine actually does

Time Machine is not a new endpoint. You add one field, `snapshot_as_of`, to a request you already make, and the response reflects stored copies of pages captured at or before that timestamp. Leave the field out and the same request returns today's web.

Three mechanics matter, per Perplexity's official documentation (updated November 26, 2026):

- **The cutoff compares against save time, not page dates.** Each time Perplexity crawls a page for its index, it saves a copy with the time it was saved. Search only considers pages published by the cutoff, and each result uses the latest copy saved at or before it. Title, snippet, and date all come from that older copy, so a page later updated with an outcome cannot rank for it.
- **The same cutoff applies to reading.** Send the URLs a search found to the Context API with the same `snapshot_as_of` and you get the full text of each page's copy at the cutoff. The live site is never contacted. A page with no copy from that time returns `status.type` of `no_content` instead of today's text.
- **The window is 365 days.** The value must be an RFC 3339 timestamp with a time zone, not in the future and not more than 365 days ago. Perplexity says the history keeps growing, so the reachable window widens over time.

![Anatomy figure: the cutoff press](/figures/perplexity-time-machine-n8n-agent-backtest-cutoff-press.svg)

*Figure 1 — The cutoff press: dated snapshot plates move along a rail, the gate at `snapshot_as_of` blocks every later copy, and the reading head only sees copies saved at or before the gate. Notice the two outputs — search results and full-page reads share one cutoff.*

The feature also reaches the Agent API: `snapshot_as_of` goes in the `filters` of the `web_search` and `fetch_url` tools. Pricing does not change for historical requests — Search is $5 per 1,000 requests and Context is $1 per 1,000 URLs fetched, the same rates as live calls, and an existing API key works without new setup.

## The numbers Perplexity published — and their limits

Perplexity's launch post backs the feature with a forecasting experiment. It trained a model (GLM-5.3 Flash) with reinforcement learning on 2026 Polymarket political questions, grading each forecast against the real result. Before training, the model scored 0.94 on held-out questions with the live web — it could look up winners — and 0.77 with Time Machine, against the market's own 0.79. During training, about 90% of training groups taught the live-web model nothing because answers were easy to find; with the cutoff that share fell to about 25%, and the held-out score rose from 0.77 to 0.80.

It also compared Time Machine with Exa Snapshot across three sets of 1,000 queries each. Time Machine attached a publication date to 98.8% to 99.5% of returned pages, against 66.1% to 77.7% for Exa. An automated judge flagged pages showing information from after the cutoff: fewer than 0.5% of Time Machine pages in each set, with the largest gap on the random sample — 0.25% against Exa's 1.10%.

Read those numbers as vendor results. The experiment, the judge, and the comparison are Perplexity's own, and a 0.80 against a market's 0.79 is a slim edge, not a forecasting breakthrough. What the numbers do support is narrower and still useful: the cutoff measurably reduces answer leakage compared with live search.

## The limits to design around

The documentation is explicit about constraints, and each one shapes how you wire this into n8n:

- **Separate rate limits.** Time Machine requests have their own limits. On usage Tiers 1–5, you can make 50 Time Machine requests in total to each API; a request uses 1 unit even when it carries several queries or URLs. Over the limit, the request fails with `429`. Budget your backtest runs accordingly — a 200-question eval needs either batching discipline or a conversation with Perplexity's API team about higher limits.
- **Filter conflicts return 400.** `snapshot_as_of` cannot be combined with `search_recency_filter`, publication-date filters, or last-updated filters on search, and on the Context API it cannot be combined with `max_age_seconds`, `cache_only`, or `if_modified_since`. It also requires web or fast search — `search_type: "people"` is rejected.
- **Fewer results is normal.** A page that cannot be shown as of the cutoff is omitted, so a search can return fewer than `max_results` results, or none. The Context API requires at least one URL, so only call it when search returned something, and expect some URLs to come back as `no_content`.
- **SDK versions matter.** The Python examples need `perplexityai` 0.50.0 or later and the TypeScript examples need `@perplexity-ai/perplexity_ai` 0.45.0 or later for the typed `snapshot_as_of` value. Plain HTTP calls from n8n avoid that dependency entirely.

## The n8n pattern: a backtest lane beside your live agent

The useful way to adopt Time Machine is not to replace your agent's live search. It is to add a backtest lane that replays past questions against a frozen web, so prompt and model changes get scored on reasoning instead of lookup. Five parts:

1. **Pin the question set with cutoffs.** Keep a table of past questions, each with its own `snapshot_as_of` set to when the question was asked — before an earnings call, an election, a product launch. The cutoff is part of the test case, not a runtime guess.
2. **Search and read at the same cutoff.** An HTTP Request node calls `POST /search` with the question and its `snapshot_as_of`. A second HTTP Request node sends the returned URLs to `POST /v1/context` with the identical timestamp, guarded by an IF node so it only runs when search returned results. Filter the response to entries whose `status.type` is `ok`.
3. **Run the agent against the frozen evidence only.** Feed the agent the Context output and nothing else — no live search tool in this lane. If the agent can reach today's web, the backtest is void.
4. **Score against the known outcome, after the run.** A separate step compares the agent's answer with what actually happened. Keep the outcome out of the agent's context; it exists only in the scoring step and the log.
5. **Log every run with its cutoff.** Record the question, `snapshot_as_of`, model, prompt version, answer, and score. Re-running the same set after a prompt change then tells you whether the change helped, because the web underneath did not move.

Two habits keep the lane honest. First, treat `429` as a budget signal, not an error to retry blindly — with 50 Time Machine requests per API on Tiers 1–5, a retry loop can burn the allowance that the eval itself needs. Second, put a Wait-node approval gate before anything downstream acts on a backtest result. A backtest informs a decision; it should not silently trigger one.

## When not to use it

Skip Time Machine when the question needs the current web — support answers, live monitoring, anything where stale is wrong. Skip it when your evaluation window is older than 365 days; the cutoff cannot reach further back today. And skip it as a trading signal on its own: Perplexity pitches finance backtests as a use case, but a frozen web only removes one source of hindsight. It does not make a backtest predictive, and nothing here is financial advice.

## Key Takeaways

1. **One field freezes the web.** `snapshot_as_of` on Search and Context limits results to copies saved at or before a timestamp up to 365 days back, at unchanged pricing ($5 per 1,000 searches, $1 per 1,000 URLs).
2. **The cutoff is enforced on save time.** Titles, snippets, and full text come from the older copy, and pages without one return `no_content` instead of today's version.
3. **Leakage drops, per Perplexity's own tests.** Live-web lookup scored 0.94 before training; with the cutoff the same model scored 0.77, then 0.80 after training — vendor numbers, but directionally the point of the feature.
4. **Budget the separate limits.** Tiers 1–5 get 50 Time Machine requests per API; design eval sets around that cap and treat `429` as a stop signal.
5. **Use it as a backtest lane in n8n.** Pinned cutoffs, frozen evidence, scoring after the run, and a full log turn prompt changes into measurable experiments.

Next step: pick ten past questions your agent should have answered without hindsight, pin a cutoff to each, and run the lane once. The score you get is the first honest baseline your agent has had.

## FAQ

### Does Time Machine need a new API key or endpoint?

No. Perplexity states it works with an existing API key and adds no new endpoint — you add `snapshot_as_of` to Search API or Context API requests you already make.

### How far back can the cutoff go?

Up to 365 days. The timestamp must be RFC 3339 with a time zone, must not be in the future, and requests older than 365 days return HTTP 400. Perplexity says the stored history keeps growing.

### What happens when a page has no copy at the cutoff?

Search omits it, so results can be fewer than `max_results` or empty. In the Context API the URL returns `status.type` of `no_content`. The live site is never fetched as a fallback.

### Can I use it inside the Agent API instead of raw HTTP?

Yes. Set `snapshot_as_of` in the `filters` of the `web_search` and `fetch_url` tools, with the same range rules and the same ban on combining it with recency or date filters.
