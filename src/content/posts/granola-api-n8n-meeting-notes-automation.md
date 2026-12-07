---
title: "Granola Opened Its Meeting Notes to Agents — Wire the API Into n8n Before the Action Items Go Stale"
description: "Granola is a Breakout search for n8n users. Its REST API and webhooks turn meeting notes into n8n workflows — here is the wiring, the scopes, and the catches."
date: 2026-12-07
category: news
tags: ["granola", "n8n", "meeting notes", "api", "mcp", "automation"]
draft: false
featured: false
image: "/og/granola-api-n8n-meeting-notes-automation.webp"
---

"granola" is a Breakout rising related query for "n8n" in Google Trends Explore (US, past 7 days, checked December 7, 2026). The spike is easy to explain once you see what changed: Granola, the meeting notepad that records from your own computer instead of sending a bot into the call, spent 2026 turning its notes into something other software can read — an official MCP server in February, a public REST API, and an API changelog updated December 4, 2026 with version 1.8.0.

That matters to n8n users because Granola never shipped an n8n node. Its own integrations list covers Zapier, Slack, Notion, and HubSpot — not n8n. So the people searching "granola" next to "n8n" are asking the same question: how do I get my meeting notes into my own workflows without waiting for an official integration? The answer is the REST API plus webhooks, and it takes one HTTP Request node to start. By the end of this article you will have a working poller that pulls new Granola notes into n8n, fetches the transcript, and turns action items into tasks behind a human approval gate.

## What Granola actually opened — and when

| Date | Event | Why it matters to n8n users |
| --- | --- | --- |
| Feb 4, 2026 | Official MCP server launches at `mcp.granola.ai/mcp` (Streamable HTTP, browser OAuth, no API keys) | Chat assistants (Claude, ChatGPT, Cursor) can read your notes — but MCP is built for chat, not for scheduled n8n workflows |
| Mar 25, 2026 | $125M Series C at a $1.5B valuation, led by Index Ventures; Spaces team workspaces and personal + enterprise APIs launch alongside | The API is the enterprise play: personal keys for your own notes, enterprise keys for team context |
| Oct–Nov 2026 | API gains note search (v1.6.0), transcript search (v1.7.0), per-line speaker splits, snapshot attachments | You can now find a decision by keyword instead of listing every note |
| Dec 4, 2026 | API changelog updated to v1.8.0 — delete note and delete transcript endpoints, with a new permission | The API surface is still growing; the delete endpoints are the freshest change |

Two dates in that table need care. The funding round and the API launch are March 2026, not December — the December signal is the changelog update and the search breakout, not a new funding announcement. And the MCP server is ten months old; it is not the news. The news is that the REST API has quietly become complete enough to build on: list, search, fetch, transcript, delete — with webhooks to tell you when a note exists.

## Two doors in: MCP for chat, REST for n8n

