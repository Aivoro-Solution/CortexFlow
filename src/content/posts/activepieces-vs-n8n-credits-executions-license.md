---
title: "Activepieces vs n8n in 2026: Credits, Executions, Users and the License Line"
description: "Activepieces vs n8n compared on credits, executions, users, license, MCP and self-hosting after Activepieces 0.94.0 shipped on Nov 25, 2026."
date: 2026-11-30
category: automation
tags: ["activepieces", "n8n", "automation", "comparison", "pricing"]
draft: false
featured: false
image: "/og/activepieces-vs-n8n-credits-executions-license.webp"
---

"activepieces vs n8n" is a Breakout rising related query for "n8n" in Google Trends Explore (US, past 7 days, checked November 30, 2026). The dated event behind the renewed comparison is a release: Activepieces 0.94.0 shipped on November 25, 2026, with parallel batch processing, faster code steps, and workers that finish running flows before stopping.

The comparison is closer than the headline prices suggest. Both tools charge per run, not per step. The decision turns on three quieter things: how many people need to build, whether the license fits how you host, and how AI steps are billed on top of the run. By the end of this article you will be able to price the same workload on both tools and pick based on your team size and hosting model, not on a feature checklist.

## Why the comparison is back: Activepieces 0.94.0

Activepieces 0.94.0, published November 25, 2026, is a reliability and throughput release. Per the project's GitHub release notes:

- **Process in Batches** splits a long list into batches, runs each batch as its own run in parallel, and continues when every batch has finished.
- **Faster code steps:** Deno code steps went from about 118 ms to about 50 ms per step in the project's test loop of 300 small code steps.
- **Workers stop gracefully:** when a worker stops for a deploy or scale-in, it finishes the flows it is running instead of cutting them off and restarting from step 1. The bundled docker-compose sets a 705-second stop grace period; self-hosters running workers another way need the same grace period or runs are still cut off.
- **LiteLLM as an AI provider,** with model discovery and spend tracking, plus live tables and a next-run indicator on the flow toggle.

The upgrade notes matter as much as the highlights. Several pieces change behavior or output in this release — Google Sheets, Gmail, HubSpot, Postgres, and RSS among them — and the release notes tell you to read the Breaking Changes page before upgrading. Treat 0.94.0 as a reason to re-run the comparison, not as a reason to upgrade production flows blind.

## The billing unit both tools share

Activepieces meters in credits. n8n meters in executions. The unit underneath is the same: one full run of a flow or workflow, however many steps it contains.

