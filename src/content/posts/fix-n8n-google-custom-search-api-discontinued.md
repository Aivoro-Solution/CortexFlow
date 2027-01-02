---
title: "Fix n8n Google Custom Search API Discontinued Jan 1"
description: "Google Custom Search JSON API ended Jan 1, 2027, breaking n8n search workflows. Find customsearch/v1 calls and swap in a search API via one HTTP Request node."
date: 2027-01-01
category: automation
tags: ["n8n", "error-fix", "google", "search", "self-hosting"]
draft: false
featured: false
image: "/og/fix-n8n-google-custom-search-api-discontinued.webp"
---

Replace the dead Google endpoint with one HTTP Request node calling a search API: Google discontinued the Custom Search JSON API on January 1, 2027 — today — so every n8n workflow still calling `googleapis.com/customsearch/v1` is now broken, whether it uses an HTTP Request node or a community node wrapping that endpoint. There is no key, quota or billing fix that revives it; the repair is a provider swap, and the good news is your downstream nodes barely change, because `title`, `link` and `snippet` keep their names. This is the same retirement pattern as [the OpenAI models retiring in January and February 2027](/blog/fix-n8n-openai-models-retire-jan-feb-2027/): a dated shutdown, a scan to find every call site, then a mechanical swap.

Quick definitions: the **Custom Search JSON API** was Google's programmable search endpoint — you sent a query plus a search-engine ID (`cx`) and got JSON results back. A **search API** here means any provider that takes a query over HTTP and returns a results array. **Header Auth** is n8n's generic credential type that sends your API key in a request header instead of the URL.

## What broke, and why today?

Google's own documentation states the Custom Search JSON API is discontinued on January 1, 2027, that pricing applied only to existing customers until that date, and that the API is not available to new customers. So workflows that searched fine in December fail now without any change on your side — the symptom is a search step erroring or returning nothing where it used to return results.

For scale: the old terms were 100 free queries per day, then $5 per 1,000 queries, up to 10,000 per day. If your workflow's volume fit inside that envelope, almost any replacement search API will cover it; the work is rewiring, not re-architecting. See the [Google Custom Search overview](https://developers.google.com/custom-search/v1/overview) for the discontinuation notice itself.

![Fig 1 — The search press: a results envelope sits under a closed stamp gate — the January 1, 2027 discontinuation — while the lit orange replacement card waits in its slot. Notice the dial: it counts the old free tier, 100 queries a day, which no longer buys anything.](/figures/fix-n8n-google-custom-search-api-discontinued-search-press.svg)

## Which of my workflows call the dead endpoint?

Export every workflow and grep the JSON for `customsearch/v1` — that string appears in HTTP Request URLs and inside community nodes that wrap the endpoint, so one search finds both. On n8n Cloud, where you may not have CLI access, open your workflows and check HTTP Request nodes whose URL points at `googleapis.com` instead.

```bash
n8n export:workflow --all --output=all.json
grep -o 'customsearch/v1' all.json | wc -l
```

You should see a count of matching call sites; zero means this shutdown does not touch you. Keep the node names you find exactly as they are during the repair — renaming a node breaks every expression downstream that references it by name, turning a one-node fix into a workflow-wide hunt.

## Which replacement path fits my workflow?

It depends on what you were searching. If you only ever searched your own sites, Google's guidance points to Vertex AI Search, which covers up to 50 domains. If you searched the general web — competitor pages, news, research for an AI Agent — no Google product replaces that, and the fix is any search API behind a single HTTP Request node.

| Your old use | Replacement | Why |
|---|---|---|
| Search only your own sites (≤50 domains) | Vertex AI Search | Google's named successor for own-sites search |
| General web search | Any search API via one HTTP Request node | No Google equivalent; provider-agnostic swap |
| AI Agent web-search tool | HTTP Request tool node (below) | Same swap, `$fromAI` fills the query |

One honest limit: this guide is provider-agnostic on purpose. It does not rank search APIs or quote their prices, because those change faster than the mapping below — pick on your volume and region needs, then apply the same wiring.

## How do I swap in a search API step by step?

Rebuild the search step as one HTTP Request node: POST a JSON body of `{q, num, page}`, authenticate with a Header Auth credential so the key travels in a header rather than the URL, then Split Out the provider's results array and keep `title`, `link` and `snippet` per item. Everything downstream of that shape keeps working unchanged.

1. **Create a Header Auth credential** for your provider's key. Keys in URLs end up in execution logs and exported workflow JSON; headers do not.
2. **Set the node to POST** with a JSON body. Build the body with an expression that serializes an object, never string interpolation — a query containing a double quote breaks hand-built JSON:

```javascript
{{ JSON.stringify({ q: $json.query, num: 5 }) }}
```

3. **Map the old parameters** using the table below.
4. **Split Out the results array**, then keep `title`, `link` and `snippet` so downstream nodes see the shape they already expect.
5. **Turn on batching** — Items per Batch `1`, Batch Interval `1000` ms — so a loop over many queries does not trip the provider's rate limit. If you page through results, add a Remove Duplicates node keyed on `link`, because pages can overlap. Pagination has its own traps in n8n; if your loop misbehaves on empty pages, [the HTTP Request pagination 204 fix](/blog/fix-n8n-http-request-pagination-204-empty-response/) covers the manual-loop pattern.

