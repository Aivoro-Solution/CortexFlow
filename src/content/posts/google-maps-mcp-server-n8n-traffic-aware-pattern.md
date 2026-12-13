---
title: "Google Maps MCP Server Went GA — Wire It Into n8n Without the Empty-Road Drive Time"
description: "\"google maps mcp server\" is up 600% in US searches. Six hosted tools, two pricing tiers, one parameter that decides if drive times include traffic."
date: 2026-12-13
category: news
tags: ["google maps", "mcp server", "n8n", "ai agents", "maps grounding"]
draft: false
featured: false
image: "/og/google-maps-mcp-server-n8n-traffic-aware-pattern.webp"
---

"google maps mcp server" is a +600% rising related query for "MCP server" in Google Trends Explore, US, past 7 days, checked this morning. The searches point at a real launch: Google Maps Platform's hosted MCP server — Maps Experience agent tools, formerly Maps Grounding Lite — reached general availability on December 3, 2026, after the allowlist came off in November.

MCP (Model Context Protocol) is the open standard that lets an AI model call external tools. Here the tool host is Google itself: one hosted endpoint, `https://mapstools.googleapis.com/mcp`, streamable HTTP, your API key in an `X-Goog-Api-Key` header. No server to run, no Places and Routes APIs to wrap by hand.

By the end of this article you will know the six tools, the one parameter that silently decides whether a drive time includes traffic, how one option flips a call into the dearer pricing tier, and the five-step pattern for wiring it into an n8n agent without shipping the empty-road number to a customer.

## What actually shipped

