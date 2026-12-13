---
title: "VC Deal Flow Screening & Partner Router"
description: "Screen inbound VC deals in n8n: webhook intake, dedup guard, AI thesis scoring, partner routing, Sheets log and Telegram alerts."
date: 2026-12-13
category: "automation"
difficulty: "intermediate"
workflow: "/templates/vc-deal-flow-screening-router.json"
integrations: ["Webhook", "OpenAI", "Google Sheets", "Telegram"]
---

## How it works

Inbound deal flow is becoming a data problem: funds handling hundreds of inbound decks a month are wiring form and email intake into n8n pipelines that extract sector, stage, and founders, check the deal against the fund thesis, and route it to the right partner — and recent industry surveys report AI use in investment decisions roughly doubling year over year. This template is that pipeline in one importable workflow:

1. **STEP 1 — Intake + fund config** — `Webhook — Deal Intake` (POST, path `vc-deal-flow`) receives the pitch from your form or email-forward tool: `company`, `founder_name`, `founder_email`, `website`, `deck_url`, `deck_text` (or `pitch_summary`), `stage`, and `ask`. `CONFIG — Fund Thesis & Routing` holds every editable value: thesis sectors, stages, geographies, check size, excluded sectors, the partner expertise map, sheet ID, Telegram chat ID, and the two score thresholds.
2. **STEP 2 — Dedup guard** — `Normalize Deal + Deal Key` cleans the payload and builds a deal key from the normalized company name plus website domain (falling back to founder email). `Read Deal Log` pulls the existing log and `Check Duplicate` compares keys: a repeat submission is appended as `DUPLICATE_SKIPPED`, a short Telegram notice fires, and the deal is never re-scored.
3. **STEP 3 — Log NEW → SCREENING** — a fresh deal is appended to the `Deals` tab with status `NEW`, then `Mark SCREENING` flips it to `SCREENING` before the AI runs, so even a crashed run leaves an audit trail.
4. **STEP 4 — AI thesis scoring** — `AI Agent — Thesis Screening` (gpt-4o-mini with `Structured Output Parser — Screening`) extracts company, founders, sector, sub-sector, stage, geography, revenue model, traction, and ask amount, then scores thesis fit 0–100 with fit reasons, red flags, a recommended partner (matched against your expertise map), and a `ROUTE` / `PASS` / `REVIEW` decision. It is instructed to never invent traction or founder backgrounds — missing information lowers the score and lands in red flags. `Mark SCORED` writes everything back to the sheet.
5. **STEP 5 — Score gate + routing** — `Prepare Screening Result` applies your thresholds deterministically: score at or above the route threshold → `Mark ROUTED`; at or above the review threshold → `Mark NEEDS_REVIEW`; below that → `Mark PASSED`. A pass is only logged for a human to see — **this workflow never sends a decline email to the founder.**
6. **STEP 6 — Partner alert** — `Build Partner Alert` composes the internal summary (score, sector/stage/geography, ask, traction, fit reasons, red flags, recommended partner, deck link) and `Telegram — Partner Alert` sends it to your partners' chat. Duplicates get their own short notice through the same final node.

**Status flow in Sheets:** `NEW` → `SCREENING` → `SCORED` → `ROUTED` / `NEEDS_REVIEW` / `PASSED` (repeat submissions → `DUPLICATE_SKIPPED`)

## Set up steps

You'll need:

