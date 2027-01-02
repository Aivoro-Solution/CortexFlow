---
title: "n8n Catalogue Enquiry Dedup Logger"
description: "n8n catalogue enquiry dedup workflow: log form enquiries to Google Sheets once per phone+product in 7 days, AI-classify, and get one Telegram alert."
date: 2027-01-02
category: "automation"
difficulty: "intermediate"
workflow: "/templates/catalogue-enquiry-dedup-logger.json"
integrations: ["Webhook", "Google Sheets", "OpenAI", "Telegram"]
---

This n8n catalogue enquiry dedup workflow logs each catalogue enquiry form submission to Google Sheets exactly once per phone number + product inside a 7-day window, AI-classifies genuinely new enquiries, and sends you one Telegram notification per new enquiry. It is for catalogue, wholesale and product-listing businesses whose customers submit the same enquiry two or three times — sometimes in different phone formats — and who currently clean up duplicate rows and duplicate notifications by hand. It was built from a real [n8n community thread](https://community.n8n.io/) where a beginner asked how to log catalogue enquiries without duplicates, and the replies converged on this design: normalize the phone and product first, dedupe on a `phone|product` key, check before you append, and never silently drop a repeat from someone still waiting for an answer. If you searched for an n8n catalogue enquiry dedup template, this is that workflow, import-ready. Enquiries that need a priced reply rather than a log entry pair well with our [RFQ to quote automator](/templates/rfq-to-quote-automator/), and event-style enquiries are covered by the [event quote enquiry automator](/templates/event-quote-enquiry-automator/).

## How it works

1. **STEP 1 — Intake + config** — Your catalogue form POSTs JSON to `Webhook — Catalogue Enquiry Intake` (path `catalogue-enquiry`). `CONFIG — Enquiry Logger` holds every editable value: `business_name`, `spreadsheet_id`, `sheet_name`, `dedup_window_days` (default `7`), `default_country_code` (digits only, e.g. `92`), `still_waiting_cooldown_hours` (default `24`), `telegram_chat_id` and `message_tone`.
2. **STEP 2 — Normalize, then key** — `Code — Normalize Phone, Product & Dedupe Key` canonicalizes the phone so `+92 300…`, `0092 300…`, `0300…` and a bare local number all become the same `+92300…` value, lower-cases and trims the product (extra spaces and punctuation removed), and builds `dedupe_key = phone_normalized|product_normalized`. It also stamps an ISO `received_at`, keeps the untouched submission in `raw_payload`, and sets `answered` to `false`. `IF — Valid Enquiry?` sends submissions with no usable phone or product to `Code — Build Invalid Response` — nothing is logged for those.
3. **STEP 3 — Check before append** — `Sheets — Read Enquiries (Lookup)` reads the log with Always Output Data switched on, so even an empty sheet continues the flow. `Code — Decide: New, Duplicate or Still Waiting` looks for the same `dedupe_key` whose `first_seen_at` is inside the dedup window and decides: **NEW** (no match — a different product is a different key, so it is always new; a match older than the window is history, so it logs fresh), **DUPLICATE** (match already `answered`, or a repeat inside the still-waiting cooldown), or **STILL_WAITING** (match inside the window, still unanswered, and the last alert was longer ago than the cooldown).
4. **STEP 4 — New: append first, then AI** — The order is check → append → notify, and logging never depends on the AI. `Sheets — Append Enquiry (NEW)` writes the row with status `NEW` first. Then `AI Agent — Classify Enquiry` (chat model `gpt-4o-mini` via `OpenAI Chat Model — Classify`, output constrained by `Structured Output Parser — Classification`) classifies intent (`price_quote`, `availability`, `bulk_order`, `delivery`, `other`) and urgency, and drafts a short reply suggestion with bracketed placeholders like `[price]` — it never invents a price, stock level or date, and the suggestion is for you to review, never auto-sent to the customer. If the agent errors, `Code — Merge AI Classification (Fallback)` fills deterministic defaults (`unclassified` / `normal`) and the flow continues. `Sheets — Update Enquiry (LOGGED)` writes the classification onto the row and flips it to `LOGGED`, keyed by `enquiry_id`.
5. **STEP 5 — One notification, repeats update in place** — `Telegram — Owner: New Enquiry` fires exactly once per new enquiry, with the customer, product, intent, urgency and the suggested reply. A repeat never creates a row: `Sheets — Update Matched Row (Repeat)` bumps `times_seen` and `last_seen_at` on the existing row, and `IF — Still Waiting?` routes a STILL_WAITING repeat to `Telegram — Owner: Still Waiting` — one capped "still waiting" alert per cooldown period instead of a silent drop — while a plain duplicate ends quietly with `Code — Build Duplicate Response`, a polite "we already have your enquiry" webhook reply.

**Status flow:** `NEW` (appended, classification pending) → `LOGGED` (classified, owner notified). Repeats set `DUPLICATE_SUPPRESSED` or `STILL_WAITING` on the matched row. When you reply to a customer, set `answered` to `true` (and status `ANSWERED` if you like) — `answered` is the column the dedup decision trusts, so an answered enquiry repeated inside the window stays suppressed, while an unanswered one earns the still-waiting alert.

## Set up steps

You'll need:

- An n8n instance (self-hosted or cloud) — [n8n.io](https://n8n.io) — and a catalogue/enquiry form that can POST JSON to a webhook URL (most form builders, or your own form endpoint forwarding the submission).
- A Google account for Sheets — create the spreadsheet at [sheets.new](https://sheets.new); the OAuth2 credential itself is created inside n8n.
- An OpenAI API key — [platform.openai.com/api-keys](https://platform.openai.com/api-keys).
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your chat ID from [@userinfobot](https://t.me/userinfobot) (or add the bot to a group and use the group's chat ID).

Then:

1. Import the workflow JSON into n8n. It is a single branch: webhook intake at the left, decision in the middle, new-enquiry path on top, repeat path below.
2. Create a Google Sheet with one tab named `Enquiries` (or your own name — set `sheet_name` to match in `CONFIG — Enquiry Logger`), header row exactly: `enquiry_id | received_at | name | phone_raw | phone_normalized | product_raw | product_normalized | dedupe_key | city | message | source | status | answered | intent | urgency | reply_suggestion | times_seen | first_seen_at | last_seen_at | last_alert_at | raw_payload | updated_at`. Select the `phone_raw` and `phone_normalized` columns and set **Format → Number → Plain Text** before the first row lands, so Sheets never eats the leading `+` or turns a long number into scientific notation.
3. Fill in `CONFIG — Enquiry Logger`: `business_name`, `spreadsheet_id` (the long string between `/d/` and `/edit` in your sheet's URL), `sheet_name`, `dedup_window_days` (`7` is the classic catalogue window), `default_country_code` (digits only, no `+` — the country most of your customers are in, used to expand local numbers like `0300…`), `still_waiting_cooldown_hours` (`24` caps still-waiting alerts at one per day), `telegram_chat_id`, and `message_tone`.
4. Create the credentials in n8n and select them on the nodes: a Google Sheets OAuth2 credential on `Sheets — Read Enquiries (Lookup)`, `Sheets — Append Enquiry (NEW)`, `Sheets — Update Enquiry (LOGGED)` and `Sheets — Update Matched Row (Repeat)`; an OpenAI credential on `OpenAI Chat Model — Classify` (model `gpt-4o-mini` is pre-selected); a Telegram Bot API credential on `Telegram — Owner: New Enquiry` and `Telegram — Owner: Still Waiting`.
5. Point your form at the production URL of `Webhook — Catalogue Enquiry Intake` and map its fields to JSON keys `name`, `phone`, `product`, `city`, `message` and `source`. Make `product` a dropdown or prefill it from the catalogue page the customer clicked (for example `?product=Blue%20Widget` into a hidden field) — a fixed product list is the single best dedup upgrade, because free-text spellings like "blue widget" vs "Blue Widget 500g" normalize differently. Activate the workflow.
6. Test all four paths with your own number: (a) submit once — one row lands as `NEW`, flips to `LOGGED` with intent/urgency filled, and Telegram pings you once; (b) submit the same enquiry again in a different phone format (e.g. `0300…` after `+92 300…`) — no new row, no Telegram, `times_seen` becomes `2`; (c) set that row's `last_alert_at` to yesterday and submit again while `answered` is still `false` — you get one "still waiting" Telegram and still no new row; (d) submit a different product from the same phone — that is a genuinely new enquiry and logs + notifies normally.
7. Day to day, work from the sheet: when you reply to a customer, set `answered` to `true` on their row. Never edit `dedupe_key`, `phone_normalized` or `enquiry_id` by hand — they are the workflow's memory, and every update keys on `enquiry_id`, so row order does not matter but those values do.

## Customize it

- **Dedup window and alert cap** — `dedup_window_days` controls how long a repeat counts as the same enquiry (`3` for fast-moving stock, `14`–`30` for slow B2B catalogues); `still_waiting_cooldown_hours` caps the still-waiting alert (`4` if you want same-day chasing surfaced sooner, `48` for a quieter inbox).
- **Another country** — change `default_country_code` to your customers' country (digits only). Numbers already sent with `+` or `00` are kept as-is, so international enquiries still normalize correctly; only bare local numbers get the default code.
- **WhatsApp follow-up** — the normalized phone is already in international format, so you can add a WhatsApp Business Platform (API) send after `Telegram — Owner: New Enquiry` — but note the regular WhatsApp app has no API; automated sending needs the Business Platform or a provider. Our [WhatsApp business chatbot template](/templates/whatsapp-business-chatbot/) shows the API-side pattern.
- **Email instead of Telegram** — swap the two Telegram nodes for Gmail nodes and keep `owner_message` as the body; the decision logic upstream does not change.
- **Stricter product matching** — if customers type product variants the dropdown cannot prevent, add an alias map in `Code — Normalize Phone, Product & Dedupe Key` (for example mapping `blue widget 500g` → `blue widget`) before the key is built, or dedupe on phone + SKU by sending a `sku` field and using it as the product value.
- **Skip the AI** — delete `AI Agent — Classify Enquiry` and connect `Sheets — Append Enquiry (NEW)` straight to `Code — Merge AI Classification (Fallback)`; the fallback defaults (`unclassified` / `normal`) keep logging and notifications working with no OpenAI key at all.

## FAQ

### My customers write phone numbers in different formats. Will dedup still catch them?

Yes — that is the first thing the workflow fixes. `Code — Normalize Phone, Product & Dedupe Key` strips spaces and dashes, converts `0092…` and local `0300…` forms using your `default_country_code`, and stores one canonical `+92…` value in `phone_normalized`. The dedupe key uses that canonical value, so format changes never create a second row.

### What if the same customer asks about two different products?

That is treated as two genuine enquiries, by design. The dedupe key is `phone|product`, so a different product produces a different key, logs a new row and sends a new notification. Only the same phone asking about the same normalized product inside the dedup window counts as a repeat.

### Why did I get a "still waiting" alert instead of silence?

Because a repeat from someone you have not answered yet is a signal, not spam. If the matched row still has `answered` set to `false` and the last alert was longer ago than `still_waiting_cooldown_hours`, the workflow updates the existing row and pings you once. Set `answered` to `true` after replying and repeats go quiet.

### Why does the guide insist on Plain Text for the phone columns?

Google Sheets loves reformatting phone-like values: a leading `+` can be dropped, leading zeros stripped, and long numbers converted to scientific notation. Any of those corrupts `phone_normalized` and quietly breaks future dedup matches. Setting `phone_raw` and `phone_normalized` to Format → Number → Plain Text before the first row lands prevents all three.

### Can it reply to the customer on WhatsApp automatically?

Not through the regular WhatsApp app — it has no API for automation. The workflow deliberately only drafts a `reply_suggestion` for you to review and send yourself. Automated WhatsApp sending is possible with the WhatsApp Business Platform (API) or a provider, using the already-normalized phone number, but that is a separate setup with its own approval rules.

### The product names come from free text. How do I stop spelling variants splitting enquiries?

Normalization already lower-cases, trims and removes punctuation, but "blue widget" and "blue widget 500g" still differ. The robust fix is at the form: make product a dropdown, or prefill a hidden product/SKU field from the catalogue page the customer clicked. Fixed values dedupe perfectly; free text always eventually produces a variant.
