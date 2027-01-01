---
title: "Grok 5 Beta: Route n8n Work by Cost, Not Hype"
description: "Grok 5 beta costs $2/$6 per million tokens, 50% off in beta. Route n8n agent work to it by measured task cost, with gates for beta risk."
date: 2027-01-01
category: news
tags: ["grok", "spacexsi", "ai-agents", "n8n", "model-routing"]
draft: false
featured: false
image: "/og/grok-5-beta-n8n-routing-cost-pattern.webp"
---

Grok 5 is in beta as of January 1, 2027, priced at $2 per million input tokens and $6 per million output tokens, with API pricing 50% off during the beta — so the useful question for an n8n builder is not "is it the best model?" but "which of my tasks does it finish cheapest, at acceptable quality?" "Grok 5" was the only AI entry in Google Trends' US Trending Now top 50 this evening (5K+ searches, started about 14 hours earlier), and "grokbot" was simultaneously the top Breakout rising query for "n8n" in the US over the past 7 days, which tells you builders are already asking how this plugs into automation.

SpaceX Super Intelligence (SpaceXSI) positions Grok 5 for coding, engineering and knowledge work. That is a routing claim, not a replacement claim — and routing is exactly what an n8n workflow can enforce, task by task, with a budget cap and a gate. We made the same argument for [Gemini Helium's thinking levels](/blog/gemini-helium-parallel-subagents-n8n-routing-pattern/): route by job, measure cost per accepted result, and never let one model become the default for everything by habit.

## What did SpaceXSI actually launch?

A 1.8-trillion-parameter looped transformer in request-only beta, not a generally available model. SpaceXSI's [official Grok 5 announcement](https://spacexsi.com/news/grok-5) (read January 1, 2027) says the model was trained on 100 trillion tokens on 220,000 NVIDIA GPUs in 11 days, on a new in-house C++ stack designed for GB300 NVL72 racks, and that its serving fleet now delivers five times more tokens per GPU than with Grok 4.7. A looped transformer reuses layers across passes over each token, which is why the company stresses inference efficiency: more compute per token only pays if serving stays cheap.

Access is gated three ways. The [Economic Times, reporting Reuters on January 1](https://economictimes.indiatimes.com/tech/technology/spacexsi-launches-grok-5-in-beta-says-it-beats-rival-models-on-spacex-and-tesla-engineering-tests/articleshow/137215267.cms), says users can apply to join the beta and enterprise customers should contact their account teams. [NewsBytes](https://www.newsbytesapp.com/news/science/spacexsi-launches-grok-5-its-most-advanced-ai-model-yet/story) adds that subscribers of the $200-per-month Ultra plan already have access. [The Mac Observer](https://www.macobserver.com/news/spacex-launches-grok-5-with-faster-ai-responses-and-limited-early-access/) reports developers need separate approval for API access, currently limited to selected enterprise teams, and cites model documentation for a 256,000-token standard context window expandable to 576,000 tokens. Plan around that gate: you cannot wire Grok 5 into production n8n today unless you are approved, so the pattern below is what to build while you wait — and it works for any beta model.

![Fig 1 — The cost press: task cards ride a conveyor into a looped drum that reuses its layers on every pass, then a balance scale weighs cost per task before a gate routes cheap, checkable work through and diverts expensive long-context work. Notice the gate sits after the scale, not before it: routing decisions in n8n should be made on measured cost per accepted result — $2/$6 per million tokens, 50% off in beta — not on launch-day benchmark headlines.](/figures/grok-5-beta-n8n-routing-cost-pattern-cost-press.svg)

## How good is Grok 5, honestly?

Strong on engineering-shaped work and cost per task, third on the headline independent index, and unproven on your workload. SpaceXSI's own numbers are internal: Grok 5 scored 85.3% on TeslaBench (its embedded vehicle and Optimus software test) against 82.7% for Claude Opus 5.6, and 94.8% on a SpaceX guidance, navigation and control test where Grok 4.7 managed 33.1%, per NewsBytes' summary of the announcement. Internal benchmarks built from the vendor's own engineering work are evidence of specialization, not neutral rankings — the test-maker and the contestant are the same company.

The independent number is more modest. On Artificial Analysis' Intelligence Index, Grok 5 scored 60 — a 25-point jump from Grok 4.7, but behind Claude Opus 5.6 (65) and OpenAI's GPT-6.3 Astra (61), and just ahead of Gemini 4 Neon (59). Where Grok 5 leads is cost efficiency: SpaceXSI puts its agentic-coding cost at $4.27 per task on CodeBench 4.1 against $15.62 for Opus 5.6, and its Artificial Analysis Briefcase knowledge-work cost at $7.93 against $17.58 for GPT-6.3 Astra — 55% lower, by the company's figures. In the Grok Bot harness it is reportedly 25–40% faster per turn with first responses about 60% faster, while user satisfaction is only on par with other frontier models. Faster and cheaper per task, not clearly better per answer: that is a routing profile. It is also why [GPT-6.3 Astra's persistent mode](/blog/gpt-63-astra-persistent-mode-n8n-deadline-budget-gate-pattern/) and Grok 5 are not substitutes — one buys quality with wall-clock time, the other claims to cut the bill for work you can check.

## What does a Grok 5 task cost in n8n?

At standard pricing, a typical agent task of 200,000 input and 20,000 output tokens costs $0.52 — and $0.26 during the 50%-off beta. Cached input is $0.20 per million tokens. Here is the rate card applied to four common n8n task shapes, computed from the published $2/$6 prices:

| Task shape | Input tokens | Output tokens | Standard cost | Beta cost (50% off) |
|---|---|---|---|---|
| Classify / route a ticket | 2,000 | 200 | $0.005 | $0.003 |
| Summarize a document set | 50,000 | 2,000 | $0.11 | $0.06 |
| Agent task with tool calls | 200,000 | 20,000 | $0.52 | $0.26 |
| Long-document analysis | 900,000 | 10,000 | $1.86 | $0.93 |

Two catches hide in that table. First, the beta discount ends: budget your workflow at the standard column, and treat the beta column as a temporary subsidy for evaluation, not a price. Second, long context reprices — SpaceXSI says 1-million-token context will be available at three times the standard price after the beta, so the long-document row is the one most likely to triple. That is the same cliff shape as Astra's 272k repricing: long runs drift into a higher tier silently unless your workflow counts tokens before it sends them. A token-count check in n8n, before the model call, is not optional bookkeeping; it is the difference between the price you planned and the price you pay.

## How should I route work to a beta model?

Route checkable, cost-sensitive work to Grok 5 first, keep judgment-heavy work on your current model, and gate every write. Concretely, in n8n:

1. **Classify before you call.** Add a cheap first step that labels each job decide / execute / judge. Execute-steps with a verifiable output — code that must pass tests, extraction that must match a schema, analysis with a known-answer probe — are Grok 5 candidates. Judge-steps and irreversible actions stay where they are.
2. **Count tokens and cap spend per execution.** Estimate input size in the workflow, refuse or split jobs that would cross into long-context repricing, and set a per-run dollar cap computed at standard (not beta) prices.
3. **Verify with a probe, not a vibe.** Run the same known-answer task through Grok 5 and your incumbent weekly; log cost, latency and pass/fail beside every accepted or rejected output. Cost per accepted result is the only number that decides routing.
4. **Gate writes behind a human.** Beta models change under you, and SpaceXSI's safety model card is still upcoming — the announcement describes safety testing across biological risk, cybersecurity, child safety and self-harm, including independent evaluators for some high-risk domains, with detail promised later. Until that lands, our [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) pattern applies: scoped credentials, an approval step before any write, and a receipt log.
5. **Keep a fallback route.** Beta access can be throttled, repriced or withdrawn. The workflow should fail over to your incumbent model on error or timeout, the same discipline as [migrating off a retiring model](/blog/openai-legacy-models-shutdown-oct-23-migration/) — except here you are migrating onto something that has not finished arriving.

Honest limits: we verified this against SpaceXSI's announcement and three January 1 reports read directly, but we did not live-test Grok 5 — access is application-gated and we do not have it. The cost table is computed from published prices, not measured bills. The context-window figures also differ by source: documentation cited by The Mac Observer says 256,000 tokens expandable to 576,000, while the announcement promises 1-million-token context after the beta at 3x price. Treat both as provisional until the model card and API docs settle.

## FAQ

### Is Grok 5 available to everyone?

No. Grok 5 launched in beta on January 1, 2027. Ultra plan subscribers ($200 per month) have access, other users can apply to join the beta, enterprise customers go through their account teams, and API access reportedly needs separate approval limited to selected enterprise teams.

### How much does Grok 5 cost per million tokens?

Standard pricing is $2 per million input tokens, $6 per million output tokens and $0.20 per million cached tokens, with API pricing 50% off during the beta. Long context of 1 million tokens will cost three times the standard price after the beta period ends.

### Is Grok 5 better than Claude Opus 5.6 or GPT-6.3 Astra?

On SpaceXSI's internal engineering tests, yes — 85.3% on TeslaBench versus 82.7% for Opus 5.6. On Artificial Analysis' independent Intelligence Index, no: Grok 5 scored 60, behind Opus 5.6 (65) and GPT-6.3 Astra (61). Its clearest lead is cost per task on coding and knowledge-work benchmarks.

### Should I move my n8n workflows to Grok 5 now?

Not wholesale. Route checkable, cost-sensitive execute-steps to it once you have beta access, measure cost per accepted result against your incumbent, cap spend at standard prices, and keep writes behind an approval gate. Beta pricing ends and the safety model card is still upcoming, so keep a fallback route.

## Key Takeaways

1. **Grok 5 is a beta, not a launch** — 1.8T looped transformer, Ultra subscribers in, everyone else applies; API access is separately approved.
2. **The pitch is cost per task** — $2/$6 per million tokens, 50% off in beta; $4.27 versus $15.62 per agentic-coding task against Opus 5.6 by SpaceXSI's figures.
3. **Independent ranking is third** — Artificial Analysis Index 60, behind Opus 5.6 (65) and GPT-6.3 Astra (61); internal Tesla/SpaceX tests are specialization evidence, not neutral proof.
4. **Budget at standard prices** — the beta discount ends and 1M-token context reprices to 3x; count tokens in n8n before the call.
5. **Route, verify, gate** — checkable execute-steps first, known-answer probes weekly, human approval before writes, fallback route always.

Next step: pick one checkable execute-step in an existing workflow, add token counting and a standard-price budget cap in n8n this week, and log cost per accepted result on your current model. When beta access lands, you will know within one probe run whether Grok 5 actually earns the route.

*Sources: [SpaceXSI, Introducing Grok 5](https://spacexsi.com/news/grok-5) (read January 1, 2027) for model size, training, cost-per-task figures, pricing and beta terms; [Economic Times / Reuters, January 1, 2027](https://economictimes.indiatimes.com/tech/technology/spacexsi-launches-grok-5-in-beta-says-it-beats-rival-models-on-spacex-and-tesla-engineering-tests/articleshow/137215267.cms) for launch, access and pricing; [NewsBytes, January 1, 2027](https://www.newsbytesapp.com/news/science/spacexsi-launches-grok-5-its-most-advanced-ai-model-yet/story) for TeslaBench, GNC and Artificial Analysis scores; [The Mac Observer, January 1, 2027](https://www.macobserver.com/news/spacex-launches-grok-5-with-faster-ai-responses-and-limited-early-access/) for API approval and context-window documentation. Cost table computed from published prices. Pattern-verified from documentation and reporting, not live-tested. Trend signal: "grok 5" in Google Trends Trending Now US top 50 (5K+, past 24h) and "grokbot" Breakout rising query for "n8n", Google Trends Explore US past 7 days, checked January 1, 2027.*
