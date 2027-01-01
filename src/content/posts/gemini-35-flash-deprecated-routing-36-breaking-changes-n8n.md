---
title: "Gemini 3.5 Flash Is Deprecated: Fix 3 Breaking Changes"
description: "Gemini 3.5 Flash calls now route to 3.6 Flash. Fix prefilled-turn 400s, ignored temperature settings, and malformed tool calls in n8n."
date: 2027-01-01
category: news
tags: ["gemini", "google", "ai-agents", "n8n", "migration"]
draft: false
featured: false
image: "/og/gemini-35-flash-deprecated-routing-36-breaking-changes-n8n.webp"
---

Gemini 3.5 Flash is not a new release — it shipped on May 19, 2026, and Google now lists `gemini-3.5-flash` as deprecated, with API requests automatically routed to `gemini-3.6-flash`. If your n8n workflow or app still calls the old model string, you are already running on a different model, and three breaking changes can fail calls or silently change output. Searches for "gemini 3.5 flash release" were the top Breakout rising query for "Gemini" in the US over the past 7 days in Google Trends this morning, which suggests plenty of builders are hitting this cold.

Automatic routing means the endpoint stays alive but a newer model answers. That is convenient right up until the newer model's rules reject your request shape — and Google's own deprecations page now spells out exactly where that happens.

## Is Gemini 3.5 Flash new, and what changed?

No — the release was May 19, 2026, and the fresh event is a documentation clarification. Google's [Gemini API deprecations page](https://ai.google.dev/gemini-api/docs/deprecations) (read January 1, 2027) lists `gemini-3.5-flash` with a May 19, 2026 release date, no shutdown date (shown as N/A), and `gemini-3.6-flash` as the recommended replacement, adding that the model is deprecated, no longer available in Google AI Studio, and that the endpoint stays active while automatically routing requests to 3.6 Flash. A docs-change tracker, [AI Docs Watch](https://docswatch.stevetoth.ai/gemini/gemini-api-deprecations/2026-12-29/), caught the page gaining the explicit three-breaking-changes wording between December 28 and 29, 2026; before that, the page only said requests route to 3.6 Flash, without naming the consequences. The same table shows 3.6 Flash itself released July 21, 2026 with no shutdown date announced, so this is a stable target to migrate to deliberately rather than inherit by accident.

![Fig 1 — The routing press: request cards addressed to the old model ride a conveyor into a diverter press that switches them onto the 3.6 track. Three reject gates stand for the three breaking changes — a prefilled model turn returning HTTP 400, sampling settings silently ignored, and raw structured text before a tool call ending in MALFORMED_FUNCTION_CALL. Notice the switch happens inside the press, not in your code: the model string you send no longer decides which model answers.](/figures/gemini-35-flash-deprecated-routing-36-breaking-changes-n8n-routing-press.svg)

## What are the three breaking changes?

