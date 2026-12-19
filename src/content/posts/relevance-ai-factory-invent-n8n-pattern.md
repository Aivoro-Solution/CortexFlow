---
title: "Relevance AI Became an AI Factory Company — Steal the Factory Pattern for n8n"
description: "Relevance AI became an AI Factory company on Nov 18, 2026. What the factory model means, what it costs, and how to steal the pattern for n8n."
date: 2026-12-01
category: news
tags: ["relevance ai", "ai agents", "n8n", "automation", "ai factory"]
draft: false
featured: false
image: "/og/relevance-ai-factory-invent-n8n-pattern.webp"
---

"relevance ai" is a Breakout rising related query for "n8n" in Google Trends Explore (US, past 7 days, checked December 1, 2026). The dated event behind the renewed interest is a repositioning: on November 18, 2026, Relevance AI announced that it is now an AI Factory company, not a no-code agent builder.

The useful part is not the label. It is the operating model underneath it: specialist agents on production lines, quality checks before anything ships, and measurement against one business number. By the end of this article you will know what Relevance actually announced, what it costs, where the catches are, and how to run the same factory pattern inside n8n without buying the platform.

## What Relevance AI announced on November 18

Relevance AI's [November 18 post](https://relevanceai.com/blog/ai-factories-future-of-work) says the quiet part out loud: building an agent is now easy, and getting one trusted with critical work at scale is not. The company's answer is to stop selling the agent and start selling the system around it.

An AI Factory, in Relevance's definition, is a self-improving system of specialist agents and people working on production lines aimed at one business outcome — qualified pipeline, activated customers, or renewal revenue. Every factory combines seven parts:

- **Production lines:** the processes that achieve one goal, with agents running most steps and people completing, approving, or overseeing the rest.
- **Specialist agents:** one targeted job each, with clear constraints and access limited to what that job needs.
- **People:** domain experts who design the process, approve work, and make judgment calls.
- **Systems and data:** the CRM, email, chat, and third-party data each step needs.
- **Guardrails and checks:** quality tests every agent passes before a change goes live.
- **Monitoring and alerts:** dashboards that track process metrics and flag drift.
- **Self-improving loops:** checks that find and fix problems, measured in your systems of record.

The factory runs two loops. The first keeps it working: quality checks score production runs, an alarm points at the agent that dipped, and the fix either applies automatically or waits for a person to approve it. The second keeps it honest: on a schedule, the factory traces the deals its agents touched in the CRM and brings recommendations — a new agent, a step to change, a strategy to rethink — to the people in the control room. New models get tested against each agent's existing checks, and only the steps that pass switch over.

![Anatomy figure: the factory press](/figures/relevance-ai-factory-invent-n8n-pattern-factory-press.svg)

*Figure 1 — The factory press: incoming work drops from the hopper to a routing drum, the press stamps the quality check every item must pass, and checked work lands in production-line bins — inbound, outbound, event follow-up, ABM — feeding one KPI gauge. Notice the lit approval lever: the factory proposes fixes, but a person signs off before they ship.*

## Invent 2.0 is the factory engineer

The factory still needs an engineer. Relevance's is Invent 2.0, launched September 29, 2026, which the company describes as a solutions engineer agent: it interviews your experts, maps the process end to end, builds the specialist agents, sets up quality checks, and fixes what breaks.

