---
title: "Accounting Bank Reconciliation & Missing-Document Chaser"
description: "Match bank lines to invoices with deterministic scoring, let AI draft missing-document emails, and send only after human approval — logged in Sheets."
date: 2026-12-08
category: "automation"
difficulty: "intermediate"
workflow: "/templates/accounting-bank-reconciliation-doc-chaser.json"
integrations: ["OpenAI", "Google Sheets", "Gmail", "Telegram"]
---

## How it works

Built for accounting firms that reconcile each client's bank statement against their invoices every month by hand: spotting payments with no matching invoice, then emailing the client to chase the missing document. This template automates the checking and the drafting, but keeps a human in charge of sending — no chase email ever leaves without an explicit approval.

1. **STEP 1 — Intake + CONFIG** — `Webhook — Bank Statement Intake` (POST, response mode: last node) receives one client's bank statement lines plus their invoices, either as JSON arrays (`bank_lines` + `invoices`) or as CSV text (`bank_csv` + `invoices_csv`). `CONFIG — Reconciliation` holds every user-editable value: spreadsheet ID, firm name, sender name, currency, lookback days, date-window days, the high/medium match-score thresholds, the approval column and value, the sheet tab names, and the Telegram chat ID.
2. **STEP 2 — Normalize + log `NEW` → `MATCHING`** — `Code — Normalize Bank Lines & Invoices` parses the payload (arrays or CSV), strips currency symbols and commas from amounts, converts dates to ISO format, and upper-cases references so `inv-1042` and `INV 1042` compare equal. `Log Bank Lines — Status NEW` appends one row per bank line to the Reconciliation tab, then `Update Sheet — Status MATCHING` flips each row to `MATCHING`.
3. **STEP 3 — Deterministic pre-match (no AI)** — `Code — Deterministic Pre-Match` scores every bank line against every invoice in plain code: exact amount + reference match scores 100 (`MATCHED`), amount match inside the date window scores 75, amount-only scores 60 (both `UNCERTAIN`), and no candidate above the medium threshold is `MISSING_DOC`. Ties at the top score and invoices outside the lookback window are recorded as risk flags. `IF — Needs AI Review?` sends only `UNCERTAIN` and `MISSING_DOC` lines to the AI; matched lines go straight to `Update Sheet — Status MATCHED`. Because scoring is deterministic, the AI can never invent or alter an amount.
4. **STEP 4 — AI explain + draft** — `AI Agent — Explain Match & Draft Chase Email` (chat model `gpt-4o-mini` via `OpenAI Chat Model — Reconciliation`) explains the deterministic result and drafts the missing-document request, returning structured fields through `Structured Output Parser — Match & Draft`: `match_score`, `match_reason`, `risk_flags`, `email_subject`, `email_body`, and `needs_human_review`. The system prompt forbids inventing amounts, dates, references, or invoice numbers, and keeps the AI score within 10 points of the deterministic score.
5. **STEP 5 — Human approval gate** — `Code — Merge AI Draft & Approval Gate` zips each draft back onto its bank line and applies the gate: the line becomes `APPROVED` only when its `approval_status` equals the configured approval value (`APPROVED`), otherwise it stays `AWAITING_APPROVAL`. `Update Sheet — Draft Saved` writes the score, reason, risk flags, and full email draft into the Reconciliation tab for review. `IF — Approved to Email?` lets only approved lines reach `Gmail — Send Missing-Document Email`; everything else waits in the sheet and nothing is sent.
6. **STEP 6 — Email log + Telegram digest** — Sent emails are appended to the Email Log tab by `Log Email — Status EMAILED`, the Reconciliation row flips to `DONE` via `Update Sheet — Status DONE`, and all three outcome branches (matched, awaiting approval, emailed) merge in `Merge — All Outcomes`. `Code — Build Accountant Digest` counts matched / uncertain / missing-document / emailed / awaiting-approval lines, and `Telegram — Notify Accountant` sends that digest to the accountant.

**Status flow:** `NEW` → `MATCHING` → `MATCHED` / `UNCERTAIN` / `MISSING_DOC` → `AWAITING_APPROVAL` → `APPROVED` → `EMAILED` → `DONE`

## Set up steps

You'll need:

- n8n (self-hosted or cloud)
- An OpenAI API key — [platform.openai.com](https://platform.openai.com) → API keys
- A Google account for Sheets and Gmail — create the spreadsheet at [sheets.google.com](https://sheets.google.com); OAuth2 credentials are created inside n8n
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your chat ID from [@userinfobot](https://t.me/userinfobot)

Then:

1. Import the workflow JSON into n8n.
2. Create a Google Sheet with two tabs and these exact header rows (row 1, one header per cell):
   - **Reconciliation:** `Line ID | Client Name | Client Email | Bank Date | Bank Amount | Bank Reference | Bank Description | Matched Invoice ID | Deterministic Status | Match Score | Match Reason | Risk Flags | Email Subject | Email Body | Needs Human Review | Approval Status | Status`
   - **Email Log:** `Line ID | Client Email | Email Subject | Sent At | Status`
3. Open `CONFIG — Reconciliation` and replace every placeholder: `spreadsheet_id` (`PASTE_YOUR_SPREADSHEET_ID` → the ID from your sheet's URL), `firm_name`, `sender_name`, and `telegram_chat_id` (`PASTE_YOUR_TELEGRAM_CHAT_ID`). Set `currency` to your billing currency, `lookback_days` to how far back an invoice may sit from the bank line (default 45), `date_window_days` to the amount-match date tolerance (default 7), and `high_match_threshold` / `medium_match_threshold` if you want stricter or looser matching (defaults 90 / 60). Leave `approval_column` as `Approval Status` and `approval_value` as `APPROVED` unless you rename them in the sheet too.
4. Create the credentials in n8n and select them on the nodes: a Google Sheets OAuth2 credential on `Log Bank Lines — Status NEW`, `Update Sheet — Status MATCHING`, `Update Sheet — Status MATCHED`, `Update Sheet — Draft Saved`, `Log Email — Status EMAILED`, and `Update Sheet — Status DONE` (and pick your spreadsheet in each node's document selector); a Gmail OAuth2 credential on `Gmail — Send Missing-Document Email`; an OpenAI credential on `OpenAI Chat Model — Reconciliation` (model `gpt-4o-mini` is pre-selected); and a Telegram Bot API credential on `Telegram — Notify Accountant`.
5. Activate the workflow and POST a test payload to the webhook's production URL:

   ```json
   {
     "client_name": "Acme Studio",
     "client_email": "client@example.com",
     "bank_lines": [
       { "date": "2026-12-01", "amount": 1200, "reference": "INV-1042", "description": "Payment INV-1042" },
       { "date": "2026-12-03", "amount": 480, "reference": "", "description": "Card payment" },
       { "date": "2026-12-05", "amount": 999, "reference": "UNKNOWN", "description": "Bank transfer" }
     ],
     "invoices": [
       { "invoice_id": "INV-1042", "amount": 1200, "date": "2026-11-28", "reference": "INV-1042" },
       { "invoice_id": "INV-1043", "amount": 480, "date": "2026-12-02", "reference": "INV-1043" }
     ]
   }
   ```

   CSV works too: send `bank_csv` and `invoices_csv` strings with header rows (`date,amount,reference,description` and `invoice_id,amount,date,reference`) instead of the arrays. Watch the Reconciliation tab: the first line lands as `MATCHED`, the second as `UNCERTAIN`, the third as `MISSING_DOC` — the last two get AI drafts saved with status `AWAITING_APPROVAL`, and no email is sent.
6. Review each draft in the Reconciliation tab (Email Subject / Email Body columns). To approve, set that row's **Approval Status** to `APPROVED`, then re-submit the approved line(s) to the webhook with `"approval_status": "APPROVED"` on the line (exporting the approved rows from the sheet works). Only then does `Gmail — Send Missing-Document Email` fire, the Email Log tab gets an `EMAILED` row, and the Reconciliation row flips to `DONE`. The Telegram digest after every run tells you how many lines are still awaiting approval.

## Customize it

- **Stricter or looser matching** — raise `medium_match_threshold` in `CONFIG — Reconciliation` so amount-only matches fall to `MISSING_DOC` instead of `UNCERTAIN`, or widen `date_window_days` if clients habitually pay late. The scoring ladder itself (100 / 75 / 60 / 50) lives in `Code — Deterministic Pre-Match` if you want extra rules, such as partial-payment detection.
- **Pull invoices automatically** — replace the `invoices` array in the payload with a fetch from your accounting tool: add an HTTP Request node before `Code — Normalize Bank Lines & Invoices` that lists open invoices from QuickBooks, Xero, or Stripe, and map them to `invoice_id`, `amount`, `date`, and `reference`.
- **Read approvals straight from the sheet** — instead of re-submitting approved lines, add a Google Sheets read of the Reconciliation tab before `Code — Merge AI Draft & Approval Gate` and look up each line's Approval Status there, so flipping the cell to `APPROVED` is the only step. Keep the gate itself exactly as is: email only on an explicit `APPROVED`.
- **Different email provider** — swap `Gmail — Send Missing-Document Email` for an HTTP Request node to your transactional email API (Resend, Postmark, SES), mapping `client_email`, `email_subject`, and `email_body` from `Code — Merge AI Draft & Approval Gate`. The approval gate upstream does not change.
- **Monthly schedule instead of webhook** — put a Schedule Trigger in front of a Drive/HTTP fetch of the month's statement CSV if your bank exports on a fixed date; keep the webhook for ad-hoc client submissions.
- **Escalation reminders** — add a second workflow that reads Reconciliation rows still in `AWAITING_APPROVAL` or `MISSING_DOC` after N days and nudges the accountant on Telegram, so chases never sit unreviewed.