The three changes are a hard failure, a silent behavior change, and an intermittent tool-calling failure — in that order of visibility. Google lists them on the deprecations page, and its [What's new in Gemini 3.6 Flash guide](https://aistudio.google.com/docs/whats-new-gemini-3.6?hl=tr) (read January 1, 2027) gives the migration detail behind each one.

| # | What your code does | What happens on 3.6 Flash | Fix |
|---|---|---|---|
| 1 | Ends the request with a `model` turn (a prefilled assistant reply, or a model turn plus an empty user turn) | HTTP `400` error, every time | Move the steering text into a system instruction or structured output |
| 2 | Sets `temperature`, `top_p` or `top_k` | In-range values silently ignored with HTTP `200` and no warning; out-of-range values and Interactions API `top_k` return `400` | Remove the parameters; control determinism with system instructions and schemas |
| 3 | Requires raw XML/YAML text before a tool call | Can end with a `MALFORMED_FUNCTION_CALL` finish reason (or `malformed_tool_call` in the Interactions API) | Move structured text into tool arguments or after the call; log the finish reason |

Change 2 is the dangerous one. A 400 at least announces itself in your execution log; a silently ignored `temperature: 0` does not. Workflows that relied on low temperature for stable extraction or classification are now running at the model's defaults while the config still looks correct — the same class of silent-boundary problem as [OpenCode 2.7 moving a permission rule under existing configs](/blog/opencode-27-agent-permissions-n8n-audit-pattern/), where the file you wrote stopped meaning what it used to mean.

## How do I fix a prefilled model turn?

Replace the prefill with an instruction, because prefilled model turns — where you start the assistant's reply yourself to force a format — are no longer supported. Google's guide is explicit: if the last non-empty turn in the request is a `model` turn, the API returns a `400`. The old pattern looked like this:

```json
{
  "contents": [
    {"role": "user", "parts": [{"text": "Translate 'Hello world' to Spanish."}]},
    {"role": "model", "parts": [{"text": "Translation:"}]}
  ]
}
```

The migration Google recommends is a system instruction that states the output rule, or structured outputs when you need a guaranteed shape:

```python
interaction = client.interactions.create(
    model="gemini-3.6-flash",
    input="Translate 'Hello world' to Spanish.",
    system_instruction="Output only the translation without introductory text.",
)
```

In n8n, the equivalent audit is mechanical: search your workflows for HTTP Request nodes and Google Gemini Chat Model nodes still pointing at `gemini-3.5-flash`, and for any prompt template that ends with an assistant-style prefix your workflow appends. Change the model string to `gemini-3.6-flash` on purpose — deliberate beats inherited — then re-run one known input per workflow and compare against the last good output. Our [OpenAI Model Shutdown Auditor template](/templates/openai-model-shutdown-auditor/) applies the same inventory-first discipline to model retirements generally; the checklist shape transfers even though the vendor differs.

## What replaces temperature, top_p and top_k?

System instructions and structured schemas replace sampling controls, because Google deprecated `temperature`, `top_p` and `top_k` starting with 3.6 Flash and 3.5 Flash-Lite, and says the changes apply to all future Gemini releases. The Interactions API silently ignores in-range `temperature` and `top_p` with a `200` and no warning; passing `top_k` or out-of-range values returns `400`, and future models may return `400` for any custom value. Google's instruction is blunt: remove these parameters from all requests.

Practically, that means three edits. First, delete the parameters rather than zeroing them — a parameter that is ignored today and rejected tomorrow is a scheduled outage. Second, move whatever the parameter was doing into the prompt: if `temperature: 0` was buying you terse, repeatable extraction, say so in the system instruction and enforce the shape with a JSON schema, which is a stronger guarantee than a sampling knob ever was. Third, re-check output quality on your existing prompts, because outputs may already have shifted since routing began — compare a handful of recent executions against outputs from before mid-December. While you are in there, Google's checklist also says to remove `candidate_count` (unsupported in Gemini 3 and later) and replace `thinking_budget` with `thinking_level` (`"medium"` or `"high"`).

This is the second silent-default shift in the Gemini line worth internalizing: [Gemini Helium's routing story](/blog/gemini-helium-parallel-subagents-n8n-routing-pattern/) was about choosing thinking levels per job on purpose. The principle is identical — the settings that matter should be ones you set explicitly and can verify, not defaults a vendor swap can move under you.

## Why do tool calls fail with MALFORMED_FUNCTION_CALL?

Because prompts that demand raw structured text immediately before a tool call can now produce a malformed call instead of a result. Google states this directly on the deprecations page: prompts requiring raw XML or YAML before tool calls can trigger a `MALFORMED_FUNCTION_CALL` finish reason, or a `malformed_tool_call` error in the Interactions API. Agent workflows are the exposed ones — a common pattern asks the model to emit a plan in YAML, then call a tool — and the failure is intermittent, which makes it look like flakiness rather than a migration issue.

The fix has two parts. Move the structured text into the tool arguments themselves, or into a step after the call returns, so nothing raw precedes the function call. And log the finish reason on every agent execution in n8n, with an alert or a retry-with-repair branch when `MALFORMED_FUNCTION_CALL` appears; an intermittent failure you do not count is one you will debug from user complaints. If your agent runs inside a hosted runtime rather than your own workflow, the same logging discipline applies — see how we wired [Google AI Studio Managed Agents into n8n](/blog/google-ai-studio-managed-agents-n8n-sandbox-pattern/) with the gate and the receipt kept on the n8n side.

## What should I check this week?

Run a four-step audit, in this order, because it goes from loudest failure to quietest. One: grep your codebase and export your n8n workflows, searching for `gemini-3.5-flash` — every hit is a call already running on 3.6 Flash. Two: search for prefilled model turns and assistant-prefix templates; those are your 400s. Three: search for `temperature`, `top_p`, `top_k`, `candidate_count` and `thinking_budget`; remove or replace each, then spot-check output quality on the workflows that used them. Four: search agent prompts for XML/YAML-before-tool patterns, move that text, and add finish-reason logging.

Two honest limits. We verified this against Google's deprecations page and migration guide plus the docs-change tracker, all read directly — but we did not live-test calls against the routed endpoint in this run, so treat the pattern as documented behavior, not a reproduction. And the December 15, 2026 effective date for the routing comes from the tracker's summary; Google's current page states the routing and the three changes without printing that date beside the 3.5 Flash row, so if the exact start matters for an incident timeline, confirm it in your own execution logs. Model retirements reward the same habit as [legacy-model shutdown migrations](/blog/openai-legacy-models-shutdown-oct-23-migration/): inventory first, migrate deliberately, and never let a vendor's automatic routing be your migration plan.

## FAQ

### Is Gemini 3.5 Flash shutting down?

Not on a published date. Google's deprecations table shows `gemini-3.5-flash` released May 19, 2026 with shutdown listed as N/A, deprecated and removed from AI Studio, while the endpoint stays active and routes requests to `gemini-3.6-flash`. Deprecated here means unsupported and rerouted, not switched off.

### Do I have to change my model string?

You should, even though calls still succeed. The old string silently runs on 3.6 Flash with its breaking changes, so changing to `gemini-3.6-flash` yourself makes the migration deliberate, testable, and visible in code review — instead of a behavior change nobody on your team approved or can date.

### Will temperature 0 still make output deterministic?

No. On 3.6 Flash, in-range `temperature` and `top_p` values are silently ignored with no warning, and `top_k` handling depends on the API surface. Use explicit system instructions and structured output schemas for repeatability, and remove the deprecated parameters before a future model rejects them with HTTP 400.

### What causes MALFORMED_FUNCTION_CALL after the switch?

Prompts that require raw structured text such as XML or YAML immediately before a tool call. Google lists this as the third breaking change of the automatic routing. Move that text into tool arguments or after the call, and log finish reasons so intermittent failures become countable.

## Key Takeaways

1. **3.5 Flash is deprecated, not new** — released May 19, 2026; calls to `gemini-3.5-flash` now route to `gemini-3.6-flash`, clarified in Google's docs December 28–29, 2026.
2. **Prefilled model turns now fail** — any request ending on a `model` turn returns HTTP 400; use system instructions or structured outputs instead.
3. **Sampling settings are silently ignored** — in-range `temperature`/`top_p` do nothing on 3.6 Flash; delete them and enforce shape with schemas.
4. **XML/YAML before tool calls can break agents** — expect intermittent `MALFORMED_FUNCTION_CALL`; move the text and log finish reasons.
5. **Migrate deliberately** — change the model string yourself, audit all four patterns, and compare outputs against pre-routing executions.

Next step: grep one production workflow today for `gemini-3.5-flash` and `temperature`, fix what you find, and re-run a known input. If the output moved, you have found the silent half of this migration before your users do.

*Sources: [Google Gemini API deprecations page](https://ai.google.dev/gemini-api/docs/deprecations) (read January 1, 2027) for release date, deprecation status, routing and the three breaking changes; [Google's What's new in Gemini 3.6 Flash guide](https://aistudio.google.com/docs/whats-new-gemini-3.6?hl=tr) (read January 1, 2027) for sampling-parameter, prefill and migration-checklist detail; [AI Docs Watch, December 29, 2026](https://docswatch.stevetoth.ai/gemini/gemini-api-deprecations/2026-12-29/) (read directly) for the December 28–29 documentation change. Pattern-verified from documentation, not live-tested. Trend signal: "gemini 3.5 flash release" Breakout rising query for "Gemini", Google Trends Explore US past 7 days, checked January 1, 2027.*
