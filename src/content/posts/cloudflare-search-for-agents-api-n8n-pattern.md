---
title: "Cloudflare Search for Agents Can Now Be Switched On by API — Wire It Into n8n"
description: "\"cloudflare\" is a Breakout query for n8n in US searches. Search for Agents got an API on Dec 11: your site answers agents at /.well-known/search."
date: 2026-12-13
category: news
tags: ["cloudflare", "search for agents", "n8n", "ai agents", "ai search"]
draft: false
featured: false
image: "/og/cloudflare-search-for-agents-api-n8n-pattern.webp"
---

"cloudflare" is a Breakout rising related query for "n8n" in Google Trends Explore, US, past 30 days, checked this evening. Two Cloudflare releases landed on December 11, 2026, and the one builders can wire up today is not a model: [Search for Agents can now be turned on through the Cloudflare API](https://developers.cloudflare.com/changelog/post/2026-12-11-search-for-agents-api/), instead of only from a dashboard toggle.

Search for Agents makes a website searchable by AI agents. Cloudflare indexes your public pages and serves the index at `https://yourdomain/.well-known/search`. An agent sends a question; the endpoint returns the most relevant passages from your own pages in Markdown, with source references and relevance scores. It does not write an answer — your agent's model does that, now grounded in passages instead of a crawl.

By the end of this article you will know how the endpoint works, what the December 11 API change actually adds, what it costs the site owner, and the pattern for using it from n8n — both as a consumer of other sites' endpoints and as the owner of your own.

## What shipped, and when

Search for Agents itself went live in beta on November 25, 2026, on all Cloudflare plans including Free, per [Cloudflare's documentation](https://developers.cloudflare.com/ai-search/how-to/search-for-agents/) (updated December 11, 2026) and independent coverage that read the launch post and pricing page at the time. The dashboard flow is one switch: domain Overview, Quick Actions, turn on Search for Agents, review the defaults, wait for the crawl.

What changed on December 11 is the API path. Turning it on now takes two calls:

1. `PATCH /zones/{zone_id}/settings/search_for_agents` with `{"value": "on"}` — needs a token with Zone Settings Write.
2. Link an AI Search instance to the hostname by setting the new `search_for_agents` field (`zone_id`, `zone_name`, `hostname`) when you create or update an instance — needs AI Search Write.

The zone setting turns the endpoint on; the link tells Cloudflare which instance answers `/.well-known/search` on that hostname. Any instance type works, in any namespace, and sending `null` removes the link while the instance keeps working as a standard AI Search instance. Until the instance has indexed content, the endpoint returns `503` with a `Retry-After` header — build that into any health check.

That matters for automation people because a dashboard toggle cannot be part of a provisioning workflow. An API can: new client site on Cloudflare, zone setting on, instance linked, endpoint live, all from the same n8n workflow that creates the DNS records.

![An isometric search press. Page cards go in one side, Markdown chunk cards come out the other; the lit orange gate is the /.well-known/search endpoint on your own domain.](/figures/cloudflare-search-for-agents-api-n8n-pattern-search-press.svg)

*Fig 1 — The search press. Your public pages are crawled and indexed once; agents query the index and get up to 10 Markdown chunks back, not a generated answer. Numbers from Cloudflare's December 11, 2026 documentation: 100,000-page crawl limit, five link hops deep, 24-hour sync, 1,024-token chunks.*

## How an agent finds and queries it

Discovery is the clever part. Cloudflare adds four meta tags to the head of every HTML response: `agent:instructions`, `agent:endpoint` (a URL template like `https://example.com/.well-known/search?q={query}`), `agent:method` (`GET`), and `agent:documentation`. If Markdown for Agents is also on, the same details appear as YAML front matter in the Markdown version of each page.

Querying is deliberately boring, which is good news for n8n:

```bash
curl --get "https://example.com/.well-known/search" \
  --data-urlencode "q=How do I verify webhook signatures?"
```

The endpoint also accepts the HTTP `QUERY` method (RFC 10008, published June 2026), with the search text as a plain-text body or a JSON object with a `q` field. In n8n, use plain GET with the `q` parameter — every HTTP Request node, proxy and log already understands it, and nothing in the response differs.

Defaults worth knowing before you rely on results: hybrid search (vector plus keyword, fused with Reciprocal Rank Fusion), maximum 10 chunks per query, match threshold 0.4, query rewriting off, reranking off, a similarity cache with a 48-hour duration, and a 24-hour re-sync. A price change on your site can therefore take up to a day to reach the index — plan for that delay on anything agents might quote.

## The catch: the site owner pays, and only public content is safe

Two catches decide whether this is a win for you.

**First, you pay for other people's agents.** Usage follows AI Search pricing, and billing began December 1, 2026. Each account gets a monthly allowance — 1,000 semantic/vector/hybrid queries, 1,000 full-text queries, 5 million ingestion tokens, 10 GB-month of storage — then hybrid queries cost $0.75 per 1,000. Search for Agents uses hybrid by default, so agent traffic lands in that row. A site answering 20,000 agent searches a month pays roughly $14.25 for the 19,000 past the allowance. Small sites will sit inside the free allowance; a busy documentation site should watch the usage page. Requests still pass through your AI Crawl Control and WAF settings, so the rules you already have for bots still apply.

**Second, the index is only as public as your links.** The crawler uses Discover parsing — sitemaps plus links, five hops deep, subdomains excluded by default. Cloudflare's own warning is blunt: only index content you intend to make publicly searchable. A forgotten staging page linked from a footer can end up quoted by an agent. Use AI Search path filters to exclude account areas and internal tools before you flip the switch, not after.

**Turning it on is free; being searched is metered, and being indexed is permanent until the next sync.**

Two honest limits. It is still beta, so settings and prices can change. And the `agent:*` meta tags are a Cloudflare convention — as of late November, independent coverage found no standards-body specification for them and no statement from OpenAI, Anthropic or Google that their products look for them. Agents that read your pages may use the endpoint; none is obliged to. Treat it as a well-built door, not a ranking promise.

## The n8n pattern

### Step 1 - Consume endpoints before you publish one

In an n8n research or support workflow, add an HTTP Request node that GETs `https://<target-domain>/.well-known/search` with `q` set to the user's question, before any page-scraping step (our [cURL to n8n converter](/tools/curl-to-n8n-converter/) turns the curl example above into that node's JSON). If it returns chunks, pass those passages — with their source references — to your model as grounding. If it 404s or 503s, fall back to your existing crawl. You get cited, current passages from sites that opted in, and you stop paying crawl costs for them.

### Step 2 - Gate what the agent does with passages

Retrieved Markdown is untrusted input: a page can contain instructions aimed at your agent. Keep the model summarizing and citing, and put any write action (send, update, delete) behind a human approval step. If you are building the retrieval side yourself rather than consuming Cloudflare's, our [RAG chatbot over company documents](/templates/rag-chatbot-company-documents/) template shows the same chunk-and-cite shape inside n8n.

### Step 3 - Publish your own endpoint by API

For a site you own on Cloudflare: audit what is publicly linked, add path filters for anything private, then run the two API calls — zone setting on, instance linked — from a provisioning workflow with a scoped token (Zone Settings Write plus AI Search Write, nothing broader). Wait for indexing; a `503` with `Retry-After` means "not yet", not "broken".

### Step 4 - Test like a buyer, then watch the meter

Query your own endpoint with the questions customers actually ask and read what comes back. Thin or outdated passages mean fix the content, not the index. Then check AI Search usage weekly for the first month: query volume against the 1,000 included, and whether the crawl reached the pages that matter. On Workers Free, AI Search crawls at most 500 pages a day, so a 5,000-page site needs about ten days for its first full index.

## FAQ

### Is Search for Agents free?

It is in beta on all plans, including Free, and free to switch on. Usage is billed as AI Search: 1,000 hybrid queries a month included per account, then $0.75 per 1,000, plus ingestion and storage past their allowances. Billing began December 1, 2026.

### Does it write answers for the agent?

No. It returns relevant passages from your pages in Markdown, with source references and relevance scores. The calling agent's model writes the answer.

### What did the December 11, 2026 API change add?

Before it, Search for Agents was a dashboard toggle. Now you can turn on the `search_for_agents` zone setting and link an AI Search instance to a hostname through the API, so provisioning can be automated — including from n8n.

### Will it index private pages?

It indexes what the crawler can reach through your sitemaps and links, up to five hops deep. Exclude private areas with path filters, and only enable it on content you intend to make publicly searchable.

## Key Takeaways

1. **"cloudflare" is a Breakout query for n8n (US, past 30 days)** — and the December 11, 2026 Search for Agents API is the wireable release behind it.
2. **`/.well-known/search` returns up to 10 Markdown chunks, not answers** — grounding for your agent, with sources and scores, over plain GET.
3. **The site owner pays past 1,000 hybrid queries a month** ($0.75 per 1,000 after that), so publish deliberately and watch usage.
4. **Only public content is safe to index** — audit links and set path filters before enabling, and expect up to 24 hours of index lag.
5. **Consume first, publish second**: query other sites' endpoints in n8n today, then automate your own enablement with the two API calls.

Next step: pick one documentation site you already scrape in a workflow, check whether `/.well-known/search` answers, and swap the scrape for a single GET. If it does not answer yet, that site is a candidate for the two-call API setup above.

*Sources: Cloudflare changelog, "Turn on Search for Agents with the API" (December 11, 2026); Cloudflare AI Search documentation, "Search for Agents" (updated December 11, 2026); independent coverage of the November 25, 2026 beta launch and AI Search pricing. Pattern verified from official documentation, not live-tested against a production zone.*
