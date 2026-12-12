---
title: "OpenAI Model Shutdown Auditor — Scan Workflows for Retiring Models Before They 404"
description: "Weekly scan of every n8n workflow for OpenAI models shutting down Jan–Feb 2027 (gpt-4o, whisper-1, tts-1) plus Meta Graph v21.0, logged to Sheets."
date: 2026-12-12
category: "automation"
difficulty: "intermediate"
workflow: "/templates/openai-model-shutdown-auditor.json"
integrations: ["Schedule", "HTTP Request", "OpenAI", "Google Sheets", "Telegram"]
---

## How it works

Built for the Jan–Feb 2027 OpenAI shutdown wave: `tts-1`/`tts-1-hd`/`gpt-4o-mini-tts` retire **2027-01-06**, `gpt-4o`/`gpt-4o-mini`/`gpt-4.1`/`gpt-4.1-mini` on **2027-01-14**, the realtime/audio family (`gpt-realtime`, `gpt-audio`, `gpt-4o-realtime`, `gpt-4o-audio`, incl. mini/dated) on **2027-01-20**, and `whisper-1`/`gpt-4o-transcribe`/`gpt-4o-mini-transcribe` on **2027-02-26** — dated snapshots included. Meta Graph API `v21.0` is removed **2027-01-21**, which hits WhatsApp HTTP nodes calling `graph.facebook.com/v21.0`. Until each date everything runs green; after it, the node returns `model_not_found` 404. This template scans **every workflow on your instance** weekly so you find the literals before they break, instead of grepping workflows by hand. Background reading: [Fix n8n: OpenAI models retire Jan–Feb 2027](https://cortexflow.tech/blog/fix-n8n-openai-models-retire-jan-feb-2027/).

1. **STEP 1 — Schedule + CONFIG** — `Schedule — Weekly Audit` runs Mondays 09:00. `CONFIG — Shutdown Auditor` holds every user-editable value: `n8n_base_url`, `warn_days_before_shutdown` (default `60`), the spreadsheet ID and tab, and the Telegram chat ID. No keys live in the workflow — credentials are selected on the nodes.
2. **STEP 2 — List + scan every workflow** — `HTTP — List Workflows` calls `GET {n8n_base_url}/api/v1/workflows?limit=250` with your n8n API key (Header Auth credential). `Code — Scan For Retiring Models` then checks every node's parameters deterministically, no AI: retiring model IDs are matched boundary-safe and longest-first, so dated snapshots (`gpt-4o-2024-08-06`, `gpt-4o-mini-transcribe-2025-12-15`) and `-preview` variants are caught, while the replacements are never flagged — `gpt-realtime-2.1` does not match `gpt-realtime`, and `gpt-6-luna`, `gpt-audio-1.5`, `gpt-transcribe` are ignored. It also flags `graph.facebook.com/v21.0`, and — the blind spot a text scan cannot resolve — model fields set by expression (`={{ $vars.model }}`) and Set-node values that look like model names are reported as `NEEDS_MANUAL_CHECK` instead of being silently missed. Each finding carries workflow name/ID, node name, retiring model, shutdown date, days left, replacement, and severity: `CRITICAL` ≤14 days, `HIGH` ≤45, else `WATCH`.
3. **STEP 3 — Log to Sheets** — `Log Findings — Status NEW` appends one row per finding to the Shutdown Audit Log tab, then `Update Sheet — Status PROCESSING` flips each row to `PROCESSING`. If the scan finds nothing, a single `CLEAR` row is logged instead — a silent week is still proof the scan ran.
4. **STEP 4 — AI migration action** — `IF — Findings Found?` sends findings to `AI Agent — Migration Action` (chat model `gpt-6-luna` via `OpenAI Chat Model — Migration` — deliberately **not** a retiring model, since shipping this auditor on `gpt-4o-mini` would make it flag itself). Per finding it writes, through `Structured Output Parser — Migration`, a concrete `migration_action` (exact replacement, where to change it, and centralizing the model ID in a `$vars` variable or CONFIG Set node so the next retirement is a one-line change), `test_notes` (the smallest test that proves the swap — e.g. re-test tool-calling and structured output when moving `gpt-4o-mini` → `gpt-6-luna`; check the endpoint/form field on whisper HTTP nodes), and an `effort` estimate. `NEEDS_MANUAL_CHECK` rows get resolve-the-expression instructions instead of a swap.
5. **STEP 5 — Done + Telegram** — `Code — Attach Migration Action` merges the AI output back onto the finding and `Update Sheet — Status DONE` writes it to the row (the clear path uses `Update Sheet — Status CLEAR`). Both branches merge in `Merge — All Outcomes`, `Code — Build Telegram Summary` builds one message (counts by severity, soonest shutdown, top 10 findings), and `Telegram — Notify Audit Summary` sends it.

**Status flow:** `NEW` → `PROCESSING` → `DONE` (or `CLEAR` when nothing was found)

## Set up steps

You'll need:

- n8n (self-hosted or cloud) — [n8n.io](https://n8n.io); you also need an n8n API key from your instance: **Settings → n8n API → Create an API key**
- An OpenAI API key — [platform.openai.com](https://platform.openai.com) → API keys
- A Google account for Sheets — create the spreadsheet at [sheets.google.com](https://sheets.google.com); OAuth2 credentials are created inside n8n
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your chat ID from [@userinfobot](https://t.me/userinfobot)

Then:

1. Import the workflow JSON into n8n.
2. Create a Google Sheet with one tab named **Shutdown Audit Log** and this exact header row (row 1, one header per cell): `Finding ID | Run ID | Scanned At | Workflow Name | Workflow ID | Node Name | Retiring Model | Shutdown Date | Days Left | Replacement | Severity | Status | Migration Action | Test Notes`
3. Open `CONFIG — Shutdown Auditor` and replace every placeholder: `n8n_base_url` (`PASTE_YOUR_N8N_BASE_URL` → your instance URL with no trailing slash, e.g. `https://your-instance.example.com`), `spreadsheet_id` (`PASTE_YOUR_SPREADSHEET_ID` → the ID from your sheet's URL), and `telegram_chat_id` (`PASTE_YOUR_TELEGRAM_CHAT_ID`). Leave `sheet_tab` as `Shutdown Audit Log`; adjust `warn_days_before_shutdown` if you want a different warning window recorded on each run.
4. Create the credentials in n8n and select them on the nodes: a **Header Auth** credential on `HTTP — List Workflows` with header name `X-N8N-API-KEY` and your n8n API key as the value; a Google Sheets OAuth2 credential on `Log Findings — Status NEW`, `Update Sheet — Status PROCESSING`, `Update Sheet — Status DONE`, and `Update Sheet — Status CLEAR` (and pick your spreadsheet in each node's document selector); an OpenAI credential on `OpenAI Chat Model — Migration` (model `gpt-6-luna` is pre-selected — if your n8n version's model dropdown does not list it yet, switch the model field to expression/ID mode and type `gpt-6-luna`; do **not** fall back to `gpt-4o`, `gpt-4o-mini`, or `gpt-4.1`, they retire 2027-01-14); and a Telegram Bot API credential on `Telegram — Notify Audit Summary`.
5. Run it once manually (**Execute Workflow**) and check the result: one Shutdown Audit Log row per finding landing as `NEW` → `PROCESSING` → `DONE` with a migration action, or a single `CLEAR` row — plus the Telegram summary with counts by severity and the soonest shutdown. Sanity-check one known workflow: if you know a workflow uses `gpt-4o-mini`, it must appear; a workflow already on `gpt-6-luna` or `gpt-realtime-2.1` must not.
6. Activate the workflow so the weekly schedule runs. Work the sheet top-down (soonest shutdown first), re-running weekly until every finding is gone — and keep it running until after 2027-02-26, the last (whisper) shutdown.

Before acting on any row, re-check the dates on OpenAI's deprecations page — shutdown schedules can move, and this template's table is a snapshot. Note that **Azure OpenAI runs a separate retirement schedule**: if your nodes point at an Azure endpoint, verify those deployment dates with Azure, not this table.

## Customize it

- **More than 250 workflows** — `HTTP — List Workflows` requests `limit=250`, the API maximum per page. If your instance has more, add a second HTTP node with the `cursor` from the first response's `nextCursor` and merge before `Code — Scan For Retiring Models`.
- **Daily instead of weekly** — change the cron expression in `Schedule — Weekly Audit` (e.g. `0 9 * * *`) as a shutdown date approaches, or lower `warn_days_before_shutdown` in `CONFIG — Shutdown Auditor` to focus the recorded warning window.
- **Pin vs. centralize** — the migration actions push centralizing model IDs in `$vars` (n8n Variables) or one CONFIG Set node per workflow. If you prefer pinning a dated snapshot instead, note the dated snapshots retire on the same dates — pinning only helps if you pin to a model that is not on the table.
- **Expression/Set-node blind spots** — `NEEDS_MANUAL_CHECK` rows mean the model ID is decided at runtime (`$vars`, environment, an upstream Set node, a database row). Resolve the actual value once, compare it against the shutdown table in `Code — Scan For Retiring Models`, and if it is safe, delete that row from the sheet; the scan will keep re-reporting it until the value becomes a literal it can verify.
- **Add future retirements** — the `RETIRING` table at the top of `Code — Scan For Retiring Models` is the whole rulebook: add `[model id, shutdown date, replacement]` rows (longest IDs first) and add the replacement to the `REPLACEMENTS` list so it is never flagged.
- **Alert only when it matters** — put an IF node before `Telegram — Notify Audit Summary` checking the summary text (e.g. contains `CRITICAL`) if you want quiet weeks to stay silent; the `CLEAR` sheet row still proves the scan ran.
- **Multiple instances** — duplicate the workflow per n8n instance with its own `n8n_base_url` and API key, writing to the same Shutdown Audit Log tab; the Workflow ID column keeps instances apart if you add the instance name to `run_id` in the scan code.