Per the [Invent 2.0 announcement](https://relevanceai.com/press/invent-2-0), the workflow has four stages: process mapping (which decision points need human judgment, which parts become tools, agents, or workforces), agent construction and integration, quality assurance (performance benchmarks set before an agent goes live, live runs sampled against them, drift diagnosed with proposed fixes tested before shipping), and continuous improvement from live activity and error patterns.

The headline customer claim is Secure Code Warrior, whose VP of FP&A and Revenue Operations says Invent cut building time from weeks to less than a day. Relevance also reports a 7,500-employee tech company doubling quarterly pipeline in six months and an SMB closing more than $20,000 in new business within three weeks of launching a signals line. Treat all three as vendor-reported results: Relevance publishes no baselines, costs, or independent audits alongside them, so they show the shape of the pitch, not a benchmark you can budget from.

## What it costs, and the catch in the pricing

Relevance's [pricing documentation](https://relevanceai.com/docs/get-started/pricing), read December 1, 2026, lists three tiers. The Free plan is retired for new and existing accounts.

| Plan | Price | Actions/month | Vendor Credits/month | Users |
| --- | --- | --- | --- | --- |
| Pro | $19/month annual, $29 monthly | 2,500 | $20 (10,000 credits) | 2 build users, 1 project |
| Team | $234/month annual, $349 monthly | 7,000 | $70 (35,000 credits) | 5 build + 45 end users, 5 shared projects |
| Enterprise | Custom | Custom | Custom | Unlimited |

Two meters run at once. An Action is counted when an agent runs a tool — one email or a forty-step workflow each count once. Vendor Credits cover model and tool costs at wholesale with no markup, roll over indefinitely while you stay subscribed, and can be bypassed with your own API keys. Top-ups cost $80 per 1,000 Actions and $20 per 10,000 Vendor Credits.

The catch is the cliff and the gate. Pro to Team is a 12x jump ($19 to $234) for 2.8x the Actions, and the features the factory story leans on hardest — Agent Evaluations, SSO, RBAC, and audit logs — sit in Enterprise, priced through sales. A solo operator can build agents on Pro; running a governed factory with evaluations is an Enterprise conversation. That gap is exactly why the pattern is worth stealing for a tool you already run.

## Steal the factory pattern for n8n

n8n has no Invent. You are the factory engineer. The pattern below rebuilds the seven factory parts from n8n primitives — sub-workflows, the AI Agent node, the Wait node, and scheduled checks — in five moves.

### 1. Pick one number before you build anything

Choose a business number that already lives in your CRM: qualified meetings per week, activated accounts, renewal revenue. Record the baseline for the last four weeks before the factory touches anything. Every later decision — which station to fix, whether a model switch helped — gets measured against this number, net of run cost. A factory without a baseline is just agents with better branding.

### 2. Map the process once, and write down what "good" looks like

Write the process as stations: research the lead, vet it against your criteria, draft the outreach, schedule the meeting. For each station, collect ten good and ten bad examples from real work. That example set becomes your quality check — the same role Invent's pre-launch benchmarks play. If you cannot produce ten bad examples, you do not yet know the process well enough to automate it.

### 3. One specialist sub-workflow per station

Build each station as its own n8n workflow with one job, its own credentials scoped to only the systems it touches, and the cheapest model that passes its example set. Steps that need no judgment — dedupe, format checks, routing rules — run as plain IF and Code nodes, not model calls. A general agent that researches, vets, emails, and schedules in one run takes a different path at a different cost every time; four narrow stations take the same path, and when quality slips you know exactly which station to fix.

### 4. Put the quality gate before the write

No station writes to the CRM or sends email until its output passes the check. In n8n that means a scoring step against your example set, then a [Wait node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.wait/) approval for anything customer-facing, with the draft and its score attached. Log every run — station, model, cost, score, approver — to a table you can query later. Our [guide to connecting n8n to an MCP server](/blog/how-to-connect-mcp-server-n8n/) covers the tool wiring; the [n8n 2.43.0 guardrails release](/blog/n8n-2430-agent-guardrails-release/) covers the agent-side controls worth enabling alongside it.

### 5. Run both loops on a schedule

Loop one, nightly: sample the day's runs, score them against the example set, and alert on any station that dipped below its bar. That dip-check is the same job our [KPI Anomaly Watchdog](/templates/kpi-anomaly-watchdog/) template runs each morning — statistical baselines flag the anomaly, an AI agent explains it, and only the critical alerts page you immediately. Propose the fix — prompt, examples, model, or routing — but ship it only after it passes the same check, with a person approving. Loop two, weekly: trace the CRM records your stations touched and check whether they produced the number from step 1. Bring one recommendation to whoever owns the process. When a new model ships, run it against each station's example set and switch only the stations where it passes; the factory gets cheaper or better without a rebuild.

## Limits of this pattern

This article is pattern-verified from Relevance AI's official announcement, press release, and pricing documentation, read December 1, 2026. I did not run a Relevance AI factory or benchmark the n8n pattern against one; the customer results quoted are Relevance's own and unaudited. Prices can change without notice — confirm them on the pricing page before budgeting.

The honest trade-off: Relevance sells you the engineer. Invent maps, builds, tests, and watches, and Enterprise adds evaluations and audit logs. The n8n version gives you the same shape for the cost of your server and model calls, but the mapping, the example sets, and the weekly loop are your job, every week. If nobody on your team will own the control room, a factory pattern will decay into the same pile of unmeasured agents it was meant to replace. Start with one production line, prove it against the number, then extend.

## Key Takeaways

1. **Relevance AI became an AI Factory company on November 18, 2026** — the product is now the system around the agents, not the agents themselves.
2. **An AI Factory is seven parts aimed at one business number:** production lines, specialist agents, people, systems and data, guardrails and checks, monitoring, and self-improving loops.
3. **Invent 2.0 (September 29, 2026) is the factory engineer** — it maps processes, builds specialist agents, sets benchmarks, and proposes tested fixes.
4. **The pricing catch:** Pro is $19/month annual, Team jumps to $234, and Agent Evaluations plus SSO/RBAC/audit logs are Enterprise-only; the Free plan is retired.
5. **The n8n version:** one number, one signed-off process map, one specialist sub-workflow per station, a quality gate before every write, and two scheduled loops.

Next step: pick one repeatable process you already run weekly, write down its number and ten good and ten bad examples, and build the first station this week. If the example set is hard to write, that is the process telling you it is not ready.

## FAQ

### What is an AI Factory?

Relevance AI defines it as a self-improving system of specialist agents and people working on production lines aimed at one business outcome, such as qualified pipeline or renewal revenue. It combines production lines, specialist agents, people, systems and data, guardrails and checks, monitoring and alerts, and self-improving loops. The difference from a standalone agent is measurement: a factory is judged on the business number, not on tasks completed.

### What is Invent 2.0?

Invent 2.0 is Relevance AI's factory engineer agent, launched September 29, 2026. It works like a solutions engineer: it interviews your experts, maps the process, builds a coordinated team of specialist agents, sets performance benchmarks before they go live, samples live runs against those benchmarks, and proposes fixes that are tested before shipping.

### How much does Relevance AI cost?

As of December 1, 2026, Pro is $19/month billed annually ($29 monthly) with 2,500 Actions and $20 of Vendor Credits per month; Team is $234/month annually ($349 monthly) with 7,000 Actions and $70 of credits; Enterprise is custom. The Free plan is retired. Extra capacity costs $80 per 1,000 Actions and $20 per 10,000 Vendor Credits.

### What is an Action in Relevance AI pricing?

An Action is counted when an agent runs a tool, whether that tool sends one email or runs a complex multi-step workflow. Vendor Credits are the separate meter for model and tool usage costs, passed through at wholesale with no markup; bringing your own API keys bypasses Vendor Credits entirely.

### Can I build an AI Factory in n8n instead?

Yes, with you playing the factory engineer. Pick one business number and baseline it, map the process into stations with good and bad examples for each, build one specialist sub-workflow per station with scoped credentials, gate every write behind a quality check and approval, then run a nightly drift check and a weekly outcome check. You lose Invent's automation and Enterprise evaluations; you keep the operating model at self-hosted cost.
