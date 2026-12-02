---
title: "Stateful Booking Bot — Slot Lock, Conflict Recovery & CRM Dedup"
description: "Telegram booking bot that saves chat state before locking a slot, offers alternatives on conflict, and syncs contacts to your CRM without duplicates."
date: 2026-12-02
category: "automation"
difficulty: "intermediate"
workflow: "/templates/stateful-booking-bot-crm-sync.json"
integrations: ["Telegram", "OpenAI", "Google Sheets"]
---

## How it works

A stateful booking bot for Telegram that treats a booking conversation as a resumable flow, not a one-shot form. Built for the exact requirements in this [n8n forum hiring post](https://community.n8n.io/t/looking-for-an-automation-engineer-n8n-booking-bot-stateful-crm-sync-workflow/332530) (Dec 1, 2026) — a Telegram/webhook booking and lead-intake flow needing database-level slot locking so double bookings are caught instantly without cancelled slots blocking availability, multi-step chat state continuity so a conflict prompts open alternative slots instead of forcing a restart, and CRM sync without duplicate records on repeat submissions (the buyer matches HubSpot contacts by email because their setup has no reliable native upsert, with state kept in Postgres). This template ships the same architecture in import-ready form: Google Sheets is the ledger, session store, and CRM, and the Customize section shows the Postgres and HubSpot upgrades.

1. **STEP 1 — Telegram trigger + CONFIG + intake log** — every incoming Telegram message fires the workflow, passes through `CONFIG — Booking` (business name, spreadsheet ID, admin chat ID, timezone, slot length, capacity per slot, tab names), and is logged to the Bookings tab with status `RECEIVED`.
2. **STEP 2 — Session lookup + AI parse + state merge** — `Read Sessions` loads the Sessions tab and `Code — Lookup Session` finds the sender's chat ID. The AI Agent then parses the message into intent (`book` / `pick_alternative` / `cancel` / `other`), service, date, time, name, and email through a Structured Output Parser. `Code — Merge Session State` merges that parse with any saved session: if the session is waiting at step `AWAITING_SLOT_CHOICE`, the reply is treated as an alternative-slot pick — the saved service, name, and email are kept and only the newly chosen date/time is applied, so the customer resumes the same booking instead of restarting.
3. **STEP 3 — Save state BEFORE the slot lock** — when the details are complete, `Save Session — STATE_SAVED` writes the merged state to the Sessions tab *before* any slot check runs. This save-before-lock ordering is the state-continuity core: whatever happens next, the conversation can resume. If the date, time, or email is missing, the session is saved with status `AWAITING_DETAILS` and Telegram asks for just the missing detail. A `cancel` intent instead finds the customer's upcoming CONFIRMED booking by chat ID (email as fallback) and marks it `CANCELLED` — which frees the slot, because the lock check ignores cancelled rows.
4. **STEP 4 — Slot lock: conflict check** — `Read Bookings Ledger` loads the Bookings tab and `Code — Slot Lock Check` counts overlapping CONFIRMED bookings for the same service and date whose time window (`slot_minutes` long) overlaps the requested one. Rows with status `CANCELLED` are excluded, so a cancelled slot never blocks availability, and the slot stays free while the overlap count is below `capacity_per_slot`.
5. **STEP 5 — Confirm + CRM dedup, or offer alternatives** — if the slot is free, the booking is appended with status `CONFIRMED`, then `Code — CRM Dedup Check` matches the customer in the CRM tab by normalized email: an existing contact is updated (name, phone, last booking, bookings count + 1) and a new one is appended only when no match exists — repeat submissions never create duplicates. The booking's CRM Action flips to `CRM_SYNCED`, the customer gets a Telegram confirmation, and the session is cleared. If the slot is taken or full, the bot computes the next 3 open slots, prompts the customer with them on Telegram, and leaves the session at `AWAITING_SLOT_CHOICE` with status `CONFLICT_PROMPTED` so their next message continues mid-flow.
6. **STEP 6 — Admin digest** — every outcome branch (confirmed, conflict prompted, awaiting details, cancelled) merges into one summary that `Telegram — Admin Digest` sends to your admin chat ID, including the CRM action taken.

**Status flow:** `RECEIVED` → `STATE_SAVED` → `CONFIRMED` (with `CRM_SYNCED` recorded on the booking) / `CONFLICT_PROMPTED` / `AWAITING_DETAILS` / `CANCELLED`

## Set up steps

You'll need:

- n8n (self-hosted or cloud)
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your admin chat ID from [@userinfobot](https://t.me/userinfobot)
- An OpenAI API key — [platform.openai.com](https://platform.openai.com) → API keys
- A Google account for Sheets (OAuth2 credential created in n8n)

Then:

1. Import the workflow JSON into n8n.
2. Create a Google Sheet with three tabs and these exact header rows (row 1, one header per cell):
   - **Sessions:** `Chat ID | Step | Name | Email | Service | Slot Date | Slot Time | Status | Updated`
   - **Bookings:** `Booking ID | Chat ID | Name | Email | Service | Slot Date | Slot Time | Status | CRM Action`
   - **CRM:** `Email | Name | Phone | Last Booking | Bookings Count | Status`
3. Open `CONFIG — Booking` and replace the placeholders: `business_name` (your business name), `spreadsheet_id` (the ID from your sheet's URL), and `admin_chat_id` (your Telegram chat ID from @userinfobot). Set `timezone` to your local timezone, `slot_minutes` to your appointment length, and `capacity_per_slot` to how many bookings one slot can hold (1 for one-to-one appointments). Leave the three tab names as `Sessions`, `Bookings`, and `CRM` unless you renamed the tabs.
4. Create the credentials in n8n and select them on the nodes: a Telegram Bot API credential (your BotFather token) on `Telegram Trigger` and every Telegram send node; a Google Sheets OAuth2 credential on every Google Sheets node (the `Log Intake — RECEIVED`, `Read Sessions`, `Save Session — …`, `Read Bookings …`, `Read CRM`, and CRM update/append nodes); and an OpenAI credential on `OpenAI Chat Model — Booking Parse` (model `gpt-4o-mini` is pre-selected).
5. Activate the workflow, then message your bot something like "Book a haircut tomorrow 3pm, my email is name@example.com" and watch the Sessions row flip `STATE_SAVED` → `CONFIRMED`, a Bookings row appear as `CONFIRMED` with CRM Action `CRM_SYNCED (created)`, and a CRM contact get created. Book the same slot again from a second chat to see the conflict prompt with 3 alternatives, then reply with one of the offered times to watch the booking resume and confirm. Reply `CANCEL` to free the slot, then book it again to confirm cancelled slots don't block.

## Customize it

- **Postgres slot lock (production upgrade)** — Sheets is a fine ledger to start, but for true database-level locking swap the Bookings tab for a Postgres table and let the database reject overlaps atomically with an exclusion constraint. The cancelled-slot pattern is a partial constraint: cancelled rows are excluded from the constraint, so they never block availability — the same rule `Code — Slot Lock Check` applies today.

  ```sql
  CREATE EXTENSION IF NOT EXISTS btree_gist;
  ALTER TABLE bookings ADD CONSTRAINT no_double_booking
    EXCLUDE USING gist (
      service WITH =,
      tstzrange(slot_start, slot_end) WITH &&
    ) WHERE (status <> 'CANCELLED');
  ```

  Insert with `status = 'CONFIRMED'` inside a transaction; a constraint violation means the slot was just taken, so catch it and run the same alternatives prompt. Keep the Sessions table in Postgres too (keyed by chat ID) for durable state across restarts.
- **HubSpot CRM upsert by email** — replace the `Read CRM` → `Code — CRM Dedup Check` → update/append branch with HubSpot HTTP Request nodes matched by email: `GET /crm/v3/objects/contacts/search` filtered on `email`, then `PATCH /crm/v3/objects/contacts/{id}` when found or `POST /crm/v3/objects/contacts` when not. The match-by-email logic is identical to the Sheets version; only the transport changes.
- **Slot length and capacity** — `slot_minutes` and `capacity_per_slot` in `CONFIG — Booking` drive both the overlap window and how many bookings a slot holds. Set capacity above 1 for group sessions (classes, tours); the alternatives generator steps forward by `slot_minutes` and rolls to the next morning, which you can tune in `Code — Slot Lock Check`.
- **Second resource dimension (staff / room)** — add a `Resource` column to the Bookings and Sessions tabs, have the AI parser extract it, and extend the overlap check in `Code — Slot Lock Check` to count only bookings on the same resource. In Postgres this is one more `resource WITH =` term in the exclusion constraint.
- **Webhook intake** — swap `Telegram Trigger` for a Webhook node to accept bookings from a website form or another chat channel; keep `Code — Lookup Session` keyed on whatever stable user ID the channel provides, and set the webhook's response mode to respond with the last node unless you add a Respond to Webhook node.