- n8n (self-hosted or cloud) — [n8n.io](https://n8n.io)
- An OpenAI API key — sign up at [platform.openai.com/signup](https://platform.openai.com/signup), then create a key under API keys
- A Google Workspace account — [workspace.google.com](https://workspace.google.com); connect a Google Sheets OAuth2 credential in n8n and prepare one spreadsheet with a `Deals` tab
- A Telegram bot — create one via [@BotFather](https://core.telegram.org/bots#botfather) (`/newbot`), add it to your partners' group, and get the chat ID from [@userinfobot](https://t.me/userinfobot)
- A form or email tool that can POST JSON to a webhook (Typeform, Tally, Google Forms via a webhook add-on, or an email-forwarding service) — the payload fields are listed in step 5 below

Your `Deals` tab needs these headers (copy-paste this row exactly; the workflow fills the columns in):

`Received At | Deal Key | Company | Founders | Founder Email | Website | Deck URL | Sector | Sub-Sector | Stage | Geography | Revenue Model | Traction | Ask Amount | Thesis Fit Score | Fit Reasons | Red Flags | Recommended Partner | AI Decision | Status | Notes`

Steps:

1. **Import the workflow** — in n8n, Workflows → Import from File → select `vc-deal-flow-screening-router.json`.
2. **CONFIG — Fund Thesis & Routing** — open the Set node and fill in:
   - `fund_name` — your fund's name (used in the screening prompt)
   - `thesis_sectors` — comma-separated sectors you invest in (default: `B2B SaaS, Fintech, Climate Tech`)
   - `thesis_stages` — stages you fund (default: `Pre-seed, Seed, Series A`)
   - `thesis_geographies` — geographies you cover
   - `check_size_range` — your typical first check, e.g. `USD 250k-2M first check`
   - `excluded_sectors` — hard-pass sectors; a match scores under 20
   - `partner_expertise_map` — who covers what, e.g. `Partner A: Fintech, B2B SaaS | Partner B: Climate Tech, Healthtech` (use real partner names — the AI recommends from this list)
   - `sheet_id` — the ID in your spreadsheet's URL
   - `deals_tab` — log tab name (default: `Deals`)
   - `telegram_chat_id` — chat ID for partner alerts
   - `route_threshold` — score at or above this routes to a partner (default: `70`)
   - `review_threshold` — score at or above this (but below route) needs human review; below it is logged as `PASSED` (default: `45`)
3. **Select your credentials** — Google Sheets OAuth2 in `Read Deal Log`, `Log DUPLICATE_SKIPPED`, `Log Deal — Status NEW`, `Mark SCREENING`, `Mark SCORED`, `Mark ROUTED`, `Mark NEEDS_REVIEW`, and `Mark PASSED`; OpenAI in `OpenAI Chat Model — Screening`; Telegram in `Telegram — Partner Alert`.
4. **Create the sheet** — add the `Deals` tab with the exact header row above. The dedup guard reads this tab on every submission, so do not rename the `Deal Key` or `Status` headers.
5. **Point your intake at the webhook** — activate the workflow, copy the production URL from `Webhook — Deal Intake`, and have your form/email tool POST JSON like `{"company": "...", "founder_name": "...", "founder_email": "...", "website": "...", "deck_url": "...", "deck_text": "...", "stage": "Seed", "ask": "$1.5M"}`. Send the deck's extracted text or a pitch summary in `deck_text` — the AI screens from that text, it does not open the deck link. Common field aliases (`company_name`, `pitch_summary`, `ask_amount`, …) are also accepted.
6. **Test it** — submit one on-thesis deal and one repeat of the same company: the first should land in the sheet as `ROUTED`, `NEEDS_REVIEW`, or `PASSED` with a Telegram alert; the repeat should log as `DUPLICATE_SKIPPED` without a second AI call. Then check the sheet row for the extracted sector, score, fit reasons, and red flags before trusting the thresholds on live flow.

## Customize it

- **Tune the gate** — raise `route_threshold` to `80` if partners complain about noise; lower `review_threshold` to `35` if too many borderline deals are being passed unseen. The sheet's score column tells you where the natural cut sits after a few weeks.
- **Per-partner chats** — replace the single Telegram alert with a Switch on `recommended_partner` so each partner gets deals in their own chat or Slack channel instead of one shared group.
- **CRM sync** — add an HTTP Request node after `Mark ROUTED` to create the deal in Affinity, HubSpot, or Attio with the score and fit reasons attached, keeping Sheets as the screening log.
- **Deck PDF extraction** — if your form collects a PDF instead of text, add a download + extract-text step before `AI Agent — Thesis Screening` and feed the result in as `deck_text`.
- **Enrichment pass** — insert a web-search or company-data API call between `Mark SCREENING` and the agent to verify traction claims and founder backgrounds before scoring.
- **Weekly pipeline digest** — add a scheduled workflow that reads the `Deals` tab and posts counts by status, sector, and partner to Telegram every Monday.
- **Human override loop** — when a partner overrides a `PASSED` deal, note why in the `Notes` column; recurring override reasons are the signal to adjust the thesis text or thresholds in `CONFIG — Fund Thesis & Routing`.
