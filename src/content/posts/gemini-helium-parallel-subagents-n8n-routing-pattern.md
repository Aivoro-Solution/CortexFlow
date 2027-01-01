---
title: "Gemini Helium Runs 25 Subagents in Parallel — Route Your n8n Work by Thinking Level, Not by Habit"
description: "Gemini Helium matches Hydrogen's top score with 40% fewer output tokens. The verified numbers, the catches, and the n8n routing pattern."
date: 2026-12-19
category: news
tags: ["ai-agents", "gemini", "n8n", "automation"]
draft: false
featured: false
image: "/og/gemini-helium-parallel-subagents-n8n-routing-pattern.webp"
---

"gemini helium" was up **+4,100%** as a rising query for "Gemini" in Google Trends Explore (US, past 7 days, checked December 19, 2026), with "gemini decision 2 model" at Breakout and "gemini titanium" up +2,500% in the same list. The searches point at a busy Google week, and the freshest piece is the one builders can use today: Google shipped **Gemini Helium on December 18, 2026**, a fast model built for high-volume agent work and parallel subagents.

Most agent pipelines still send every step — routing, labeling, drafting, judging — to one model at one thinking setting. Helium's launch is an argument against that habit: five thinking levels, a price built for volume, and discipline numbers aimed at the exact failure mode of cheap workers (doing things nobody asked for). Below: what Google actually shipped, what the numbers do and do not prove, the catches, and a five-step n8n pattern that routes work by thinking level instead of by habit.

## What shipped on December 18