Activepieces states it plainly on its [pricing page](https://www.activepieces.com/pricing): "A run is one credit however many steps it has, and AI sits on top." n8n makes the same point from the other direction: "Unlike other tools that charge per step or user, n8n lets you build freely and only pay when a workflow runs from start to finish."

Where they differ is what sits on top of the run:

- **Activepieces:** an AI step costs what the model call actually cost, converted into credits, and each agent tool call is 1 credit. On Plus and above you can connect your own AI provider keys, which makes every AI step 1 credit and moves the model cost to your provider bill.
- **n8n:** an execution is one workflow run from start to finish. The pricing table lists a separate Assistant credit allowance (1,600/month on Starter, up to 9,600/month on Pro) for the AI Assistant, distinct from the execution count.

![Anatomy figure: the metering press](/figures/activepieces-vs-n8n-credits-executions-license-metering-press.svg)

*Figure 1 — The metering press: incoming runs drop onto one counter that counts each run once, however many steps it carries; the stamp adds the AI surcharge on top, and the bins hold the monthly allowances — 1,000 credits, 2,500 executions, 10,000 runs. Notice the lit user gate: the allowance is rarely the binding limit; the seat count is.*

## Head to head

Prices below were read from the vendors' own pricing pages on November 30, 2026. Activepieces bills in US dollars; n8n lists prices in euros. Compare the size of the gap, not the cents.

| Criterion | Activepieces | n8n |
| --- | --- | --- |
| Billing unit | Credits: 1 per run, AI steps extra | Executions: 1 per workflow run |
| Free option | Free cloud plan: $0, 1,000 credits/month, up to 5 users; self-hosted Community Edition | Self-hosted Community Edition on GitHub; cloud plans start with a free trial |
| Entry paid plan | Plus: $20/month flat, 10,000 credits, up to 5 users | Starter: €20/month billed annually, 2,500 executions, unlimited users |
| Next plan | Team: $200/month flat, 50,000 credits, 25 users, SSO | Pro: €50/month billed annually, 10,000 executions, unlimited users |
| Going over | Plus/Team keep running at $0.007 per extra credit; Free runs past quota wait for the monthly refresh | Upgrade the plan; executions at the limit fail immediately rather than queue |
| Users | Free and Plus cap at 5; Team includes 25 | Unlimited users on Starter, Pro, and Enterprise |
| License | MIT-licensed core; enterprise features under a commercial license | Sustainable Use License (fair-code, source-available, not OSI open source); `.ee` files need an Enterprise license |
| MCP | One built-in MCP server per project exposing connected apps as tools; included on every plan, cloud or self-hosted | MCP Client Tool node connects agents to external MCP servers |
| Self-hosting | Community Edition core; paid tiers add access control, audit, and team separation | Community Edition; Business (€667/month billed annually) is self-hosted only |

Two cells deserve a warning. First, the n8n Pro execution quota: n8n's support FAQ lists Pro-1 at 10,000 executions, while the pricing comparison table has displayed 25k for Pro in the same page load. Confirm the Pro quota at checkout before you budget from it. Second, Activepieces AI step pricing: older guides list fixed tiers (2, 10, or 20 credits by model class), but the current pricing FAQ says an AI step costs what the model call actually cost, converted into credits. Budget AI-heavy flows from your own test runs, not from a fixed-tier table.

## Price the same workload

Take a non-AI workflow — a form sync, an order notification, a nightly report — and price it at three volumes:

- **1,000 runs/month:** Activepieces Free covers it at $0 (exactly the allowance). n8n Starter at €20/month billed annually covers it with headroom. Self-hosted, both cost only your server.
- **2,500 runs/month:** Activepieces Plus at $20/month (10,000 credits) covers it. n8n Starter at €20/month billed annually covers it exactly.
- **10,000 runs/month:** Activepieces Plus at $20/month covers it exactly for non-AI runs. n8n Pro at €50/month billed annually covers it at the 10,000-execution figure — with the quota-confirmation warning above.

The pattern: Activepieces Cloud is cheaper at a few thousand runs because Plus includes 10,000 credits for $20. n8n's advantage is not the entry price; it is that users are unlimited, so a team of twelve builders pays the same as a team of two. On Activepieces, the sixth builder forces the jump from Plus ($20) to Team ($200), because Free and Plus cap at 5 users. To price your own run volume against n8n, Zapier and Make tiers side by side, run it through our [automation cost calculator](/tools/n8n-cost-calculator/). For the full head-to-head — pricing tables, AI agents, self-hosting, and the verdict by use case — see [n8n vs Activepieces](/compare/n8n-vs-activepieces/).

AI steps change the math on both sides. On Activepieces, a run with AI steps costs 1 credit plus the converted model cost, unless you bring your own provider keys on Plus or above, which flattens every AI step to 1 credit. On n8n, the execution still counts once; your model spend depends on the credentials and providers your AI nodes call. For AI-heavy workloads, run one real workflow on both tools for a week and compare the meter, not the pricing page.

## Users and license decide more than price

**Pick Activepieces if** you want the cheapest hosted plan at a few thousand runs, you have five or fewer builders, or the MIT-licensed core matters — for example, you host automations for clients and need a permissive license for the core. The free cloud plan (1,000 credits, no card) is also the fastest way to test a flow without standing up a server.

**Pick n8n if** more than five people build workflows, you self-host for your own business, or your automations need n8n's deeper code and AI-agent toolbox. Unlimited users on every plan removes the seat-count cliff entirely.

The license line is the one agencies must read before choosing. Activepieces' core is MIT-licensed, with enterprise features under a separate commercial license. n8n ships under the Sustainable Use License: you may use and modify it for your own internal business purposes or personal use, and distribute it only free of charge for non-commercial purposes. Running n8n for your own company is squarely allowed; selling access to a hosted n8n instance is the restricted case and needs a separate agreement. This is a summary, not legal advice — if client hosting is your business model, read both licenses and get the vendor's answer in writing.

## MCP and agents

Activepieces includes one MCP server per project that exposes every connected app as a tool through a single URL. Its [MCP page](https://www.activepieces.com/mcp) lists 778 apps, says the server is free on every plan including the free cloud tier and self-hosted deployments, and describes OAuth sign-in with limited scopes and credentials stored under 256-bit encryption with no API to retrieve them. The 0.94.0 release also adds MCP client OAuth2 support.

n8n takes the client-side route: the MCP Client Tool node lets an n8n AI Agent call tools from external MCP servers you connect. If your agent architecture is "one platform exposes all my apps as tools," Activepieces' built-in server is the shorter path. If your architecture is "my workflow orchestrates several MCP servers," n8n's client model fits. Our [guide to connecting n8n to an MCP server](/blog/how-to-connect-mcp-server-n8n/) covers the wiring pattern.

Either way, scope the agent before you connect it. A single MCP URL that can call actions across hundreds of apps is convenient and dangerous in the same way: put approval gates before write actions, and log every tool call.

## When to pick which

- **Solo builder or small team, hosted, a few thousand runs:** Activepieces Plus at $20/month.
- **More than five builders:** n8n, because unlimited users avoid the $200 Team jump.
- **Agency hosting automations for clients:** Activepieces' MIT core is the safer default; read the enterprise-feature boundary before promising white-label embedding.
- **Self-hosting for your own business:** either works; n8n's Community Edition is the lighter, more mature self-host for most teams, and our [npm-to-Docker migration guide](/blog/n8n-npm-to-docker-migration/) covers the production setup.
- **AI-agent-first platform with one MCP endpoint:** Activepieces.
- **Complex workflows with code, sub-workflows, and approval gates:** n8n.

## Limits of this comparison

Prices and limits were read from the vendors' pricing pages on November 30, 2026, and both vendors can change them without notice. I did not migrate a production workflow between the two tools for this article; the workload pricing is arithmetic from published allowances, not a benchmark. Self-hosting costs exclude your server, backups, monitoring, and upgrade time, which are real on both tools. The n8n Pro quota discrepancy and Activepieces' variable AI-step conversion are flagged above because they are the two numbers most likely to surprise you after signup.

## Key Takeaways

1. **Both tools charge per run, not per step** — Activepieces in credits, n8n in executions; AI usage sits on top of the run.
2. **Activepieces Plus is the cheaper hosted entry:** $20/month for 10,000 credits, against n8n Starter at €20/month billed annually for 2,500 executions.
3. **Users are the cliff:** Activepieces Free and Plus cap at 5 users before the $200 Team plan; n8n includes unlimited users on every plan.
4. **The license line matters for agencies:** Activepieces' core is MIT; n8n's Sustainable Use License allows internal business use but restricts selling hosted access.
5. **Activepieces 0.94.0 (Nov 25, 2026) adds Process in Batches and graceful worker shutdown** — and breaking piece changes you should read before upgrading.

Next step: count your monthly runs, your AI steps, and your builders. If builders ≤ 5 and runs ≤ 10,000, trial Activepieces Plus; if builders > 5 or you already run n8n, stay and confirm the Pro quota at checkout before upgrading.

## FAQ

### Is Activepieces cheaper than n8n?

On hosted plans at a few thousand runs, yes: Activepieces Plus is $20/month for 10,000 credits, while n8n Starter is €20/month billed annually for 2,500 executions and Pro is €50/month for 10,000. Self-hosted, both cores are free to run; you pay for the server and operations. Currencies differ (USD vs EUR), so compare the gap, not exact cents. If Zapier is the other name on your shortlist, our [n8n vs Zapier comparison](/compare/n8n-vs-zapier/) runs the same arithmetic against Zapier's task-based pricing.

### Is n8n open source?

Not in the OSI sense. n8n is source-available under the Sustainable Use License, a fair-code license that permits use and modification for your own internal business or personal purposes and free non-commercial distribution. Files with `.ee` in the name require an Enterprise license. Activepieces' core is MIT-licensed, with enterprise features under a commercial license.

### Can I self-host both for free?

Yes. Activepieces' Community Edition is the automation core on its own; paying adds access control, audit visibility, team separation, and support. n8n's Community Edition is a standard self-hosted version available on GitHub. In both cases "free" means no license fee — you still run and maintain the server.

### What changed in Activepieces 0.94.0?

Released November 25, 2026: Process in Batches for parallel list processing, Deno code steps roughly twice as fast in the project's test (about 118 ms to about 50 ms per step), workers that finish running flows before stopping, LiteLLM as an AI provider with spend tracking, live tables, and new pieces. Several pieces change behavior or output, so read the Breaking Changes page before upgrading.

### Which tool is better for AI agents?

Activepieces gives each project one MCP server exposing connected apps as tools, included on every plan. n8n's MCP Client Tool lets its AI Agent node call external MCP servers. Choose Activepieces for a single governed tool endpoint; choose n8n when the workflow itself is the orchestrator and needs approval gates, sub-workflows, and code steps around the agent.
