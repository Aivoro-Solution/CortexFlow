---
title: "AI Search Visibility Tracker — Brand Mentions & Citations in ChatGPT/Perplexity Answers"
description: "Weekly check of whether AI answers mention and cite your brand: buyer prompts to Perplexity, mention/citation scoring, gap backlog in Sheets, Telegram report."
date: 2026-12-15
category: "automation"
difficulty: "intermediate"
workflow: "/templates/ai-search-visibility-tracker.json"
integrations: ["Schedule Trigger", "Perplexity API", "OpenAI", "Google Sheets", "Telegram", "HTTP Request"]
---

## How it works

Buyers increasingly ask ChatGPT and Perplexity "what's the best tool for X?" instead of Googling — and teams are actively asking how to automate tracking whether those AI answers mention and cite their brand (for example, a December 2026 n8n community thread, "How Can We Automate AI Search Visibility Tracking Using n8n and Alphioz?", plus a wave of fresh citation-gap workflow guides and even hiring posts that list "LLM citation gap sweeps" as a project phase). This template is that sweep as an import-ready n8n workflow: a fixed set of buyer prompts, asked neutrally every week, scored for brand mention/citation versus competitors, with the misses filed as a content backlog.

One honest scope note: it checks **Perplexity** live via its official API (`sonar` model, which returns citations). Consumer ChatGPT answers have no official API you can query this way, so ChatGPT itself is not polled — the same prompts, scoring and backlog apply, and the Customize section shows how to add another engine node if you have API access to one.