Gemini Helium replaces Gemini Hydrogen — launched a little over a month earlier — and drops the "4" generation number under Google's simplified naming. [Google's December 18 announcement](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/) and [9to5Google's same-day report](https://9to5google.com/2026/12/18/gemini-helium/) agree on the core facts:

| Item | Gemini Helium |
|---|---|
| Released | December 18, 2026 |
| API model ID | `gemini-helium` (GA, free and paid tiers; Interactions API and `generateContent`) |
| Replaces | Gemini Hydrogen (`gemini-4-hydrogen`) |
| API price (per 1M tokens) | $1.50 input, $7.50 output (thinking tokens included); context caching $0.075, implicit only |
| Context | 1,000,000 tokens |
| Thinking levels | `minimal`, `low`, `medium`, `high` (default), `xhigh` |
| Where it runs | Gemini API, Google AI Studio, Google Antigravity, Gemini for business, Gemini app; AI Mode in Search for AI Pro and Ultra subscribers |
| Also Dec 18 | Helium became the default model for the Gemini agent launched earlier that week |

Two details deserve a second look. First, the price did not change from Hydrogen — the saving is supposed to come from *fewer output tokens*, not a cheaper rate card, which means your saving depends entirely on whether your workloads actually get shorter answers. Second, caching is implicit only: explicit caching is not supported, so if your pipeline relies on pinned cache entries for repeated system prompts, that lever is not there yet.

## The efficiency claim, with its method attached

Google's headline is precise enough to test: at its default thinking setting, Helium **matches Hydrogen's top intelligence score while using over 40% fewer output tokens**. The supporting numbers, all from Google's launch material unless noted:

| Measure (Google's tests unless noted) | Helium | Hydrogen |
|---|---|---|
| Artificial Analysis Intelligence Index v5.1 (xhigh) | 55 | 50 |
| Live coding cost at medium thinking | 20–30% lower (estimated) | baseline |
| Coding turns at xhigh | up to 2x faster | baseline |
| Zapier AutomationBench v1.5 (multi-step business workflows) | 52.0% | 44% |
| Agents' Last Exam | 74.3% | 67.3% |
| GraphWalks, 256k–1M tokens | 86.8% | 58.5% |
| Agent Arena Index median time / cost per task | 43% less time, 17% lower cost; $1.25 median | $2.42 median (larger rivals) |

Read that table the way you would read any vendor table. The Artificial Analysis and Zapier figures come from outside harnesses, which is stronger than a purely internal claim. (If Zapier is on your shortlist as the automation layer itself, our [n8n vs Zapier comparison](/compare/n8n-vs-zapier/) prices the two side by side.) The coding cost and speed figures are Google's internal live tests, with no published sample size, and "estimated" is doing real work in the cost line. The GraphWalks jump (86.8% vs 58.5%) is the most builder-relevant number in the set: long-context retrieval over 256k–1M tokens is where document-heavy automations quietly fail, and a near-30-point gain there matters more than another point of general intelligence.

## Discipline is the real pitch

Speed is not the interesting part. The interesting part is that Google measured the failure mode every builder of cheap subagents knows: the worker that edits files nobody asked it to touch. Against Hydrogen in Google's internal evaluations, Helium:

- cuts **unrequested actions by more than half** and fabricated claims nearly in half;
- reduces repeat file reads by 54%, and developers cancel or revert its edits 40% less often in live internal coding tests;
- takes coding shortcuts on 1.2% of tasks (vs 3.2%), tries to work around restrictions on impossible tasks half as often, and took a misaligned action in fewer than 1 in 1,000 multi-step agent runs;
- lets only 1.3% of attacks succeed on Gray Swan's Indirect Prompt Injection Benchmark 2.0 (vs 3.7% for Hydrogen and 3.1%–9.0% for competing models in its class, per Google).

The demonstration Google chose makes the intended architecture explicit: Gemini Neon dispatched a swarm of **25 parallel Helium testers** across a live 3D game to hunt bugs, then triaged their reports, fixed four real bugs, and replayed browser checks to verify each fix. A large model plans and judges; many cheap workers execute scoped tasks. That is the pattern worth stealing — and the discipline numbers are Google's argument that the workers can now be trusted with scoped work more often. "More often" is not "always," which is where the catches come in.

![Fig 1 — The routing press: job cards enter under a five-notch thinking dial; five parallel lanes carry scoped work while the lit escalation card waits at the gate.](/figures/gemini-helium-parallel-subagents-n8n-routing-pattern-routing-press.svg)

*Fig 1 — The routing press. Notice the dial, not the lanes: the five notches are Helium's thinking levels (minimal to xhigh), and the machine's job is to send each card to the cheapest lane that can do it well. The lit card is an escalation — work that needs the coordinator or a human, stopped at the gate instead of forced through a worker lane. Readout numbers are from Google's December 18 release material, below.*

## The catches, kept central

**Absolute scores are still low where it matters most.** On TrustyWebBench v1.8, which measures whether a model generates secure code from the start, Helium scores 7.5% against Hydrogen's 1.5%. Five times better is still a model that writes insecure code more than nine times out of ten on that harness. On SWE-sweep (repository-wide bug discovery and fixing), Helium reaches 9.1% vs 5.3% with the mini-SWE harness and 18.9% vs 13.5% with the Antigravity CLI harness using parallel subagents. Parallel workers raise the ceiling; they do not make the work correct. Verification stays your job.

**Every number is Google's, measured against Google's last model.** Hydrogen was five weeks old. Beating it by 40% on output tokens is a claim about Google's own previous release, not about the cheap tier of any rival, and no independent replication existed at launch. The safety trade also cuts both ways: Helium refuses benign graduate-level science queries less often (3.9% vs 6.3%) while cutting successful biological red-teaming attacks roughly 3x — a usefulness-versus-caution balance your deployment inherits whether you measured it or not.

**Churn is now a cost line.** A replacement model five weeks after its predecessor means prompts, thinking-level choices, and cost models tuned for Hydrogen need re-testing, and Google had not announced a Hydrogen retirement date in the API at launch. "Rolling out" also means the model may not appear on every surface on day one, particularly in Workspace.

**A swarm is an orchestration problem, not a discount.** Twenty-five parallel workers need task queuing, conflict handling when two workers touch the same thing, cost monitoring across dozens of concurrent calls, and a plan for the worker that stalls or contradicts another. Helium makes the workers cheap; it does not supply the foreman. That foreman is what n8n is for.

## The n8n pattern: route by thinking level

n8n's job here is not to be the model. It is to own the routing: which thinking level each step gets, how many workers run at once, what each may spend, and what happens when one is wrong. Five steps:

### Step 1 - Sort your steps into three jobs before you pick a model

List every model call in your workflow and label it: *decide* (classify, route, score — a fixed set of answers), *execute* (scoped, checkable work: extract, draft, look up, edit), or *judge* (plan, verify, handle the ambiguous case). Decide-steps are where money leaks: Google's own segmentation puts them on Gemini Decision 2 ($0.10 per million input tokens, no output-token charge, 120–170 ms answers) rather than any generative model. Execute-steps are Helium's home. Judge-steps stay on your largest model — Google's own guidance points hard architecture, debugging, and security verification at Gemini Carbon and frontier planning at Neon. If a step cannot be labeled, it is not ready to be automated.

### Step 2 - Set the thinking level per step, starting at minimal

Wire Helium through n8n's Google Gemini Chat Model node (or an HTTP Request node against the Gemini API) with the thinking level chosen per step, not per workflow. Start routing and labeling at `minimal` — Google reintroduced that level specifically for latency-sensitive routing and high-volume workloads moving off older Flash models — and raise a step only when your own evals show it failing. Record the level beside every result in your run log. A workflow where every call runs at `high` because nobody chose is paying xhigh prices for minimal work. Our [AI agent cost estimator](/tools/ai-agent-cost-estimator/) shows what that habit costs per month at your run volume.

### Step 3 - Fan out workers with a cap, a budget, and a merge rule

For execute-steps that split cleanly (research lookups, per-record extraction, per-file checks), run Helium workers in parallel batches — n8n's Loop Over Items with a batch size is the simple version — and cap concurrency at a number your rate limits and budget survive. Give the batch a total token budget before it starts, computed at $1.50/$7.50 per million, and stop the batch when the budget is spent rather than when the items run out. Define the merge rule in advance: what happens when two workers disagree, and which single result the workflow trusts. This is the step where a guard earns its keep: route the budget and kill-switch decisions through the [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/), whose budget caps, rate limits, and kill switch give the fan-out a tested place to record spend and block further calls. Cheap workers multiplied by an uncapped loop is just a faster way to spend.

### Step 4 - Gate every write, and escalate on disagreement

Workers may read, extract, and draft. They may not send, delete, publish, or pay. Have each worker return a structured proposal — action, target, payload, reason — and hold proposals at a Wait/approval node until a person or a judge-model check clears them. Treat worker disagreement as an escalation signal, not a tie to break by majority vote: when two scoped workers return conflicting facts, send that item to the judge lane (your large model, or a human) with both answers attached. Helium's discipline gains reduce how often this fires; they do not remove the need for it.

### Step 5 - Measure tokens per accepted result, not per call

Log, for every step: thinking level, input tokens, output tokens, and whether the result was accepted without rework. The number that decides whether Helium earns its place is cost per *accepted* result at each level — a minimal-level call that fails half the time and gets retried at high can cost more than one high call. Re-run that comparison whenever Google ships the next replacement, because on this cadence there will be one within weeks. Keep one known-answer probe in every batch: a record whose correct output you already know, checked before the rest of the batch is trusted.

## When not to use Helium

Skip it as your only model for hard planning, security verification, or anything where a wrong answer is expensive and hard to detect — Google itself routes those to Carbon and Neon. Skip the swarm entirely when your tasks do not split into independent, checkable pieces; parallel workers on entangled work produce conflicts, not speed. And skip the migration if your Hydrogen setup is measured and stable and the five-week churn costs you more in re-testing than 40% fewer output tokens saves — a measured boring pipeline beats an unmeasured exciting one.

## FAQ

### How much does Gemini Helium cost?

$1.50 per million input tokens and $7.50 per million output tokens on the paid tier, the same rate card as Hydrogen, with context caching at $0.075 per million (implicit only). Thinking tokens are billed as output. The claimed saving is efficiency — over 40% fewer output tokens at the default level for the same top score — not a lower price.

### What are Helium's thinking levels?

Five: `minimal`, `low`, `medium`, `high` (the default), and `xhigh`. Google reintroduced `minimal` for latency-sensitive routing, labeling, and high-volume workloads. Higher levels score higher on the Artificial Analysis Intelligence Index (55 at xhigh) and cost more time and tokens.

### Is Helium better than Hydrogen?

On Google's numbers, yes: 55 vs 50 on the Artificial Analysis Intelligence Index v5.1, 52.0% vs 44% on Zapier's AutomationBench v1.5, 74.3% vs 67.3% on Agents' Last Exam, and more than half the unrequested actions. All of those are vendor-reported at launch; independent replication will decide how much survives.

### Can n8n call Gemini Helium?

Yes — through the Google Gemini Chat Model node once the model appears in your account's model list, or through an HTTP Request node against the Gemini API using `gemini-helium` via `generateContent` or the Interactions API. Set the thinking level per step, cap parallel batches, and log tokens per accepted result.

### What is the 25-subagent example?

Google's launch demonstration: Gemini Neon dispatched 25 parallel Helium testers across a live 3D WebGL2 game to hunt bugs, then triaged the reports, fixed four real bugs, and replayed browser checks to verify each fix. It is a vendor demo of the coordinator-plus-workers pattern, not an independent benchmark.

## Key Takeaways

1. **The saving is tokens, not price** — Helium keeps Hydrogen's $1.50/$7.50 rate card and claims over 40% fewer output tokens at the default level for the same top score. Your saving exists only if your answers actually get shorter.
2. **Route by job, not by habit** — decide-steps belong on a scoring model like Decision 2 ($0.10/1M input, no output charge), execute-steps on Helium at the lowest thinking level that passes your evals, judge-steps on your largest model.
3. **Discipline is the headline for builders** — unrequested actions cut by more than half and shortcuts down to 1.2% matter more than raw speed, because they decide how much supervision a cheap worker still needs.
4. **Low absolute scores keep verification mandatory** — 7.5% secure-from-the-start code and 18.9% on SWE-sweep with parallel workers mean the gate and the probe stay, whatever the relative gains.
5. **Measure cost per accepted result** — log thinking level and tokens beside every accepted or rejected output, and re-run the comparison at the next model swap; on a five-week cadence, today's routing table expires quickly.

Next step: pick one workflow this week, label every model call decide/execute/judge, move the execute-steps to Helium at `minimal`, and compare cost per accepted result against your current setup. If the number does not move, the routing — not the model — is what to fix next. For the runtime those routed calls can run inside, see [Google AI Studio Managed Agents: Wire Into n8n Safely](/blog/google-ai-studio-managed-agents-n8n-sandbox-pattern/) — Google's hosted sandbox with cron triggers, driven from n8n behind a budget cap and an approval gate. Related: [Gemini 3.5 Flash Is Deprecated: Fix 3 Breaking Changes](/blog/gemini-35-flash-deprecated-routing-36-breaking-changes-n8n/) covers the automatic routing to 3.6 Flash and the prefill, sampling and tool-call fixes. Related: [Grok 5 Beta: Route n8n Work by Cost, Not Hype](/blog/grok-5-beta-n8n-routing-cost-pattern/) applies the same route-by-job discipline to a beta model priced at $2/$6 per million tokens.

*Sources: [Google's Gemini Helium announcement](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/) (December 18, 2026, read directly), [9to5Google](https://9to5google.com/2026/12/18/gemini-helium/) (December 18, read directly), and the [Gemini API changelog roundup](https://authorityaitools.com/blog/gemini-helium-live-duplex-1-lyria-4-decision-2-december-2026) covering December 15–18 (read directly) for model ID, caching, and Decision 2 details. Benchmarks and safety figures are Google's own unless stated. The n8n pattern is verified against the documented API behavior, not live-tested in this run. Trend signal: Google Trends Explore, US past 7 days, checked December 19, 2026.*
