---
title: "Webhook Payload Contract Guard — Missing Fields, Type & Format Drift Quarantine"
description: "Check webhook payloads against a contract before downstream steps run: quarantine missing, mistyped or drifted fields, forward only safe payloads."
date: 2026-12-09
category: "automation"
difficulty: "intermediate"
workflow: "/templates/webhook-payload-contract-guard.json"
integrations: ["Webhook", "OpenAI", "Google Sheets", "Telegram", "HTTP Request"]
---

## How it works

Built for the moment a sender quietly changes its webhook payload — a required field disappears, `amount` starts arriving as a string, an ISO 8601 date becomes epoch seconds, or an amount jumps from units to cents — and the next step in your workflow writes junk into Sheets, a CRM, or a Telegram alert before anyone notices. Point the sender at this guard instead of your real workflow: every payload is checked against a contract you define **before** any downstream side effect, safe payloads are forwarded unchanged to your real webhook URL, and breaking payloads are quarantined in Google Sheets and never forwarded.

1. **STEP 1 — Intake + CONFIG** — `Webhook — Payload Intake` (POST, path `webhook-contract-guard`, response mode: last node) receives one payload. `CONFIG — Contract Guard` holds every user-editable value: `source_name`, `downstream_forward_url` (where valid payloads go), `contract_rules_json` (the contract itself), `block_on_extra_fields`, the spreadsheet ID and tab, and the Telegram chat ID.
2. **STEP 2 — Deterministic contract check + log `NEW` → `CHECKING`** — `Code — Validate Payload Contract` checks the payload in plain code, no AI: required fields by dot-path (e.g. `customer.email`), exact types (catches a number arriving as a string), formats (`iso8601` — with a specific flag when the value has drifted to epoch seconds — plus `epoch_seconds`, `email`, and `url`), and numeric `min`/`max` ranges (catches cents-vs-units jumps). Extra top-level fields the contract does not read only produce a warning, so a sender adding a harmless new field does not block you — unless you set `block_on_extra_fields` to `true`. The verdict is `PASS`, `WARN` (warnings only), or `BLOCK` (any blocking issue), with an issue list naming path, expected, and actual for every problem, plus a shape fingerprint (sorted `path:type` pairs, hashed) so a changed payload shape is visible at a glance. `Log Payload — Status NEW` appends the row to the Contract Log tab, then `Update Sheet — Status CHECKING` flips it to `CHECKING`.
3. **STEP 3 — AI explains the drift, never decides alone** — `AI Agent — Explain Drift` (chat model `gpt-4o-mini` via `OpenAI Chat Model — Drift`) classifies severity, explains in plain English whether the drift breaks downstream steps or is harmless, and writes a concrete fix instruction for the sender, returning structured fields through `Structured Output Parser — Drift Verdict`: `severity`, `explanation`, `suggested_fix`, `breaking_change`, and `safe_to_forward`. The system prompt and the gate code both enforce the same hard rule: a deterministic `BLOCK` can never be overridden by the AI. The AI may only make the gate stricter.
4. **STEP 4 — Forward or quarantine** — `Code — Merge AI Verdict & Gate` applies that rule, and `Update Sheet — PASSED / QUARANTINED` writes the AI severity, explanation, suggested fix, and the `PASSED` or `QUARANTINED` status. `IF — Safe To Forward?` sends only safe payloads to `HTTP — Forward Safe Payload`, which POSTs the original payload JSON unchanged to `downstream_forward_url`; `Update Sheet — Status DONE` then flips the row to `DONE`. Blocked payloads go to `Update Sheet — Quarantine Result` instead and are never forwarded — nothing reaches the downstream workflow.
5. **STEP 5 — Telegram verdict** — Both branches merge in `Merge — All Outcomes`, `Code — Build Telegram Summary` builds one message (verdict, fingerprint, every issue, AI explanation, suggested fix, forward result), and `Telegram — Notify Verdict` sends it. Fail loud and quarantine, instead of silently writing bad data downstream.

**Status flow:** `NEW` → `CHECKING` → `PASSED` / `QUARANTINED` → `DONE`

## Set up steps

You'll need:

- n8n (self-hosted or cloud)
- An OpenAI API key — [platform.openai.com](https://platform.openai.com) → API keys
- A Google account for Sheets — create the spreadsheet at [sheets.google.com](https://sheets.google.com); OAuth2 credentials are created inside n8n
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your chat ID from [@userinfobot](https://t.me/userinfobot)
- The downstream webhook URL that should receive only valid payloads (your existing workflow's webhook, a CRM endpoint, etc.)

Then:

1. Import the workflow JSON into n8n.
2. Create a Google Sheet with one tab named **Contract Log** and this exact header row (row 1, one header per cell): `Guard Event ID | Received At | Source | Verdict | Status | Issue Count | Blocking Issues | Warnings | Issues | Extra Fields | Fingerprint | AI Severity | AI Explanation | Suggested Fix | Safe To Forward | Forward Result | Payload JSON`
3. Open `CONFIG — Contract Guard` and replace every placeholder: `source_name` (`PASTE_YOUR_SOURCE_SYSTEM` → a label for the sender), `downstream_forward_url` (`PASTE_YOUR_DOWNSTREAM_WEBHOOK_URL` → your real workflow's webhook URL), `spreadsheet_id` (`PASTE_YOUR_SPREADSHEET_ID` → the ID from your sheet's URL), and `telegram_chat_id` (`PASTE_YOUR_TELEGRAM_CHAT_ID`). Leave `sheet_tab` as `Contract Log` and `block_on_extra_fields` as `false` unless you want unread extra fields to quarantine payloads too.
4. Edit `contract_rules_json` to describe the payload you actually expect. Each rule is a dot-path plus a type, with optional `format` (`iso8601`, `epoch_seconds`, `email`, `url`) and numeric `min`/`max`. The shipped example expects `event_id` (string), `event_type` (string), `created_at` (string, `iso8601`), `customer.email` (string, `email`), `amount` (number, 0–100000), and `currency` (string) — replace it with your sender's real contract, and set the `amount` range tight enough that a cents-vs-units switch trips it.
5. Create the credentials in n8n and select them on the nodes: a Google Sheets OAuth2 credential on `Log Payload — Status NEW`, `Update Sheet — Status CHECKING`, `Update Sheet — PASSED / QUARANTINED`, `Update Sheet — Status DONE`, and `Update Sheet — Quarantine Result` (and pick your spreadsheet in each node's document selector); an OpenAI credential on `OpenAI Chat Model — Drift` (model `gpt-4o-mini` is pre-selected); and a Telegram Bot API credential on `Telegram — Notify Verdict`.
6. Activate the workflow, point your sender at the guard webhook's production URL (instead of the downstream URL), and POST a valid test payload:

   ```json
   {
     "event_id": "evt_1001",
     "event_type": "order.created",
     "created_at": "2026-12-09T10:00:00Z",
     "customer": { "email": "customer@example.com" },
     "amount": 1299,
     "currency": "USD"
   }
   ```

   The Contract Log row should land as `PASS` → `PASSED` → `DONE`, the payload should arrive at your downstream URL unchanged, and Telegram should confirm the forward. Then POST a drifted version — drop `event_id`, send `"created_at": "1765274400"`, and send `"amount": "129900"` as a string — and confirm the row lands as `BLOCK` → `QUARANTINED`, nothing arrives downstream, and the Telegram message lists each issue with the AI's suggested fix.

## Customize it

- **Your real contract** — `contract_rules_json` in `CONFIG — Contract Guard` is the whole contract: add a rule per field your downstream steps actually read, including nested dot-paths (`customer.address.postcode`) and `boolean` / `object` / `array` types. Fields you do not list are treated as extra and only warn.
- **Strict mode for extra fields** — set `block_on_extra_fields` to `true` if an unexpected new field should quarantine the payload (useful for payment or compliance webhooks where any shape change needs a human look first).
- **Tighter semantic ranges** — the `min`/`max` on numeric rules is your cents-vs-units and unit-change tripwire. Set `max` just above your largest legitimate value so a ×100 jump blocks instead of forwarding.
- **Alert only on BLOCK** — put an IF node before `Telegram — Notify Verdict` checking `verdict` so `PASS`/`WARN` payloads stay silent in the sheet and only quarantines ping you; or route `WARN` to a quieter chat.
- **Replay quarantined payloads** — the full payload is stored in the Payload JSON column (truncated at 4,000 characters). Once the sender fixes the drift, re-POST that JSON to the guard webhook to forward it through the normal path — it gets a fresh row and verdict.
- **Multiple senders** — duplicate the workflow per source system, or add a `source` field to the payload and branch on it before `Code — Validate Payload Contract` to load a different `contract_rules_json` per sender. Keep one Contract Log tab so every quarantine is in one place.
- **Respond with the verdict** — the webhook uses response mode "last node", so the sender gets the final Telegram node's output. If your sender needs a machine-readable `PASS`/`BLOCK` response, switch the webhook to a Respond to Webhook node fed from `Code — Merge AI Verdict & Gate` instead.
