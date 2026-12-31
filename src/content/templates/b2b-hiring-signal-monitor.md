---
title: "n8n Hiring Signal Monitor for Target Accounts"
description: "n8n hiring signal monitor: daily public ATS checks on target accounts, tell-role filtering, AI signal scoring, Sheets dedupe and Telegram alerts."
date: 2026-12-31
category: "automation"
difficulty: "intermediate"
workflow: "/templates/b2b-hiring-signal-monitor.json"
integrations: ["Greenhouse", "Lever", "Ashby", "Google Sheets", "OpenAI", "Telegram"]
---

This n8n hiring signal monitor workflow checks your target accounts' public Greenhouse, Lever and Ashby job boards every morning, keeps only new "tell-role" postings (RevOps, SDR, Head of Sales and the like), scores each company's hiring signal with AI, and sends a Telegram alert only when the score clears your threshold. It is for B2B sales, RevOps and agency teams who treat target-account hiring as a buying signal — a company staffing up a function is about to need the tools, services and headcount support that function runs on. If you searched for an n8n track target account hiring template, this is that monitor: the public ATS boards need no API key, every signal is deduped in Google Sheets so nothing alerts twice, and quiet days send nothing at all. Note this is prospecting, not job hunting — if you want postings scored against your own resume instead, use our [AI job hunt automator](/templates/ai-job-hunt-automator/); and when a hiring signal turns into a reply, our [AI lead capture, enrich and score pipeline](/templates/ai-lead-capture-enrich-score-crm/) shows how to route that lead into a CRM.

## How it works

1. **STEP 1 — Daily trigger, config, fetch public boards** — `Daily 8AM Trigger` runs the monitor once a day at 08:00. `CONFIG — Target Accounts & Alerts` holds every editable value: `target_accounts_json` (your accounts), `tell_role_keywords`, `lookback_days` (default `14`), `min_signal_score` (default `60`), `your_offer_summary`, `spreadsheet_id`, `sheet_name` and `telegram_chat_id`. `Code — Split Target Accounts` parses the account list and builds each board's public API URL by ATS type, then `HTTP — Fetch Public ATS Board` fetches one board per account. Greenhouse, Lever and Ashby public boards need **no API key** — that is the whole trick. A wrong slug or a failed fetch skips that board and the run continues.
2. **STEP 2 — Normalize the 3 ATS schemas, filter tell-roles** — `Code — Normalize Jobs & Filter Tell-Roles` maps Greenhouse (`jobs[].title`, `departments`, `location.name`, `updated_at`, `absolute_url`), Lever (array of `text`, `categories.team`, `categories.location`, `createdAt` in epoch milliseconds, `hostedUrl`) and Ashby (`jobs[].title`, `departmentName`, `locationName`, `publishedAt`, `jobUrl`) into one shape. It keeps postings whose title matches a tell-role keyword (word-boundary match, so `sdr` does not fire inside other words) and whose date falls inside `lookback_days`, then attaches per-company counts: `total_open_roles`, `tell_roles_on_board`, `same_function_count`, and a `surge_flag` when three or more tell-roles sit in one function or four or more tell-roles are open at once. One honest caveat: Greenhouse exposes `updated_at` — the last edit — not a posted date, so the node labels it a freshness hint and STEP 3's dedupe decides what is actually new.
3. **STEP 3 — Dedupe against the sheet, log NEW** — `Sheets — Read Signal Log (Dedupe)` reads the log tab and `Code — Dedupe New Signals Only` drops every posting whose `job_key` (a stable hash of company + title + URL) is already recorded, plus duplicates inside the same run. Survivors are appended by `Sheets — Append Signals (NEW)` with status `NEW`. An edited Greenhouse posting that resurfaces inside the lookback window therefore never alerts twice.
4. **STEP 4 — AI scores the signal per company** — `Code — Group New Signals By Company` groups today's new tell-roles per account, and `AI Agent — Score Hiring Signal` (chat model `gpt-4o-mini` via `OpenAI Chat Model — Signal Scoring`, output constrained by `Structured Output Parser — Signal Score`) returns structured fields: `signal_score` (0–100), `signal_type` (`SURGE`, `FIRST_HIRE`, `BACKFILL_RISK` or `WEAK`), `contact_role` (the hiring manager's role — the prompt forbids naming a recruiter), `outreach_angle` (one line tying what the new hires will need to your `your_offer_summary`) and `reasoning`. The agent is instructed to use only the postings and counts provided and invent nothing beyond them. `Code — Merge AI Score With Company` re-attaches each verdict to its company, `Code — Explode Scored Jobs For Sheet` expands back to one item per job row, and `Sheets — Update Signals (SCORED)` flips those rows to `SCORED` with the score, type, contact role and angle recorded.
5. **STEP 5 — Threshold gate, ALERTED, Telegram** — `Code — Regroup Scored Companies` returns to one item per company and `IF — Signal Score ≥ Threshold` splits on `min_signal_score`. Above threshold: `Code — Explode Alerted Jobs For Sheet` and `Sheets — Update Signals (ALERTED)` flip the rows to `ALERTED` with an `alerted_at` timestamp, and `Code — Build Telegram Alert` builds one message per company — new tell-roles with job links, score, signal type, who to contact and the outreach angle. Below threshold: the signal stays `SCORED` in the sheet, logged only. Both branches merge in `Merge — Combine Branches`, `Code — Keep Alerts Only (No-Spam Gate)` drops anything without an alert message, and `Telegram — Hiring Signal Alert` sends what remains. A zero-new-signals day ends quietly — no empty Telegram spam, by design.