Granola offers two programmatic doors, and picking the wrong one is the most common mistake. MCP (Model Context Protocol, Anthropic's open standard for exposing tools to AI models) is built for a chat assistant that asks questions on your behalf. The REST API is built for a workflow that runs on a schedule and acts on every new note. n8n wants the second one.

|  | MCP server | REST API |
| --- | --- | --- |
| Address | `https://mcp.granola.ai/mcp` | `https://public-api.granola.ai` |
| Auth | Browser OAuth, per user, no keys to manage | Bearer API key (`grn_...`), created in the desktop app |
| Best for | Claude or ChatGPT asking "what did I promise on Tuesday?" | n8n polling for, or reacting to, every new note |
| Free plan | Yes — personal notes from the last 30 days | No — Business ($14/user/month) or Enterprise ($35) required |
| Writes | Paid plans can organize, rename, and edit notes via MCP | Read + delete only; no endpoint creates or edits a note |
| Rate limit | About 100 requests a minute (per independent reviews of Granola's docs) | 25-request burst, 5 requests a second sustained |
| Tools / endpoints | 9 tools: query, list, get, transcript, folders, attachments, account, workspace switch, sign out | List/search notes, get note, get transcript, list folders/spaces, delete note/transcript, webhooks |

![Anatomy figure: the Granola note press](/figures/granola-api-n8n-meeting-notes-automation-note-press.svg)

*Figure 1 — The Granola note press: a meeting drops into the hopper, the press stamps it into a note card on the belt, and the card passes the scope gate — Personal notes on one lane, Public notes on the other — before landing in the folder bin. The bell rings when a note is generated, and the gauge holds the API at 5 requests a second. The readout carries the real numbers: December 4, 2026, API v1.8.0, 5 requests a second, 3 webhook events, 2 key scopes.*

**Prerequisites:** Granola Business ($14/user/month) or Enterprise — the REST API does not exist on the free Basic plan. (The MCP server works on Basic for the last 30 days of personal notes; if you are on Basic, the MCP route inside a chat assistant is your option, not this article's workflow.) An n8n instance (self-hosted or Cloud) with access to credentials. A Notion account and a Slack workspace if you follow Step 5's template path — optional; the workflow works without them. The Granola desktop app (macOS or Windows), because API keys are created there, not on the web.

**Example terminology** — replace these in every command below:
- `<GRANOLA_API_KEY>` — your Granola API key; it starts with `grn_`.
- `<NOTE_ID>` — a Granola note ID; it looks like `not_` plus 14 characters.
- `<WORKSPACE>` — your Granola workspace (Business or Enterprise).

## Step 1 - Create a scoped API key

Open the Granola desktop app, go to Settings → Connectors → API keys, and create a new key. You choose a scope: Personal notes (only meetings you own, or that were shared directly with you) or Public notes (all public workspace notes). Pick the narrowest scope that covers the meetings you automate — a key that can read the whole workspace can also read every 1:1 in it. On Enterprise, workspace admins can restrict which scopes members may use.

> **Note:** There is no OAuth flow for the REST API and no rotating credentials — the key is a long-lived bearer token. Store it in an n8n credential, never in a workflow's plain text, and revoke it from the same settings page if it leaks. Personal keys can delete only the transcripts of notes their owner created (v1.8.0).

## Step 2 - Prove the key works with one curl call

Before building anything, prove the key and the plan in the terminal:

```bash
curl "https://public-api.granola.ai/v1/notes?page_size=5" \
  -H "Authorization: Bearer <GRANOLA_API_KEY>"
```

You should see a JSON list of your recent notes — id, title, date, attendees. A 401 means the key is wrong or revoked. A 403 means the plan or scope does not allow API access — check that you are on Business or Enterprise and that the key has at least one scope.

The API answers at most 5 requests a second sustained (25 burst), so a polling workflow that lists notes every few minutes will never come close — but a loop that fetches a transcript per note without a pause can. Keep the poll interval at 5 minutes or slower.

## Step 3 - Build the n8n poller (or take the webhook shortcut)

The simplest reliable shape is a poller: a Schedule Trigger (every 5 minutes) → an HTTP Request node (`GET https://public-api.granola.ai/v1/notes`) with a Header Auth credential carrying `Authorization: Bearer <GRANOLA_API_KEY>` → a filter that keeps only notes newer than the last note ID your workflow stored (n8n's static workflow data, or a one-row Google Sheet — the API lists notes, it does not remember what you already processed). Each new note then flows into Step 4.

The faster shape is a webhook. Granola documents three webhook events — `note.generated`, `note.edited`, and `note.access_granted` — signed per the Standard Webhooks specification (`webhook-id`, `webhook-timestamp`, and `webhook-signature` headers), with 15 seconds to respond and retries for four days. Point an n8n Webhook node at it, but set the node to respond immediately (200) and do the slow work — transcript fetch, AI extraction — in a later branch. Granola gives you 15 seconds; your AI extraction can take longer.

Either way, remember the one design fact that shapes the whole workflow: **the webhook payload carries no note content.** The event only tells you a note exists; your workflow still has to call Get Note. Design it as event-then-fetch, not event-with-payload. Polling every 5 minutes is the simpler setup and is fast enough for turning meetings into tasks.

## Step 4 - Fetch the note and its transcript

For each new note, call `GET /v1/notes/<NOTE_ID>`. It returns the summary, your private notes, attendees, links approved for the note, and — for recent recordings — when each line was spoken. For the full verbatim transcript, call `GET /v1/notes/<NOTE_ID>/transcript`, which is cursor-paginated because a long meeting's transcript can be large. If Get Note answers `413 TRANSCRIPT_TOO_LARGE`, that is the API telling you to use the transcript endpoint instead of the inline copy.

If you only need one decision, do not fetch the whole transcript. Use `POST /v1/notes/transcripts/search` with a keyword and a participant or date filter — it returns the matching notes with short excerpts — and `from_time` pulls just the slice around the match. That is the endpoint that makes a "what did we decide about pricing?" workflow cheap: one search call instead of a transcript per meeting.

## Step 5 - Turn action items into tasks — behind a human gate

This is the step where most meeting automations quietly go wrong: an AI reads a transcript and writes tasks nobody asked for into a shared Notion board. Put the extraction behind an approval gate, and reuse the workflow that already does the extraction well: our [AI Meeting Notes → Tasks template](/templates/ai-meeting-notes-tasks/) takes a transcript, extracts action items with owner, due date, and priority, and writes them to Notion and a Google Sheet with a Slack summary. Feed it the transcript you fetched in Step 4 instead of a Drive file — the template documents a webhook trigger as the alternative to its Drive trigger — and add a Wait node before the Notion write so a human approves the extracted items first. The template's own setup notes call out exactly that approval-gate option.

> **Warning:** Granola's AI summary is a summary, not a transcript. Extract action items from the transcript (or from your private notes), not from the summary alone — the summary can compress away who owned what.

## Step 6 - Verify end to end

Hold a short test meeting — even a two-minute solo recording counts, since Granola records from your own machine — and watch the workflow: the poller or webhook fires, the note arrives, the transcript fetches, the approval gate pauses, you approve, and the tasks land in Notion with a Slack summary. If nothing fires, check in order: the key scope (Personal vs Public), the 15-second webhook response window, and the rate limit (a burst of transcript fetches after a long meeting can hit the 25-request burst cap).

## The catches, kept central

- **The API is Business/Enterprise only.** On the free Basic plan there is no REST API at all. The MCP server is your only programmatic door on Basic, and it reaches personal notes from the last 30 days only.
- **The REST API reads; it does not write.** v1.8.0 added delete endpoints, but there is no endpoint that creates or edits a note. If your workflow needs to rename a meeting or file a note into a folder, that is an MCP action on a paid plan — or a manual step.
- **Webhook events carry no content.** `note.generated` tells you a note exists; the content still comes from a separate API call. Design the workflow as event-then-fetch, not event-with-payload.
- **Transcripts are big and the limit is real.** 5 requests a second sustained, 25 burst. A workflow that lists notes and then fetches a transcript per note in a tight loop will hit 429. Fetch one note per run, or add a Wait between items.
- **Scopes are the privacy boundary.** A Public-notes key reads every public note in the workspace, including other people's 1:1s that were shared publicly. Use Personal scope unless the workflow genuinely needs the whole workspace, and on Enterprise let admins lock scopes down.
- **The March funding is not December news.** The $125M Series C and the Spaces/API launch are March 25, 2026. The December story is the API maturing (v1.8.0 changelog, December 4) and the search breakout — do not cite the funding as a fresh event.
- **Pattern-verified, not live-tested.** Every endpoint, limit, and plan gate above comes from Granola's public docs and changelog, read directly on December 7, 2026. I did not run the workflow against a live Granola workspace for this article; the curl call in Step 2 is the check that proves your key and plan before you build further.

## FAQ

### Do I need a paid Granola plan to use the API?

Yes. API keys exist on Business ($14/user/month) and Enterprise ($35). On the free Basic plan, use the MCP server in Claude or ChatGPT — it reads your personal notes from the last 30 days.

### Can n8n listen for new Granola notes in real time?

Near-real-time, via webhooks: `note.generated` fires when a note is ready, and n8n's Webhook node can receive it. The payload has no content, so the workflow fetches the note next. Polling every 5 minutes is the simpler setup and is fast enough for task creation.

### Why not just use the MCP server in n8n?

n8n's MCP Client Tool speaks to MCP servers, but Granola's MCP server authenticates with browser OAuth per user — there is no API key or service account to put in a credential, and it is built for a chat assistant asking questions, not for a scheduled workflow acting on every note. The REST API is the right door for n8n; use MCP when a human is chatting with their notes.

### Does Granola record without anyone knowing?

Granola records from your own computer's audio and does not put a bot in the call — but that is not the same as consent. Tell the other participants you are recording, and check your local rules: in some places every party must agree.

### What does the API return for a note?

The note's title, date, attendees, your private notes, Granola's AI summary, links approved for the note, and — via the transcript endpoint — the full verbatim transcript with per-line speakers and timestamps. Attachments include snapshots of screens shared in the call.

## Key Takeaways

1. **Granola's notes are open to agents two ways** — MCP for chat assistants, REST API for scheduled n8n workflows. Pick REST for automation.
2. **The REST API needs Business ($14/user/month) or Enterprise**; it authenticates with a scoped `grn_` bearer key and allows 5 requests a second sustained.
3. **Webhooks tell you a note exists; they carry no content** — the workflow must fetch the note and transcript next, and mind the 413 for large transcripts.
4. **Extract action items from the transcript, behind a human approval gate** — the AI Meeting Notes → Tasks template already does the extraction; feed it Granola transcripts.
5. **Scopes are the privacy boundary** — Personal scope unless the workflow genuinely needs the whole workspace.

Next step: create the scoped key, run the Step 2 curl call, and point the poller at your own last meeting — if the note comes back, the rest of the workflow is plumbing.
