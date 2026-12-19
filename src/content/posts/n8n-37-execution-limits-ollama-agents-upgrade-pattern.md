---
title: "n8n 3.7 Adds Execution Limits and Ollama Agents — Run 3.6.4 in Production, Test 3.7 on Staging"
description: "n8n 3.7.0 beta adds execution limits, Ollama agents and service accounts while 3.6.4 goes stable. What changed, the catches, and a safe upgrade pattern."
date: 2026-12-17
category: news
tags: ["n8n", "ai-agents", "automation", "upgrade"]
draft: false
featured: false
image: "/og/n8n-37-execution-limits-ollama-agents-upgrade-pattern.webp"
---

Search interest in n8n's docs spiked this week — "n8n doc" hit **Breakout** as the #1 rising related query for "n8n" in Google Trends (US, past 7 days, checked December 17, 2026). The reason is a release train moving fast: **n8n 3.7.0 shipped on the beta track on December 15, 2026, and the same day 3.6 became the stable release**, with Docker's `stable` and `latest` tags pointing to 3.6.4.

That split is the whole story. The headline features — workflow execution limits, Ollama support for n8n Agents, agents running as service accounts — live in 3.7, which is beta. What your production instance should run today is 3.6.4. Below: what actually changed, the catches that matter (a Preview limit that silently drops polling events is the big one), and a five-step upgrade pattern that gets you the stable fixes now without betting production on a beta.

## What shipped on December 15