**Status flow:** `NEW` (first seen, logged) → `SCORED` (AI verdict recorded; below-threshold signals stop here) → `ALERTED` (score cleared the threshold and a Telegram alert was built).

## Set up steps

You'll need:

- Your target-account list with each company's ATS type and board slug. No ATS API key is required — Greenhouse boards live at [boards.greenhouse.io](https://boards.greenhouse.io), Lever boards at [jobs.lever.co](https://jobs.lever.co) and Ashby boards at [jobs.ashbyhq.com](https://jobs.ashbyhq.com), and their public job-board APIs are open.
- A Google account for Sheets — create the spreadsheet at [sheets.new](https://sheets.new); the OAuth2 credential itself is created inside n8n.
- An OpenAI API key — [platform.openai.com/api-keys](https://platform.openai.com/api-keys).
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your chat ID from [@userinfobot](https://t.me/userinfobot) (or add the bot to a group and use the group's chat ID).

Then:

1. Import the workflow JSON into n8n.
2. Find each account's board slug. Open the company's careers page and follow its "open roles" link: the slug is the segment after the ATS domain — `boards.greenhouse.io/<slug>`, `jobs.lever.co/<slug>` or `jobs.ashbyhq.com/<slug>`. **The slug is not the domain** (a company on `datadoghq.com` can run its board under slug `datadog`), so while you are there, confirm the board's branding and links point back to the company you mean to track — that manual check is your wrong-board guard, and each logged row carries a `board_check` reminder until you have done it. Set `expected_domain` in the config to the domain you verified against.
3. Create a Google Sheet with one tab named `Hiring_Signals` (or your own name — set `sheet_name` to match), header row exactly: `job_key | date_found | company | domain | expected_domain | ats | board_slug | job_title | department | location | posted_or_updated_at | date_type | job_url | tell_keyword | function | total_open_roles | tell_roles_on_board | same_function_count | surge_flag | board_check | status | signal_score | signal_type | contact_role | outreach_angle | alerted_at`.
4. Fill in `CONFIG — Target Accounts & Alerts`: replace the three EXAMPLE rows in `target_accounts_json` with your real accounts — each entry needs `company`, `domain`, `expected_domain`, `ats` (`greenhouse`, `lever` or `ashby`) and `board_slug`. Then set `tell_role_keywords` to the roles that predict demand for your offer, `lookback_days` (`14` is a sane start), `min_signal_score` (`60`), `your_offer_summary` (one line: what you sell and who buys it), `spreadsheet_id` (the long string between `/d/` and `/edit` in your sheet's URL), `sheet_name` and `telegram_chat_id`.
5. Create the credentials in n8n and select them on the nodes: a Google Sheets OAuth2 credential on `Sheets — Read Signal Log (Dedupe)`, `Sheets — Append Signals (NEW)`, `Sheets — Update Signals (SCORED)` and `Sheets — Update Signals (ALERTED)`; an OpenAI credential on `OpenAI Chat Model — Signal Scoring` (model `gpt-4o-mini` is pre-selected); a Telegram Bot API credential on `Telegram — Hiring Signal Alert`. The ATS fetch needs no credential at all.
6. Test with one account first: leave a single target account in `target_accounts_json`, run the workflow manually, and confirm new tell-role rows land in the sheet as `NEW`, flip to `SCORED` with a score and angle, and — if the score clears your threshold — flip to `ALERTED` with one Telegram message whose job links open the real postings. Expect the first run to surface everything inside the lookback window; that initial batch is the baseline, and from day two only genuinely new postings appear. Run it a second time immediately and confirm nothing new is logged or sent — that is the dedupe proving itself.
7. Put your full account list back, activate the workflow, and watch the first few mornings. If alerts feel noisy, raise `min_signal_score` or tighten `tell_role_keywords`; if you hear nothing for a week, lower the threshold before assuming it is broken — check the sheet for `SCORED` rows first.

## Customize it

- **Tell-roles for your offer** — `tell_role_keywords` is the whole targeting strategy. Selling sales tooling? Keep SDR, account executive and RevOps. Selling support software? Swap in customer support lead, head of support, CX operations. Selling to finance teams? Controller, FP&A, head of finance. The AI scores whatever the keywords let through, so curate this list like an ICP.
- **Threshold and lookback tuning** — `min_signal_score` trades recall for quiet: `50` surfaces first-hire signals earlier, `70` keeps only surges and leadership hires. `lookback_days` mainly guards the first run and accounts you add later; a newly added account with `lookback_days` at `30` will backfill a month of tell-roles as `NEW` on day one, which is sometimes exactly what you want for a fresh territory.
- **More ATS platforms** — SmartRecruiters, Workable and Recruitee also expose public board APIs. Add a URL branch in `Code — Split Target Accounts` and a schema branch in `Code — Normalize Jobs & Filter Tell-Roles`, keeping the same normalized fields (`title`, `department`, `location`, `date`, `date_type`, `url`), and the dedupe, scoring and alerting stages work unchanged.
- **Push signals into your CRM** — insert a HubSpot, Salesforce or Pipedrive node after `Code — Build Telegram Alert` to create a task or note on the account record with the score and angle attached, so the signal lands where reps already work instead of only in chat. Pair it with our [AI lead capture, enrich and score pipeline](/templates/ai-lead-capture-enrich-score-crm/) when the outreach gets a reply.
- **Change the alert channel** — swap `Telegram — Hiring Signal Alert` for Slack, email or a webhook into your sequencer; keep `Code — Keep Alerts Only (No-Spam Gate)` in front of it so quiet days stay quiet. If you would rather have one daily digest than per-company alerts, aggregate in `Code — Build Telegram Alert` instead of mapping one message per company.
- **Score with your own rubric** — the scoring rules live in the system message of `AI Agent — Score Hiring Signal`. Add your own signal definitions there (for example, "a first RevOps hire at a 50–200 person company is always ≥80 for us"), but keep the never-invent-facts and never-contact-the-recruiter rules — they are what keep the angle honest.

## FAQ

### How do I find a company's ATS board slug?

Open the company's careers page and follow its open-roles link. The slug is the path segment after the ATS domain: boards.greenhouse.io/<slug>, jobs.lever.co/<slug> or jobs.ashbyhq.com/<slug>. If the careers page embeds jobs without redirecting, view the page source and search for greenhouse, lever or ashby to find the board URL.

### Why is the Greenhouse date labelled a freshness hint, not a posted date?

Greenhouse's public API exposes updated_at, the last time a posting was edited, rather than when it first went live. An old role with a typo fix can look brand new. The workflow therefore treats that date only as a rough recency filter, while the Google Sheets job_key dedupe decides what is genuinely new.

### What stops me tracking the wrong company's board?

You do, once, during setup: board slugs are not domains, and similar names collide across companies. Open each board, confirm its branding and links point back to the target company's domain, and record that domain as expected_domain. Every logged row also carries a board_check reminder, because public board payloads rarely expose the company domain themselves.

### Do I need API keys for Greenhouse, Lever or Ashby?

No. All three expose public job-board APIs meant for careers-page embeds, and this workflow only reads those public endpoints, so there is no key, token or paid plan involved. You still need an OpenAI key for scoring, a Google Sheets credential for the log, and a Telegram bot token for alerts.

### How does the AI tell a hiring surge from a backfill?

It weighs the counts, not just the titles: several same-function tell-roles opening together, or a first leadership hire in a function, score as SURGE or FIRST_HIRE. A single junior role with no surrounding hiring looks like a replacement and is classified BACKFILL_RISK or WEAK, usually scoring below the alert threshold and staying logged only.