| Google parameter | Replacement |
|---|---|
| GET query parameters | POST JSON body |
| `key` in the URL | Header Auth credential (key in header) |
| `cx` (search-engine ID) | Delete — no equivalent needed |
| `start` = 1, 11, 21… | `page` = `Math.floor((start - 1) / 10) + 1` |
| `gl=uk` | `gb` (ISO country code) |
| `items` array | Provider's results array (Split Out) |
| `title` / `link` / `snippet` | Same names — keep as-is |

For an AI Agent, use the HTTP Request node as a tool and let the model fill the query: set the body expression to `{{ JSON.stringify({ q: $fromAI('query', 'The search query'), num: 5 }) }}` so each tool call searches for what the agent actually asked.

## What has no replacement?

Four Google fields have no equivalent in a generic search API, and pretending otherwise wastes an afternoon: `pagemap` (structured page metadata), `displayLink`, `searchInformation.totalResults`, and image search. The `dateRestrict` and `siteSearch` parameters also do not carry over; the workaround for site restriction is putting `site:` in the query text itself — then verify the returned results really are restricted, because providers honor that operator unevenly.

If a downstream node reads `totalResults` to decide whether to continue paging, replace that logic with "stop when a page returns fewer results than `num`" — it needs no total count and works with every provider. If you track how your brand shows up in search and AI answers, our [AI Search Visibility Tracker template](/templates/ai-search-visibility-tracker/) runs that check weekly once your search step is alive again.

## How do I verify the fix worked?

Run the repaired workflow once with a query you know returns results, and confirm three things: the HTTP Request node returns a results array, Split Out produces one item per result with `title`, `link` and `snippet` populated, and the final downstream node produces the same output shape it did in December. Then press **Publish** — in n8n 2 and 3 the published version is what runs on schedule and webhook triggers, so an unpublished repair changes nothing in production.

Finally, retry the executions that failed since January 1. Because you kept the node name the same, expressions resolve as before and the retry replays cleanly through the new provider.

## How do I prevent the next shutdown surprise?

Put every external API your workflows depend on behind one node with a stable output shape — `title`, `link`, `snippet` here — so the next discontinuation is a one-node swap instead of a workflow rewrite. Keep keys in Header Auth credentials, never in URLs, and note each provider's deprecation notices somewhere you will actually see them; a shutdown date on a calendar with an owner beats discovering it from a failed execution.

## FAQ

### Can I get a new Google Custom Search API key or pay to keep it?

No. Google states the Custom Search JSON API was discontinued on January 1, 2027, pricing applied only to existing customers until that date, and it is not available to new customers. There is no billing tier or key that revives `customsearch/v1`; the only fix is moving the workflow to a replacement.

### Do community search nodes still work?

Only if they do not wrap Google's endpoint. Any community node that calls `googleapis.com/customsearch/v1` under the hood broke with the API itself, which is why the export-and-grep scan matters: it finds the endpoint string wherever it hides, including inside community node parameters.

### What replaces `cx` and `start` in the new request?

Nothing replaces `cx` — delete it; general search APIs do not use a search-engine ID. The old `start` offset (1, 11, 21…) becomes a page number: `Math.floor((start - 1) / 10) + 1`, so start 1 is page 1, start 11 is page 2, start 21 is page 3.

### My AI Agent used Google search as a tool. What changes?

Swap the tool for an HTTP Request tool node and let the model supply the query through `$fromAI('query', ...)` inside a `JSON.stringify` body expression. Keep the tool's name and its `title`/`link`/`snippet` output shape, and the agent's prompts and downstream parsing keep working unchanged.

## Key Takeaways

1. **Google discontinued the Custom Search JSON API on January 1, 2027** — every n8n workflow calling `customsearch/v1` is broken today, with no key or billing fix.
2. **Find call sites** with `n8n export:workflow --all` plus a grep for `customsearch/v1`; on Cloud, check HTTP Request nodes pointing at `googleapis.com`.
3. **Own-sites search** moves to Vertex AI Search (up to 50 domains); **general web search** moves to any search API behind one HTTP Request node — POST `{q, num, page}`, Header Auth credential, Split Out, keep `title`/`link`/`snippet`.
4. **`pagemap`, `displayLink`, `totalResults` and image search have no replacement** — use `site:` in the query as a workaround and verify the results.
5. **Press Publish after the repair** and retry the failed executions; keep the node name unchanged so expressions still resolve.

Next step: run the export-and-grep scan today, list every `customsearch/v1` call site, and rebuild the first one with the mapping table above before the next scheduled run fails.

Another January 1, 2027 cutoff hit a different channel the same day: [WhatsApp messages from Indian businesses stopped where billing is not in INR](/blog/fix-n8n-whatsapp-india-inr-billing-messages-stopped/) — same dated-shutdown pattern, same one-node check to diagnose it.
