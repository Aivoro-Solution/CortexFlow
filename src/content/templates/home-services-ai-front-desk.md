---
title: "Home Services AI Front Desk — Voice Receptionist, Emergency Routing & Field-Service Booking"
description: "24/7 AI front desk for home services: EN/ES call intake, emergency routing, field-service booking, missed-call text-backs and quote follow-ups."
date: 2026-12-16
category: "automation"
difficulty: "advanced"
workflow: "/templates/home-services-ai-front-desk.json"
integrations: ["Webhook", "Retell AI / Vapi", "Twilio", "OpenAI", "Jobber / Housecall Pro / ServiceTitan", "Google Sheets", "Telegram", "HTTP Request"]
---

## How it works

Home-services agencies are actively hiring for exactly this system: a 24/7 AI receptionist for HVAC, plumbing, roofing, restoration and remodeling companies that answers in English and Spanish, captures name, address, problem and urgency, never invents a price, routes emergencies to the on-call tech, books into Jobber, Housecall Pro or ServiceTitan, texts back missed calls within a minute, calls new web leads back within 60 seconds (only with consent), sends the owner a scored summary of every call, and follows up on quotes and maintenance without nagging people who already replied. This template is that front-desk brain as an import-ready n8n workflow. The voice agent itself lives in Retell AI or Vapi (that's where the ~1,000 AI minutes a month are spent); this workflow is everything that happens the moment a call, text, or lead lands — the part that breaks in practice is not the AI voice, it's the fast calendar lookup, logging every conversation, and alerting the owner, so those are built in as first-class steps.

1. **STEP 1 — Path A intake: webhook + CONFIG + log `NEW`** — `Webhook — Front Desk Intake` (POST, path `home-services-front-desk`, response mode: last node) is the single entry point for your voice provider's post-call webhook, Twilio's missed-call and SMS-reply webhooks, and your web-lead form. `CONFIG — Front Desk` holds every editable value: `business_name`, `trades_served`, `service_area`, `oncall_phone`, `field_service_platform` (`jobber` / `housecallpro` / `servicetitan`) with `field_service_api_base_url` and `field_service_api_key`, `voice_provider` with `voice_transfer_url` and `voice_outbound_call_url`, `twilio_account_sid`, `twilio_from_number`, `emergency_keywords` (English + Spanish), `quote_followup_days`, `appointment_reminder_hours`, `maintenance_reminder_months`, `spreadsheet_id`, `sheet_tab`, and `telegram_chat_id`. `Code — Normalize Intake` detects the event type (`call_completed`, `missed_call`, `web_lead`, `sms_reply`) from payload fingerprints, extracts phone, name, address, transcript/message text and the callback-consent flag, pre-flags emergency keywords, and builds a dedupe key (phone + event + 10-minute bucket). `Log Intake — Status NEW` appends the row to Google Sheets **before** any AI or routing runs, so no conversation is ever lost even if a later step fails.
2. **STEP 2 — AI classify, score, draft reply** — `AI Agent — Classify & Score` (chat model `gpt-4o-mini` via `OpenAI Chat Model — Front Desk`) returns a structured verdict through `Structured Output Parser — Front Desk`: `language` (en/es), `intent` (emergency / booking / quote_followup / general), `service_type`, `urgency` (emergency / high / normal / low), `customer_name`, `address`, `problem_summary`, `consent_for_callback`, `is_real_job`, `booked`, `not_booked_reason`, `call_score` (0–100), `owner_summary`, and `reply_text` — an SMS-safe reply in the customer's language. The system prompt hard-codes the buyer's rules: **never invent a price** (price questions get "confirmed after an on-site inspection and quote", in English or Spanish), emergencies include no heat, no water, gas smell, sewage, flooding and your configured keywords, and callback consent is true only when the customer explicitly agreed. `Update Sheet — Status CLASSIFIED` writes the full verdict to the log.
3. **STEP 3 — Emergency escalation + field-service booking** — `IF — Emergency?` fires when the agent's urgency is `emergency` **or** an emergency keyword hit (belt and braces for safety cases). Emergencies go to `HTTP — Emergency Live Transfer`, which POSTs the customer, address, service and problem to your voice provider's transfer/escalation endpoint for the on-call phone in CONFIG, then `Update Sheet — EMERGENCY_ESCALATED`. Booking intent goes to `HTTP — Check Availability` (a fast GET against your field-service API — the fast calendar lookup the whole flow depends on); `IF — Slot Available?` sends available slots to `HTTP — Create Job / Booking`, which creates the job with customer, address, service, urgency and language, then `Update Sheet — Status BOOKED` (storing the appointment time when the platform returns one). No slot means `Update Sheet — NEEDS_REVIEW` — the owner summary in STEP 5 carries the full details for a human to place the booking, never a silent drop. The `/availability` and `/jobs` paths are deliberately generic placeholders: point them at your platform's real endpoints (Jobber, Housecall Pro and ServiceTitan all differ) in those two HTTP nodes.
4. **STEP 4 — Missed-call text-back + consented 60-second call-back** — `IF — Text-Back Needed?` catches missed calls and SMS replies: `HTTP — Twilio SMS Text-Back` sends the agent's `reply_text` from your Twilio number (target: within a minute of the missed call), then `Update Sheet — TEXTBACK_SENT`. The conversation continues naturally — each customer SMS reply re-enters the same webhook and classify path, so details gathered by text ("yes, tomorrow morning works") flow straight into the STEP 3 booking branch. `IF — Web Lead With Consent?` requires **both** a web-lead event and explicit consent: only then does `HTTP — Voice Provider Outbound Callback` trigger your voice agent to call the lead back (target: within 60 seconds), followed by `Update Sheet — CALLBACK_QUEUED`. No consent, no call — ever; those leads land in `NEEDS_REVIEW` for a human follow-up instead.
5. **STEP 5 — Owner summary for every intake** — All five Path A branches merge at `Merge — Path A Outcomes`. `Code — Build Owner Summary` composes one Telegram message — customer, phone, address, service, urgency, outcome, real-job?, booked or the reason why not, booking reference, call score and the agent's owner summary, with an urgent header for emergencies — `Update Sheet — Status DONE` closes the row (the terminal outcome stays visible in the Outcome column), and `Telegram — Owner Summary` delivers it. The owner hears about every call, text and lead, including the ones that didn't book and why.
6. **STEP 6 — Path B: hourly follow-ups + owner digest** — `Schedule Trigger — Hourly Follow-Ups` runs `CONFIG — Follow-Ups`, `Read Front Desk Log — Follow-Up Candidates`, and `Code — Pick Due Follow-Ups & Draft Text`, which selects three kinds of due work: quotes whose `Quote Sent At` is at least `quote_followup_days` old (stop-on-reply: rows with Customer Replied = true, or already booked, are skipped), appointments inside the `appointment_reminder_hours` window, and maintenance due at your `maintenance_reminder_months` marks (default 6 and 12 months after Last Service At). It drafts the message in the customer's language — again, no invented prices — `IF — Follow-Up Due?` routes due rows to `HTTP — Twilio SMS Follow-Up` and `Update Sheet — Follow-Up Sent` (status `QUOTE_FOLLOWUP` or `REMINDER_SENT`, with the sent timestamp so nothing is chased twice). `Telegram — Owner Digest` then reports the running totals — emergencies escalated, bookings, text-backs, call-backs, follow-ups, real jobs and the average call score — whenever follow-ups went out, plus once a day at your `digest_hour` (default 08:00 in your n8n timezone).

**Status flow:** `NEW` → `CLASSIFIED` → (`EMERGENCY_ESCALATED` | `BOOKED` | `TEXTBACK_SENT` | `CALLBACK_QUEUED` | `QUOTE_FOLLOWUP` | `REMINDER_SENT` | `NEEDS_REVIEW`) → `DONE`

Two honest limits: the voice conversation itself (answering, speaking EN/ES, warm transfer audio) happens in Retell/Vapi — this workflow starts at the post-call webhook, so configure your voice agent to collect name/address/problem/urgency and POST the result here. And the dedupe key is logged for audit rather than enforced as a hard block, so if your provider retries webhooks aggressively, add a read-check before `Log Intake — Status NEW` (see Customize it).

## Set up steps

You'll need:

- n8n (self-hosted or cloud) — [n8n.io](https://n8n.io)
- A voice AI provider: Retell AI — [retellai.com](https://www.retellai.com) — or Vapi — [vapi.ai](https://vapi.ai) (agent configured to POST post-call results to a webhook, with transfer and outbound-call endpoints)
- A Twilio account with A2P 10DLC registration approved for SMS — [twilio.com](https://www.twilio.com) (console: [console.twilio.com](https://console.twilio.com))
- A field-service platform with API access: Jobber — [getjobber.com](https://getjobber.com), Housecall Pro — [housecallpro.com](https://www.housecallpro.com), or ServiceTitan — [servicetitan.com](https://www.servicetitan.com)
- An OpenAI API key — [platform.openai.com](https://platform.openai.com) → API keys
- A Google account for Sheets — [sheets.google.com](https://sheets.google.com); OAuth2 credentials are created inside n8n
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your chat ID from [@userinfobot](https://t.me/userinfobot)

Then:

1. Import the workflow JSON into n8n.
2. Create a Google Sheet with one tab named **Front Desk Log** and this exact header row (row 1, one header per cell): `Intake ID | Received At | Event Type | Customer Name | Phone | Address | Language | Intent | Service Type | Urgency | Problem Summary | Consent For Callback | Is Real Job | Booked | Not Booked Reason | Call Score | Owner Summary | Reply Text | Status | Outcome | Dedupe Key | Quote Sent At | Appointment At | Last Service At | Customer Replied | Follow-Up Sent At | Completed At | Raw Payload`
3. Open `CONFIG — Front Desk` and replace every placeholder: `business_name`, `service_area`, `oncall_phone` (the on-call tech's number, E.164 format), `field_service_platform` (`jobber`, `housecallpro`, or `servicetitan`), `field_service_api_base_url` and `field_service_api_key`, `voice_provider` (`retell` or `vapi`), `voice_transfer_url` and `voice_outbound_call_url` (your provider's transfer and outbound-call endpoints), `twilio_account_sid`, `twilio_from_number` (your 10DLC-approved number), `spreadsheet_id`, and `telegram_chat_id`. Review `trades_served`, `emergency_keywords` (add your market's phrasing in both languages), `quote_followup_days` (default `3`), `appointment_reminder_hours` (default `24`) and `maintenance_reminder_months` (default `6,12`). Leave `sheet_tab` as `Front Desk Log`.
4. Open `CONFIG — Follow-Ups` and mirror the same values there: `business_name`, `twilio_account_sid`, `twilio_from_number`, `quote_followup_days`, `appointment_reminder_hours`, `maintenance_reminder_months`, `spreadsheet_id`, `telegram_chat_id`, and set `digest_hour` (default `8`) to when you want the daily digest. Set your n8n instance timezone so the digest hour and reminder windows match your business hours.
5. Adapt the field-service calls to your platform: in `HTTP — Check Availability` replace the `/availability` path and query parameters with your platform's real availability/calendar endpoint, and in `HTTP — Create Job / Booking` replace `/jobs` and the JSON body with its real create-job payload (both already send `Authorization: Bearer <field_service_api_key>` — swap in your platform's auth scheme if it differs, e.g. OAuth tokens or API-key headers). Make sure the availability response exposes `available` / `slot_available` (boolean) or a non-empty `slots` array — `IF — Slot Available?` checks exactly those shapes — and that the create response returns `scheduled_at` / `appointment_at` / `start_time` so the reminder in STEP 6 can fire.
6. Create the credentials in n8n and select them on the nodes: a Google Sheets OAuth2 credential on `Log Intake — Status NEW`, `Update Sheet — Status CLASSIFIED`, `Update Sheet — EMERGENCY_ESCALATED`, `Update Sheet — Status BOOKED`, `Update Sheet — TEXTBACK_SENT`, `Update Sheet — CALLBACK_QUEUED`, `Update Sheet — NEEDS_REVIEW`, `Update Sheet — Status DONE`, `Read Front Desk Log — Follow-Up Candidates` and `Update Sheet — Follow-Up Sent` (pick your spreadsheet in each node's document selector); an OpenAI credential on `OpenAI Chat Model — Front Desk` (model `gpt-4o-mini` is pre-selected); a Telegram Bot API credential on `Telegram — Owner Summary` and `Telegram — Owner Digest`; and an HTTP Basic Auth credential (username = your Twilio Account SID, password = your Twilio Auth Token) on `HTTP — Twilio SMS Text-Back` and `HTTP — Twilio SMS Follow-Up`.
7. Activate the workflow and point your sources at the webhook's production URL: your Retell/Vapi agent's post-call webhook, your Twilio number's missed-call and incoming-SMS webhooks (map them to POST JSON with the call/SMS fields), and your web-lead form (include `consent_for_callback: true/false` from an explicit consent checkbox — never default it to true). Then test each path with POSTs:

   Emergency call (expect `EMERGENCY_ESCALATED` → `DONE`, transfer POST, urgent Telegram):

   ```json
   {
     "event_type": "call_completed",
     "phone": "+1-555-010-2233",
     "name": "Maria Lopez",
     "address": "1200 Peachtree St NE, Atlanta, GA",
     "transcript": "Hola, no tenemos calefaccion y huele a gas en la casa. Es urgente, por favor manden a alguien ya."
   }
   ```

   Missed call (expect `TEXTBACK_SENT` → `DONE` and a Spanish/English SMS from your Twilio number):

   ```json
   {
     "CallStatus": "no-answer",
     "From": "+1-555-010-7788"
   }
   ```

   Web lead with consent (expect `CALLBACK_QUEUED` → `DONE` and an outbound call from your voice agent):

   ```json
   {
     "event_type": "web_lead",
     "phone": "+1-555-010-3344",
     "name": "James Carter",
     "address": "88 Roswell Rd, Atlanta, GA",
     "problem": "AC stopped cooling, house is 85 degrees. How much would a repair cost?",
     "consent_for_callback": true
   }
   ```

   Watch the Front Desk Log row move `NEW` → `CLASSIFIED` → terminal status → `DONE`, confirm the reply never quotes a price for James's cost question (it must say pricing is confirmed after inspection/quote), and repeat the web-lead test with `"consent_for_callback": false` — it must land in `NEEDS_REVIEW` with **no** outbound call. Finally, test STEP 6: set one row's Status to `QUOTE_SENT`, `Quote Sent At` to 4 days ago and `Customer Replied` to `false`, then execute the schedule branch manually — you should get one follow-up SMS, the row stamped `QUOTE_FOLLOWUP`, and the owner digest on Telegram. Set `Customer Replied` to `true` and run it again to confirm the follow-up stops.

## Customize it

- **Quote workflow handoff** — when your team sends a quote (from Jobber/Housecall Pro/ServiceTitan or by email), set that customer's row to Status `QUOTE_SENT` with `Quote Sent At` filled in (manually, or add a small webhook from your platform). STEP 6 then chases it after `quote_followup_days` and stops the moment `Customer Replied` becomes true or the job books. Fill `Last Service At` on completed jobs to arm the 6/12-month maintenance reminders.
- **Your platform's real API** — the generic `/availability` + `/jobs` calls are the one deliberate placeholder. Jobber's GraphQL API, Housecall Pro's REST API and ServiceTitan's APIs each have their own auth and payload shapes; swap the two HTTP nodes' URLs, headers and bodies, and adjust the response field names noted in setup step 5. If your voice agent already books directly inside the platform during the call, delete the availability/create branch and route booking intent straight to `Update Sheet — Status BOOKED` with the platform's job ID.
- **Spanish coverage** — the agent already replies in the customer's language and the emergency keyword list includes Spanish phrasing; extend `emergency_keywords` in `CONFIG — Front Desk` with your market's dialect ("no hay luz", "se rompio la tuberia") and mirror the additions in your voice agent's prompt so spoken emergencies are caught mid-call too.
- **After-hours and overflow rules** — add an IF before `HTTP — Emergency Live Transfer` to page a second on-call number when the first transfer fails (the HTTP nodes continue on error, so check the response in a Code node), or route `high` urgency to a same-day callback queue instead of a live transfer during business hours.
- **Owner summary by email too** — the buyer spec asked for text + email: add a Gmail/SMTP node after `Update Sheet — Status DONE` using `telegram_text` from `Code — Build Owner Summary` as the body, so the scored summary lands in the owner's inbox as well as Telegram. For a weekly rollup, change `Schedule Trigger — Hourly Follow-Ups` to also fire a Monday-morning digest run — the stats in `Telegram — Owner Digest` already include the average call score and booked-vs-not counts.
- **Hard dedupe + CRM sync** — to make the dedupe key a hard block (provider webhook retries), add a Sheets read + Code check between `Code — Normalize Intake` and `Log Intake — Status NEW` that drops intakes whose Dedupe Key already exists. To sync booked jobs into a CRM (HubSpot, GoHighLevel), branch after `Update Sheet — Status BOOKED` with the customer fields from `AI Agent — Classify & Score` and the call score attached.
- **Cost control** — classification runs on `gpt-4o-mini` and costs a fraction of a cent per intake; the real spend is voice minutes in Retell/Vapi. The `Call Score` and `Is Real Job` columns let you spot junk traffic (spam calls burning minutes) in the digest and tighten your voice agent's screening.
