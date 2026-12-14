---
title: "Website Audit Lead Magnet — Lighthouse Scores, Vendor Flags & AI Scorecard"
description: "Turn a form POST into a Lighthouse website audit: mobile/desktop scores, vendor and pixel flags, an AI scorecard email, Sheets log and hot-lead alert."
date: 2026-12-14
category: "automation"
difficulty: "intermediate"
workflow: "/templates/website-audit-lead-magnet.json"
integrations: ["Webhook", "Google PageSpeed Insights", "OpenAI", "Google Sheets", "Telegram", "HTTP Request"]
---

## How it works

Agencies are actively hiring developers to build automated website-audit backends — a form takes a URL, email and name, runs Lighthouse, detects the legacy vendor/platform and pre-consent tracking scripts behind the site, grades it against a benchmark, and alerts the team instantly when mobile performance is poor. This template is that backend as an import-ready n8n workflow. One deliberate difference: it uses Google's free **PageSpeed Insights API** (the same Lighthouse engine, hosted by Google) instead of a self-hosted Playwright/Lighthouse microservice, so there is no browser fleet to run, patch, or keep warm — you trade some scan control for zero infrastructure.

1. **STEP 1 — Intake + CONFIG + history** — `Webhook — Audit Intake` (POST, path `website-audit`, response mode: Respond to Webhook node) receives `{url, email, name}` from your form. `CONFIG — Audit Lead Magnet` holds every user-editable value: `pagespeed_api_key`, `agency_name`, `booking_link`, the four benchmark scores, `perf_alert_threshold` (default `60`), `max_audits_per_email_24h` (default `3`), the three vendor keyword lists, `spreadsheet_id`, `sheet_tab`, and `telegram_chat_id`. `Read Recent Audits — Dedupe & Rate Limit` reads the audit log so the next step can enforce limits.
2. **STEP 2 — Validate, SSRF guard, log `NEW` → `AUDITING`** — `Code — Validate URL & SSRF Guard` normalizes the URL and hardens the public endpoint: http/https only, URLs with embedded credentials rejected, `localhost`/`.local` and private/reserved IP literals (`127.`, `10.`, `192.168.`, `172.16–31.`, `169.254.`, `::1`) rejected, a valid email required. It also builds a dedupe key (normalized URL + email) and rejects a repeat audit of the same URL+email within 24 hours or an email over the daily cap. `Respond — Audit Accepted` answers the form instantly with `{ok, audit_id, message}` — PageSpeed is slow, so the visitor never waits on the scan — then `Log Audit — Status NEW` appends the row and `IF — URL Valid?` routes valid audits to `Update Sheet — Status AUDITING`. Invalid, duplicate, or rate-limited submissions go to `Update Sheet — Status FAILED` and `Telegram — Audit Failed` instead of failing silently.
3. **STEP 3 — PageSpeed + homepage scan** — `HTTP — PageSpeed Mobile` and `HTTP — PageSpeed Desktop` call the PageSpeed Insights API for Performance, Accessibility, Best Practices and SEO (120-second timeout; both continue on failure). `HTTP — Fetch Homepage HTML` then downloads the homepage so `Code — Extract Scores & Detect Vendors` can scan it: legacy vendor/platform signals (`findlaw`, `scorpion`, `justia`, `elementor` by default), accessibility overlays (`accessibe`, `userway`, `audioeye` — flagged with the note that an overlay is not WCAG compliance), and chat/replay/pixel scripts (`hotjar`, `clarity.ms`, `intercom`, `drift`, `crisp`, Facebook `fbevents`, TikTok pixel) that may be loading before consent. It also checks title, meta description, `<h1>` count, viewport meta and HTTPS.
4. **STEP 4 — Score, grade, AI scorecard** — The extract node converts category scores to 0–100, pulls LCP, CLS, TBT, FCP and Speed Index, computes a mobile-weighted overall grade (A–F) against your benchmarks, and compiles the flag list. `IF — PageSpeed OK?` sends a no-score result (unreachable site, blocked, API quota) to the `FAILED` path; otherwise `Update Sheet — Status SCORED` writes scores, vitals, grade and flags. `AI Agent — Write Scorecard` (chat model `gpt-4o-mini` via `OpenAI Chat Model — Scorecard`) then writes the scorecard through `Structured Output Parser — Scorecard`: `headline`, `grade_summary`, `top_fixes` (prioritized array), `email_report` (a complete, ready-to-send email ending in your booking link), and `sales_talking_points` — instructed to use only the measured numbers, never invented traffic or revenue claims. `Update Sheet — Status DONE` stores the headline, top fix and full email report.
5. **STEP 5 — Telegram alert** — `IF — Mobile Performance < Threshold` compares mobile performance against `perf_alert_threshold`. Below it, `Telegram — Urgent Low-Score Alert` fires a hot-lead message (grade, all scores, vitals, flags, top fix, lead contact) so you can follow up while the lead is warm; at or above it, `Telegram — Audit Complete` sends the same summary as a normal completion note.

**Status flow:** `NEW` → `AUDITING` → `SCORED` → `DONE` (or `FAILED`)

Two honest limits: the SSRF guard checks the submitted hostname literally — it does not resolve DNS, so a public hostname pointing at a private IP (DNS rebinding) is out of scope; keep the webhook behind your form's own spam protection. And vendor detection is a homepage-HTML keyword scan, so scripts injected later via Google Tag Manager may not appear.