[The n8n Blog's 3.7 roundup](https://then8nblog.com/news/n8n-3-7-release-roundup) (December 16, 2026), which upgraded a test instance through both steps, summarises the state of play:

| Item | Detail |
|---|---|
| 3.7.0 | Released December 15, 2026, **beta track** (`beta`/`next` tags). A 3.7.1 image followed on December 16. |
| 3.6.4 | Became **stable** December 15 (`stable`/`latest` tags). Includes the December 10 security fixes (patched versions 3.5.6 / 3.6.1). |
| 2.x maintenance | 2.50.12 on December 15, 2.50.13 image December 16. |
| Upgrade test | 3.5.7 → 3.6.4 ran 16 database migrations, ready in 9 seconds; 3.6.4 → 3.7.0 ran 10 migrations (3 for execution limits), also 9 seconds. Both test workflows kept working. Small instance — says nothing about a large database. |

The 3.7 feature list, from n8n's docs and changelog as reported by the roundup and [AI Agent News](https://aiagentnews.io/stories/n8n-3-7-0-adds-ollama-agents-service-accounts-and-model-guardrails) (December 15):

**Workflow execution limits (Enterprise, Preview).** Cap production executions per day, week or month — UTC boundaries — for the whole instance or per project (plus one shared setting for personal projects). An execution runs only if *both* the instance and its project are under their limits. What counts: production executions from triggers, schedules, webhooks, forms and hosted chat, plus retries, CLI and evaluation executions. Manual editor runs, error workflows, sub-workflows and agent messages do not count. At the limit, webhooks get `429 Too Many Requests` with a `Retry-After` header, scheduled runs are skipped, and refused executions create no execution record. There is no settings page yet — owners and admins set limits through the public API under `/api/v1/execution-limits`.

**Ollama support for n8n Agents.** A new Ollama provider entry lists the models installed on the Ollama server your credential connects to, so standalone Agents can run on local models the way AI Agent nodes already could.

**Agents as service accounts.** A published agent now runs as its own service account, with audited logins and per-run audit events. The changelog lists a service accounts API (create, list, update, delete, manage credentials, client-credentials login) — though the roundup notes the public API specification on its test instance had no service-account endpoints yet, so treat that surface as "look for it in the docs," not confirmed.

**Guardrails around model calls.** Guardrails can now run before and/or after model calls, with stage selection in the tool guardrails dialog, plus tool and budget guardrails in evaluation runs.

**n8n Assistant providers and admin controls.** Amazon Bedrock and Microsoft Foundry join as Assistant model providers (Google Vertex AI appears in model settings too), with environment-variable controls: `N8N_INSTANCE_AI_PERMISSIONS` for approval modes, `N8N_INSTANCE_AI_MCP_ACCESS_ENABLED` for MCP registry access, and `N8N_INSTANCE_AI_TRUSTED_DOMAINS` for fetch-without-asking domains. Admins can also turn off outbound network access in Assistant sandboxes. New Assistant chats use the agents runtime by default.

**Public API additions.** `GET /api/v1/workflows` accepts `sortBy`/`sortOrder` (twelve sortable fields), and a new `GET /api/v1/workflows/{workflowId}/publication-status` endpoint reports whether a published workflow's triggers actually activated (`in_progress`, `published`, `partial`, `failed`, `not_published`) — because n8n activates triggers in the background, so the publish call can return before they are live.

**One default you must check:** the Google Vertex Chat Model node's default model changes from the retired `gemini-2.5-flash` to `gemini-3.8-flash`. Nodes where you picked a model keep it; nodes relying on the default silently change models.

![Fig 1 — The quota press: workflow execution cards pass a counting press, and the lit gate card is refused once the counter hits the limit.](/figures/n8n-37-execution-limits-ollama-agents-upgrade-pattern-quota-press.svg)

*Fig 1 — Execution limits as a press with a counter. Notice the lit refused card: at the limit there is no execution record at all, which is why the gate needs a ledger and an alert in front of it, not just a cap.*

## The catches, kept central

**Execution limits are Preview, Enterprise-only, and soft.** n8n's own docs say "Avoid relying on them in production." Usage counts can be about 10 seconds old, so a few executions can still start after the maximum is reached. And the sharpest edge: while a limit is reached, most polling triggers skip new events — and those events do not replay later. A cap that silently eats a polling trigger's events is a data-loss feature wearing a cost-control costume. If cost control is the goal, price your monthly execution volume first — our [automation cost calculator](/tools/n8n-cost-calculator/) shows which n8n, Zapier or Make tier your volume actually needs, and [n8n vs Zapier](/compare/n8n-vs-zapier/) shows why per-execution billing changes the answer at multi-step volumes. If you enable limits, the workflows behind polling triggers need their own reconciliation, or they need to be exempt.

**"Refused executions create no record" cuts both ways.** Clean accounting, yes — but also no execution row to debug when a webhook caller asks why nothing happened. The `429` with `Retry-After` is your only receipt. Log it on the caller side, or the first sign of a hit limit is a customer asking where their automation went.

**Beta means the API surface can move.** The service-accounts API is in the changelog but was not in the served API specification on the roundup's test instance. Build against 3.7's new endpoints only behind a version pin, and re-check the specification on the exact patch you deploy (3.7.1 already exists).

**3.6 stable is a silent move if you track tags.** If your Compose file says `stable` or `latest`, your next `docker compose pull` moves you from 3.5 to 3.6 without asking. That is fine if intended, an incident if not. Pin the number.

**2.x → 3.x is still one-way.** Nothing in 3.7 changes that. The 2.x maintenance line (2.50.13) remains the right home until you have run the migration report and rehearsed the move — the December 6 checklist on this blog covers that path.

Honest limit on this article: the pattern below is verified from n8n's docs, the 3.7.0 changelog, and the roundup's hands-on upgrade test — not from running 3.7.0 on a production instance here. The execution-limits endpoints returned `403` ("Your license does not allow for feat:executionLimits") on the roundup's non-Enterprise test instance, so the limit behaviour above is docs-verified, not live-tested.

## The upgrade pattern: stable now, 3.7 on staging

**Prerequisites:** a self-hosted n8n instance (Docker Compose assumed), a database backup you have restored at least once, and a staging instance you can break. Placeholders: `<your-instance>` is your n8n base URL; `<workflowId>` is any workflow ID from the editor URL.

### Step 1 - Pin 3.6.4 in production and take the backup first

Move production to the new stable deliberately, not by tag drift:

```yaml
services:
  n8n:
    image: n8nio/n8n:3.6.4
  n8n-runner:
    image: n8nio/runners:3.6.4
```

Pinning the exact version — and giving the task runner the same tag — is what makes the next step reversible. Take a database dump before `docker compose up -d`, then confirm the editor loads and your two most important webhook workflows still return the same output as before. **You should see the version in Settings match 3.6.4 and your test webhooks answer identically; anything else means stop and restore.**

### Step 2 - Audit the two defaults that change under you

Two changes bite without an error message. First, find every Google Vertex Chat Model node that never had a model explicitly picked — those are the ones that switch to `gemini-3.8-flash` on 3.7 (and the old default is retired, so staying put is not an option either). Second, if you built OpenTelemetry dashboards on the flat span structure, 3.7 nests sub-node spans under their caller — your dashboards will quietly misread until updated.

Verify it: export your workflows and grep the JSON for the Vertex node type with no model parameter. That list is your fix queue.

### Step 3 - Stand up 3.7.0 on staging and rehearse the limit behaviour

On staging, upgrade to 3.7.0 (or 3.7.1) and — if you hold an Enterprise licence — set a deliberately tiny execution limit through the API so you can watch the edges: send webhooks past the cap and confirm you get `429` with `Retry-After`; watch a scheduled run skip; and, most importantly, put a polling trigger behind the limit and confirm with your own eyes that skipped events do not replay. That last behaviour is the one that decides which workflows may ever sit behind a limit.

This is the step where the [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) earns its place: execution limits cap *how much* runs, but they do not check *what* runs. The template puts idempotency keys, budget caps, rate limits and a kill switch in front of outbound actions, so the executions that do pass the quota press still cannot double-send or run away. Cap plus guard, not cap instead of guard.

### Step 4 - Wire the publication-status endpoint into your deploy check

The new endpoint exists because "published" and "triggers active" are not the same moment. Add it to whatever you already use to verify a deploy:

```bash
curl -H "X-N8N-API-KEY: <your-api-key>" \
  "<your-instance>/api/v1/workflows/<workflowId>/publication-status"
```

You should see `"status":"published"` with each trigger `"status":"activated"`. A `partial` or `in_progress` that never settles is a trigger that will silently miss events — exactly the failure this endpoint was built to expose. Poll it after every publish in CI instead of trusting the publish response.

### Step 5 - Try Ollama agents and service accounts where they are safe to learn

On staging, point a standalone Agent at your Ollama server and confirm the provider lists your installed models. Then publish one low-stakes agent and check its runs carry the service-account identity in the audit trail. Keep both on staging until the service-accounts API surface is confirmed in the specification of the patch you run — changelog-listed is not the same as contract-stable.

## When not to upgrade yet

Stay on 2.50.13 if you have not rehearsed the one-way 3.x migration; 3.7 adds nothing that justifies skipping that rehearsal. Stay on 3.5.x only until you can take the 3.6.4 step with a backup — 3.6.4 carries the December 10 security fixes, so "later" should mean days, not months. And do not enable execution limits on any project whose polling triggers feed records you cannot reconstruct; Preview plus no-replay is a combination to respect.

## FAQ

### Is n8n 3.7.0 stable?

No. 3.7.0 shipped December 15, 2026 on the beta track. The stable release as of December 16 is 3.6.4 (`stable`/`latest` Docker tags). Run 3.6.4 in production; test 3.7 on staging.

### Who can use workflow execution limits?

Enterprise plans (Cloud and self-hosted) on n8n 3.7.0+, in Preview. They are set through the public API under `/api/v1/execution-limits`; there is no settings page yet. On a non-Enterprise instance the endpoints answer `403`.

### What happens when an execution limit is reached?

Webhooks receive `429 Too Many Requests` with a `Retry-After` header, scheduled runs are skipped until the period resets (day, week or month, UTC), and refused executions create no execution record. Polling triggers skip new events while limited, and those events do not replay. The limit is soft — counts can be ~10 seconds stale.

### What is new for AI agents in 3.7?

Ollama as a model provider for n8n Agents, published agents running as their own service accounts with audit events, guardrails before/after model calls, durable agent tasks on by default, and Amazon Bedrock / Microsoft Foundry as n8n Assistant providers with env-var admin controls.

### I am on 2.x. Should I jump to 3.7?

No — 2.x to 3.x is a one-way major upgrade regardless of the 3.x patch. Stay on the 2.x maintenance line (2.50.13) until you have run the migration report and rehearsed the move on staging, then land on the current stable 3.x, not the beta.

## Key Takeaways

1. **3.6.4 is production; 3.7.0 is the test bench** — the December 15 split means "upgrade" and "try the new features" are two different moves.
2. **Execution limits are Preview, Enterprise-only, soft (~10s), and drop polling events without replay** — cap webhooks and schedules freely, keep irreplaceable polling feeds out from behind the cap.
3. **Refused executions leave no record** — the webhook `429` is your receipt; log it caller-side or the limit fails silently.
4. **Check the Vertex default-model switch and pin your Docker tags** — the two changes most likely to surprise a quiet instance.
5. **Use publication-status after every publish** — "published" no longer has to mean "probably active."

Next step: pin 3.6.4, take the backup, and put 3.7.0 on staging this week. The quota press is coming to production eventually — meet it first where a dropped event costs you nothing.