1. **STEP 1 — Schedule + CONFIG + buyer prompts** — `Weekly Monday 8AM Trigger` fires every Monday at 08:00. `CONFIG — Brand & Tracking` holds every user-editable value: `brand_name`, `brand_domain`, `competitor_list` (comma-separated), `perplexity_api_key`, `spreadsheet_id`, the three tab names (`prompts_tab`, `results_tab`, `gaps_tab`), `telegram_chat_id`, `mention_drop_alert_threshold` (default `50`, a mention-rate percentage), and `engine_name`. `Read Buyer Prompts — Prompts Tab` then reads your prompt list from Google Sheets.
2. **STEP 2 — Ask Perplexity neutrally** — `Code — Filter Active Prompts` keeps only rows marked Active and stamps them `NEW` with your brand/competitor context. `HTTP — Ask Perplexity` sends each prompt to `https://api.perplexity.ai/chat/completions` (model `sonar`) exactly as written, with a system prompt asking it to name specific recommended products and sources. Your brand is **never** named in the question — if it were, every answer would "mention" you and the metric would be meaningless. The node continues on failure, so one bad call doesn't kill the week's run.
3. **STEP 3 — Score mentions & citations, file gaps** — `Code — Score Mentions & Citations` pairs each answer back to its prompt and scores it (`NEW` → `CHECKED` → `SCORED`): brand mentioned (name or domain in the answer text), brand cited (your domain appears in Perplexity's citations/search results), which tracked competitors were mentioned, and the position of your first mention among brand + competitors. `IF — Citation Gap?` routes every prompt where your brand is absent but a competitor was recommended to `Log Gap — Gaps Tab`, which appends a `GAP` row with a suggested action — that tab becomes your content backlog. `Merge — Combine Gap & Normal` recombines both branches.
4. **STEP 4 — Log results + AI weekly summary** — `Log Results — Results Tab` appends one row per prompt (status `LOGGED`, or `FAILED` if the API returned no answer). `Code — Build Weekly Summary Input` aggregates the week: mention rate, citation rate, gap count, a competitor leaderboard, and the gap prompts. `AI Agent — Visibility Summary & Actions` (chat model `gpt-4o-mini` via `OpenAI Chat Model — Summary`) writes the analysis through `Structured Output Parser — Visibility Summary`: `headline`, `visibility_summary`, `top_gaps`, `content_actions` (concrete citable-source actions, each naming the prompt it addresses), and `alert_message` — instructed to use only the measured numbers, never invented traffic or rankings.
5. **STEP 5 — Telegram report** — `Code — Build Telegram Report` formats the summary (mention rate, citation rate, gap count, top gaps, suggested actions) and `Telegram — Weekly Visibility Report` sends it. If the mention rate falls below `mention_drop_alert_threshold`, the message is flagged as an alert instead of a routine report.

**Status flow:** `NEW` → `CHECKED` → `SCORED` → `LOGGED` (plus `GAP` rows in the Gaps tab, `FAILED` for unanswered prompts)

Two honest limits: mention detection is a name/domain text match, so a brand with a generic name (e.g. "Notion"-style common words) can false-positive — use your most distinctive name variant in `brand_name`. And one weekly sample per prompt is a trend signal, not a census: AI answers vary run to run, so judge movement over several weeks in the Results tab, not a single Monday.

## Set up steps

You'll need:

- n8n (self-hosted or cloud)
- A Perplexity API key — [perplexity.ai/settings/api](https://www.perplexity.ai/settings/api) (API access requires a Perplexity API account with credits; docs at [docs.perplexity.ai](https://docs.perplexity.ai))
- An OpenAI API key — [platform.openai.com](https://platform.openai.com) → API keys
- A Google account for Sheets — create the spreadsheet at [sheets.google.com](https://sheets.google.com); OAuth2 credentials are created inside n8n
- A Telegram bot — message [@BotFather](https://t.me/BotFather), send `/newbot`, copy the token; get your chat ID from [@userinfobot](https://t.me/userinfobot)

Then:

1. Import the workflow JSON into n8n.
2. Create a Google Sheet with three tabs and these exact header rows (row 1, one header per cell):
   - **Prompts**: `Prompt ID | Prompt | Topic | Active` — then add your buyer prompts, e.g. `P1 | What is the best tool for automating invoice follow-ups for a small agency? | Invoicing | Yes`. Write prompts the way a buyer would ask, and never include your brand name. `Active` accepts `Yes`/`True`/`1`/`Active`.
   - **Results**: `Run Date | Prompt ID | Prompt | Engine | Brand Mentioned | Brand Cited | Competitors Mentioned | Position | Status | Notes`
   - **Gaps**: `Run Date | Prompt ID | Prompt | Topic | Competitors Mentioned | Status | Suggested Action`
3. Open `CONFIG — Brand & Tracking` and replace every placeholder: `brand_name` (`PASTE_YOUR_BRAND_NAME`), `brand_domain` (`PASTE_YOUR_BRAND_DOMAIN`, e.g. `example.com` — no `https://` needed), `competitor_list` (`PASTE_YOUR_COMPETITORS_COMMA_SEPARATED`, e.g. `CompetitorOne, CompetitorTwo`), `perplexity_api_key` (`PASTE_YOUR_PERPLEXITY_API_KEY`), `spreadsheet_id` (`PASTE_YOUR_SPREADSHEET_ID` → the ID from your sheet's URL), and `telegram_chat_id` (`PASTE_YOUR_TELEGRAM_CHAT_ID`). Adjust `mention_drop_alert_threshold` if `50` (%) doesn't fit, and leave the tab names as `Prompts` / `Results` / `Gaps` unless you renamed them.
4. Create the credentials in n8n and select them on the nodes: a Google Sheets OAuth2 credential on `Read Buyer Prompts — Prompts Tab`, `Log Gap — Gaps Tab`, and `Log Results — Results Tab` (and pick your spreadsheet in each node's document selector — the tab is pre-set to Prompts/Gaps/Results respectively); an OpenAI credential on `OpenAI Chat Model — Summary` (model `gpt-4o-mini` is pre-selected); and a Telegram Bot API credential on `Telegram — Weekly Visibility Report`. The Perplexity key needs no n8n credential — it is read from `CONFIG — Brand & Tracking` by `HTTP — Ask Perplexity`.
5. Run it once manually (Execute Workflow) with 2–3 Active prompts to test. You should see one `LOGGED` row per prompt in Results, a `GAP` row in Gaps for any prompt where a competitor was recommended instead of you, and the Telegram report with your mention rate and gap count. Then activate the workflow so the Monday 08:00 schedule takes over — keep the prompt set stable week to week, or the trend line stops being comparable.

## Customize it

- **Add another AI engine** — duplicate `HTTP — Ask Perplexity` + `Code — Score Mentions & Citations` for any answer engine you have API access to, set a distinct `engine_name` value per branch, and both write into the same Results tab (the `Engine` column keeps them separable). This is also where a ChatGPT check would slot in if/when you have a legitimate API route to those answers.
- **Competitor aliases** — scoring matches the exact names in `competitor_list`. If a competitor is often written two ways (e.g. with/without a suffix), list both variants; they'll count as separate leaderboard entries, which is usually fine for spotting who keeps winning your prompts.
- **Alert sensitivity** — raise `mention_drop_alert_threshold` (e.g. `70`) once you're consistently mentioned and want early warning of slippage; lower it while you're still building visibility so the alert stays meaningful instead of weekly noise.
- **More frequent or split runs** — change `Weekly Monday 8AM Trigger` to daily for a launch week, or split the Prompts tab by `Topic` and run separate copies per product line, each with its own `brand_name`/competitor set in CONFIG.
- **Trend view** — the Results tab is append-only history: add a pivot/chart in Sheets (mention rate by Run Date) or feed it to your BI tool. That week-over-week line is the actual deliverable — a single run is just a baseline.
- **Close the loop** — when you publish content targeting a gap prompt, note it in that Gaps row's Suggested Action cell; the next runs will show in Results whether the answer started naming/citing you for that Prompt ID.