## Set up steps

You'll need:

- n8n (self-hosted or cloud)
- A free Google PageSpeed Insights API key — [console.cloud.google.com](https://console.cloud.google.com) → APIs & Services → enable **PageSpeed Insights API** → Credentials → Create API key
- An OpenAI API key — [platform.openai.com](https://platform.openai.com) → API keys
- A Google account for Sheets — create the spreadsheet at [sheets.google.com](https://sheets.google.com); OAuth2 credentials are created inside n8n
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your chat ID from [@userinfobot](https://t.me/userinfobot)
- A form (your site, Typeform, Tally, etc.) that can POST JSON to a webhook

Then:

1. Import the workflow JSON into n8n.
2. Create a Google Sheet with one tab named **Website Audits** and this exact header row (row 1, one header per cell): `Audit ID | Received At | Name | Email | Website URL | Normalized URL | Dedupe Key | Status | Mobile Performance | Mobile Accessibility | Mobile Best Practices | Mobile SEO | Desktop Performance | LCP | CLS | TBT | Grade | Vendor Flags | Top Fix | Headline | Email Report | Failure Reason`
3. Open `CONFIG — Audit Lead Magnet` and replace every placeholder: `pagespeed_api_key` (`PASTE_YOUR_PAGESPEED_API_KEY`), `agency_name` (`PASTE_YOUR_AGENCY_NAME`), `booking_link` (`PASTE_YOUR_BOOKING_LINK`), `spreadsheet_id` (`PASTE_YOUR_SPREADSHEET_ID` → the ID from your sheet's URL), and `telegram_chat_id` (`PASTE_YOUR_TELEGRAM_CHAT_ID`). Adjust `benchmark_performance` / `benchmark_accessibility` / `benchmark_best_practices` / `benchmark_seo`, `perf_alert_threshold`, and `max_audits_per_email_24h` if the defaults (80/90/90/90, 60, 3) don't fit your market. Leave `sheet_tab` as `Website Audits`.
4. Create the credentials in n8n and select them on the nodes: a Google Sheets OAuth2 credential on `Read Recent Audits — Dedupe & Rate Limit`, `Log Audit — Status NEW`, `Update Sheet — Status AUDITING`, `Update Sheet — Status SCORED`, `Update Sheet — Status DONE`, and `Update Sheet — Status FAILED` (and pick your spreadsheet in each node's document selector); an OpenAI credential on `OpenAI Chat Model — Scorecard` (model `gpt-4o-mini` is pre-selected); and a Telegram Bot API credential on `Telegram — Urgent Low-Score Alert`, `Telegram — Audit Complete`, and `Telegram — Audit Failed`.
5. Activate the workflow and point your form at the webhook's production URL. Test with a POST (use a real public site; the first run takes 30–120 seconds because PageSpeed runs a full Lighthouse audit):

   ```json
   {
     "url": "example.com",
     "email": "lead@example.com",
     "name": "Test Lead"
   }
   ```

   You should get an instant `{ "ok": true, "audit_id": "...", "message": "Audit accepted — your scorecard is being prepared." }` response, watch the Website Audits row move `NEW` → `AUDITING` → `SCORED` → `DONE`, and receive the Telegram summary with the ready-to-send email in the Email Report column. Then POST the same payload again — it should be rejected as a duplicate within 24 hours — and POST `{"url": "http://127.0.0.1/admin", "email": "lead@example.com", "name": "Test"}` to confirm the SSRF guard rejects it and the row lands as `FAILED`.

## Customize it

- **Your niche's vendor list** — the three keyword lists in `CONFIG — Audit Lead Magnet` are comma-separated substring matches against homepage HTML. Law-firm marketing? Keep `findlaw,scorpion,justia` and add your competitors. Local trades? Swap in the platforms your prospects actually run (e.g. `wix,squarespace,godaddy`) so the flag itself becomes the sales opener.
- **Benchmarks and the hot-lead line** — raise `benchmark_performance` if you sell against premium competitors, or lower `perf_alert_threshold` to `50` if only truly broken sites are worth an urgent ping. The grade is mobile-weighted (Performance 40%, the rest 20% each) in `Code — Extract Scores & Detect Vendors` — adjust the weights there.
- **Auto-send the report** — the email report is deliberately stored, not sent, so a human can glance at it first. To send automatically, add a Gmail/Resend node after `Update Sheet — Status DONE` using the lead email from `Code — Extract Scores & Detect Vendors` and `email_report` from `AI Agent — Write Scorecard`.
- **Stricter abuse controls** — lower `max_audits_per_email_24h`, or add a captcha/honeypot check in your form before it POSTs. For DNS-rebinding-grade SSRF protection you need a resolving proxy in front of the fetch — the literal-host guard here is the import-ready baseline.
- **CRM handoff** — after `Update Sheet — Status DONE`, branch on grade (e.g. D/F) into your CRM (HubSpot, Pipedrive, GoHighLevel) with the headline and `sales_talking_points` attached, so poor-scoring leads enter a sales sequence automatically.
- **PDF scorecard** — feed `headline`, scores, flags and `top_fixes` into an HTML-to-PDF step and attach it to the report email for a more polished lead magnet than plain text.
