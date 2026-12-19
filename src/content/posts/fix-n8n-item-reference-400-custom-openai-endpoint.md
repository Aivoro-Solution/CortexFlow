---
title: "Fix n8n \"Unsupported Responses API input item type: 'item_reference'\" on Custom OpenAI Endpoints"
description: "Second message fails with a 400 item_reference error on Ollama, vLLM, or LiteLLM? The cause is store:true replay. Here is the verified fix."
date: 2026-12-04
category: automation
tags: ["n8n", "ai-agents", "error-fix", "openai", "litellm"]
draft: false
featured: false
image: "/og/fix-n8n-item-reference-400-custom-openai-endpoint.webp"
---

Your n8n Agent answers the first message perfectly — then the second message in the same conversation dies with a 400 about `item_reference`. Nothing changed between the two messages: same credential, same model, same endpoint. This is a confirmed n8n bug on custom OpenAI-compatible endpoints (GitHub issues #40392 and #42073), and it is fixed in n8n 2.46.0. By the end of this post you will know why only the second turn fails, how to upgrade past it, and the workaround that keeps older versions working.

Quick definitions: a **custom OpenAI endpoint** is any API that speaks OpenAI's HTTP format but is not OpenAI itself — Ollama, vLLM, LiteLLM, NVIDIA NIM, Moonshot. The **Responses API** is OpenAI's newer stateful route (`/responses`); the older **Chat Completions API** (`/chat/completions`) is stateless. An **item_reference** is an ID pointing at a response item the server stored earlier — only a server that actually stored it can resolve that ID.

## The symptom: first turn works, every later turn fails

The pattern is exact. A standalone Agent using an OpenAI credential with a custom base URL — or the n8n Assistant configured with `N8N_INSTANCE_AI_MODEL=openai/<model>` and `N8N_INSTANCE_AI_MODEL_URL` — handles the first message, then fails after the first tool call or on the second turn, and every later turn in that thread fails too. Depending on the endpoint, the error reads:

```
input[2]: unknown input item type: "item_reference"
```

or:

```
400 Unsupported Responses API input item type: 'item_reference'
```

The first wording shows up against Ollama, vLLM, and LiteLLM; the second against partial Responses implementations such as Moonshot and vLLM on Modal. The bug started in n8n 2.40.0.

## The root cause: n8n replays history as references to storage the proxy never kept

For a custom base URL, n8n's agent runtime first tries the Responses API and only falls back to Chat Completions when the endpoint has no `/responses` route at all. Ollama, vLLM, LiteLLM, and NIM all serve `/responses`, so n8n stays on that route.

The AI SDK then defaults to `store: true`. In that mode it does not resend your conversation history — it sends earlier model output as `item_reference` items, IDs that only resolve if the server stored the earlier response. Those proxies serve `/responses` but do not store items, so they reject the reference with a 400.

Two details make this nastier than it looks. First, n8n already stores and replays the full history itself, so server-side storage was never needed — the reference is pure overhead. Second, n8n deliberately does not fall back to Chat Completions on this error: the model has already run on `/responses`, and a retry would generate the answer a second time.

## Step 1 - Upgrade to n8n 2.46.0 or later

The fix shipped in PR #42158, merged October 26, 2026, and first released in n8n 2.46.0 (verified against the release tags; the 2.45.x line does not contain it). Responses calls to an auto-detected custom endpoint now default to `store: false`, so the SDK sends the full conversation history inline and no `item_reference` items ever reach your proxy.

Two behaviors stay unchanged, on purpose: the official OpenAI URL keeps its defaults, and a `store` value your call sets explicitly still wins. The Assistant gets the same fix because it builds its model with the same factory, so an `openai/` model with `N8N_INSTANCE_AI_MODEL_URL` pointing at Ollama is covered too.

If you configured the Assistant through the UI's "Self-hosted or OpenAI-compatible endpoint" option, an earlier fix applies as well: PR #40439 (merged October 7, 2026) builds an OpenAI credential with a non-OpenAI base URL as a `custom/` model, which uses the Chat Completions adapter. Note the trade-off there — a credential pointing at a proxy in front of real OpenAI now uses Chat Completions in the Assistant, not the Responses API.

## Step 2 - Workaround on older versions: force Chat Completions

If you cannot upgrade yet, route around the Responses path entirely.

For the **Assistant**, configure it through the container environment with the `custom/` provider, which already uses Chat Completions:

```bash
N8N_INSTANCE_AI_MODEL=custom/<your-model>
N8N_INSTANCE_AI_MODEL_URL=<your-endpoint-base-url>
N8N_INSTANCE_AI_MODEL_API_KEY=<your-key>
```

Recreate the container after changing these, then start a new conversation — existing threads carry the poisoned replay state.

For a **workflow agent**, use the classic AI Agent node with an OpenAI Chat Model sub-node pointed at your endpoint, and turn the **Use Responses API** option off. That forces `/chat/completions`, which has no stored-item concept and therefore no `item_reference` to reject.

## Step 3 - Verify with a two-turn conversation

One message proves nothing — the first turn always worked. Verify with two:

1. Open your Agent (or the Assistant) and send a first message that triggers a tool call, or simply ask a question.
2. Send a second message in the same conversation. Before the fix, this is where the 400 appears. After it, the reply arrives normally.
3. If you have proxy logs (LiteLLM makes this easy), confirm the second request carries `"store": false` and contains no `item_reference` items.

## Prevent it next time

- **Test the second turn, not the first**, whenever you change an endpoint, credential, or model. This entire bug class hides behind a successful first message.
- **Keep n8n current on agent-heavy instances.** The agent runtime's endpoint handling changed several times across 2.40–2.46; two of those changes were fixes for exactly this failure shape.
- **Know which route your proxy really serves.** "OpenAI-compatible" often means Chat Completions only, sometimes a partial Responses API without storage. The partial case is the dangerous one: it accepts the first request and breaks the second.

Two neighboring failures look similar but are different bugs: if the Assistant fails on the *first* message with a `reasoning_effort` 400, see [Fix n8n Assistant 400 "Function tools with reasoning_effort are not supported"](/blog/fix-n8n-assistant-reasoning-effort-openai-compatible/). If Agent Builder preview rejects a `get_environment` schema, see [Fix n8n Agent Builder Failing with Custom OpenAI-Compatible Endpoints](/blog/fix-n8n-agent-builder-openai-compatible-endpoint/). On the MCP side of the same agent stack, a modern-only server can block you before any model call happens at all — see [the MCP Client 'Could not load list' fix for unsupported protocol version 2026-07-28](/blog/fix-n8n-mcp-client-unsupported-protocol-version-2026-07-28/).

## Key Takeaways

1. **The 400 is a replay bug, not a model bug** — `store: true` makes n8n reference server-side storage that Ollama, vLLM, LiteLLM, and NIM never kept.
2. **Upgrade to n8n 2.46.0+** — PR #42158 defaults custom endpoints to `store: false` and sends history inline.
3. **On older versions, force Chat Completions** — `custom/` provider for the Assistant, Use Responses API off for workflow agents.
4. **Always verify with a second message** — first-turn success is exactly how this bug hides.

## FAQ

### Why does the first message always work?

The first request contains no earlier model output, so there is nothing to replay as an `item_reference`. The failure needs a second turn — or a tool call, which creates output that the next request must replay.

### Will `store: false` break reasoning models behind my proxy?

No. `store: false` keeps the Responses route; it only changes how history is sent. That is precisely why the fix uses it instead of forcing Chat Completions: proxies in front of real OpenAI still get `/responses`, which reasoning models with tools require.

### My endpoint has no `/responses` route at all. Am I affected?

No. When the route is missing, n8n falls back to Chat Completions and the bug never triggers. You are only affected when the endpoint serves `/responses` without storing items.