[Google's agent-tools page](https://mapsplatform.google.com/maps-products/agent-tools/) describes Maps Experience agent tools as a hosted MCP service connecting any MCP-compatible model or agent framework to Google Maps places, routes and environmental conditions — weather, air quality and pollen — covering 300M+ businesses and places. Places UI Kit visualizations are included in the price when you use the agentic data visualization token; the separate Maps Agentic UI Toolkit is still experimental and billed separately.

The six tools, confirmed in hands-on testing published December 8, 2026:

| Tool | What it does |
| --- | --- |
| `search_places` | Natural-language place search with AI summaries, Place IDs, coordinates, ratings, hours and Maps links |
| `lookup_weather` | Weather, air quality and pollen — current, hourly and daily |
| `compute_routes` | Driving, cycling, walking and transit routes: distance and duration |
| `search_along_route` | Stops along a route, with detour distance and duration |
| `resolve_names` | Place names to Place IDs (free) |
| `resolve_maps_urls` | Google Maps URLs to canonical Place IDs |

Setup is short: enable the Maps Experience agent tools API (`mapstools.googleapis.com`) in a billing-enabled Google Cloud project, create an API key restricted to that API, and pass it in the header. OAuth 2.0 with the `maps-platform.mapstools` scope is the alternative for short-lived credentials. Quota is 300 queries a minute per tool per project — generous for an agent workflow, not a reason to loop carelessly.

Do not confuse this with Maps Platform Code Assist, a separate experimental MCP server that grounds coding assistants in Maps documentation. That one answers questions about the SDK; this one answers questions about the world.

![An isometric route press. Place cards travel on a conveyor under a press; the lit orange lever is the traffic-aware routing switch that must be set or the departure time is ignored, and the lit gate is the Pro pricing tier one option flips a call into.](/figures/google-maps-mcp-server-n8n-traffic-aware-pattern-route-press.svg)

*Fig 1 — The route press. Place cards pass under the press; the lit lever is the traffic-aware switch you must set explicitly, and the lit gate is the Pro tier. Numbers from the December 3, 2026 GA and December 8 hands-on testing: 6 tools, a 24-minute default drive time against 40 minutes traffic-aware on the same 8 AM route.*

## The catch: departure time is ignored by default

This is the finding that matters, from independent hands-on testing across seven models published December 8, 2026. `compute_routes` accepts a `departureTime` — and ignores it unless `routingPreference` is set to `ROUTING_PREFERENCE_TRAFFIC_AWARE_OPTIMAL`.

The measured example: Auckland Airport to the Sky Tower, leaving 8 AM on a Tuesday, returned 1,445 seconds (24 minutes) without the flag and 2,400 seconds (40 minutes) with it. At 5:25 PM the gap widened: 25 minutes default against 47 traffic-aware. Swept across the day, the default stayed flat at about 25 minutes whatever hour was requested, while the traffic-aware figure climbed from 24 minutes at 5 AM to a 45-minute peak at 5 PM.

**Ask for traffic, or get the empty-road time — and nothing in the response warns you which one you got.**

The model test shows why this bites in practice. Given six questions and the six tools, four of seven models passed everything. The failures clustered on the 8 AM drive: two frontier models called the route tool without the traffic option, received the 24-minute figure, and told the user it was the no-traffic time. The tool worked; the parameter choice was the bug. If your n8n agent lets the model decide the routing preference from a vague system prompt, expect the same failure at some rate.

Two smaller traps from the same testing. A bare place query like "Ponsonby" returned a place of that name in Los Angeles — name the city in the query. And Essentials place summaries already include ratings and opening hours, so Pro is not required for the basics; one early run did report a pharmacy closed while its listed hours ran another 35 minutes, a single unreproduced observation worth knowing about before you quote "open now" to a customer.

## Two tiers, and one option flips the call

Calls bill automatically into one of two SKUs on the same endpoint:

| Tier | Free per month | Then | What triggers it |
| --- | --- | --- | --- |
| Essentials | 10,000 | $7 per 1,000 | Basic place search (up to 5 results), standard weather, non-traffic routing |
| Pro | 5,000 | $14 per 1,000 | `search_along_route`, page size above 5, extended review details, traffic-aware routing, pollen and historical air quality |

Name resolution is free. The correct 8 AM drive time sits in the dearer tier — traffic-aware routing is a Pro feature. That is still cheap per call, but it means a model that helpfully asks for 10 results and extended details on every lookup doubles your unit cost without asking you. Cap the parameters in the workflow, not in the prompt.

Latency from the same testing (medians, ten calls per tool): `compute_routes` 0.28s, `lookup_weather` 0.14–0.17s, `resolve_names` 0.09s, `search_places` 1.15–1.46s, `search_along_route` 1.49s. Search is the slow one; everything else returns in under a third of a second.

The other cost is tokens. Six detailed tool schemas ride along on every request: measured overhead was roughly 11K–20K input tokens per request depending on the model, against 100–290 tokens without tools. In a long n8n agent loop that pays again on every turn, so attach the Maps tools only to the agent step that needs geography.

## The terms are part of the design

Google attaches two conditions. Attribution: each place carries sources, and when you show a result, the Google Maps source must follow the generated text it supports, with a link to the place, within one user interaction. Model use: Maps content must not be cached by, stored by, or used to improve the model, and the tools must not be paired with a model that trains on its inputs. Checking your model provider's retention terms is your job — the December 8 tester explicitly did not verify each provider, so that benchmark is not a compliance claim, and neither is this article.

For an n8n builder the practical reading: keep the source link in the message your workflow sends, do not write Maps results into a long-term memory store or training set, and pick a model endpoint whose terms you have actually read.

## The five-step pattern for n8n

### Step 1 - Create a restricted key and prove the endpoint

In Google Cloud, enable the Maps Experience agent tools API on a billing-enabled project and create an API key restricted to that API only. Then prove the endpoint answers before you build anything on it:

```bash
curl -s https://mapstools.googleapis.com/mcp \
  -H "X-Goog-Api-Key: $GOOGLE_MAPS_EXPERIENCE_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

You should see the six tool definitions come back. If you get a permission error, the API is not enabled on that project or the key restriction excludes it — fix that here, not inside the workflow.

### Step 2 - Attach it to the agent as an MCP client tool

In n8n, add the MCP Client Tool to your AI Agent node, point it at `https://mapstools.googleapis.com/mcp` with streamable HTTP transport, and send the key as the `X-Goog-Api-Key` header from an n8n credential — never as a literal in the node. Select only the tools the workflow needs; a leave-time assistant needs `compute_routes` and `resolve_names`, not all six schemas taxing every turn.

### Step 3 - Pin the traffic-aware parameter outside the model

Do not leave `routingPreference` to the model's discretion. State it in the system prompt as a hard rule and verify it in testing:

```text
For any drive-time question, call compute_routes with
routingPreference = ROUTING_PREFERENCE_TRAFFIC_AWARE_OPTIMAL
and the user's departureTime. Never report a drive time from a
call made without the traffic-aware preference.
```

Then run the acceptance test the December 8 results suggest: ask for the same route at 5 AM and 5 PM. You should see two different numbers. If they match, the flag is not being set and every answer is the empty-road figure.

### Step 4 - Cap the Pro triggers and gate the outbound message

Decide your tier policy in the workflow: page size at or below 5 and no extended details unless the use case pays for them, traffic-aware routing always on for drive times. Before the answer leaves — a WhatsApp reply, an email, a booking confirmation — put a check in front of it: the message must carry the Google Maps source link for any place it names, and any drive time must come from a traffic-aware call. Our [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) is the approval-gate shape for exactly this outbound step: the agent drafts, the gate verifies, then the message sends.

### Step 5 - Log the call, the tier and the receipt

Record which tool was called, with which parameters, and what came back. That log is how you catch a model quietly requesting Pro options on every lookup, and it is your evidence if a customer disputes a drive time you quoted. Review it weekly against the free caps: 10,000 Essentials and 5,000 Pro calls a month cover a lot of agent traffic before the $7/$14 per-thousand pricing starts.

## What is still unproven

Honest limits. The GA facts — endpoint, six tools, tiers, quota — come from Google's own page and corroborating December reporting. The traffic-parameter behavior, latencies and model pass rates come from one independent tester's Auckland-only run: six questions, one run per model, December 8, 2026. That is a strong signal, not a guarantee for your city or your model. Walking routes were in beta in that testing, the Agentic UI Toolkit is experimental, and the visualization token is in preview.

This pattern is verified from official documentation and dated hands-on reporting, not live-tested in our own n8n instance. Run the 5 AM / 5 PM acceptance test in Step 3 on your own routes before a customer sees a number.

## FAQ

### Is the Google Maps MCP server free?

Partly. Essentials includes 10,000 free calls a month, then $7 per 1,000; Pro includes 5,000 free, then $14 per 1,000; name resolution is free. You still need a billing-enabled Google Cloud project and a restricted API key.

### Why did my agent return the same drive time at rush hour?

Because `compute_routes` ignores `departureTime` unless `routingPreference` is `ROUTING_PREFERENCE_TRAFFIC_AWARE_OPTIMAL`. Without it you get the empty-road figure — measured at 24 minutes against 40 traffic-aware on one 8 AM route.

### Can I use it with a non-Gemini model in n8n?

Yes — that is the point of the MCP endpoint. Gemini's own Grounding with Google Maps costs the same $14 per 1,000 as the Pro tier and only works with Gemini; the hosted MCP server works with any MCP-compatible model, subject to the terms on attribution and model training.

### What should I not store?

Maps content must not be cached by, stored by, or used to improve the model. Keep results in the conversation and your call log, show the Google Maps source link with the answer, and keep place data out of long-term memory and training sets.

## Key Takeaways

1. **Google's hosted Maps MCP server is GA** — six tools at `mapstools.googleapis.com/mcp`, API key in a header, 300 queries a minute per tool.
2. **The departure time is ignored without the traffic-aware flag** — 24 minutes default against 40 traffic-aware on the same 8 AM route, with no warning in the response.
3. **One option flips the pricing tier** — traffic-aware routing, `search_along_route`, larger page sizes and extended details bill as Pro ($14/1,000 after 5,000 free) instead of Essentials ($7/1,000 after 10,000 free).
4. **Pin parameters in the workflow, not the prompt** — cap page size, force the routing preference, and run a 5 AM vs 5 PM acceptance test before shipping.
5. **Attribution and no-storage are design constraints** — source link in every outbound answer, Maps content out of memory and training data.

Next step: create the restricted key, run the `tools/list` proof in Step 1, and attach only `compute_routes` plus `resolve_names` to one n8n agent. Ask it for a 5 AM and a 5 PM drive time on a route you know — if the numbers differ, you have the real server; if they match, you have the empty road.
