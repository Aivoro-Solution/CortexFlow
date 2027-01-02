---
title: "Fix n8n Claude Opus 4.5 Retiring Jan 22, 2027"
description: "Claude Opus 4.5 retires Jan 22, 2027 with a 404. Find it in n8n, swap to Opus 5.6 or 5.5, and clear the thinking and temperature traps that break the swap."
date: 2027-01-02
category: automation
tags: ["n8n", "error-fix", "anthropic", "claude", "ai-agents"]
draft: false
featured: false
image: "/og/fix-n8n-claude-opus-4-5-retires-jan-22-2027.webp"
---

Swap every `claude-opus-4-5` model ID in n8n to `claude-opus-5-6` (or `claude-opus-5-5` if your organization cannot meet Opus 5.6's data-retention requirement) before January 22, 2027, when Anthropic retires Opus 4.5 and requests to it start failing with a 404 `not_found_error`. The name change alone is not the whole fix: on n8n 2.36 and older the Anthropic Chat Model node is refused by the new models even with no options set, and thinking or temperature options that Opus 4.5 accepted are rejected by its replacements. This is the same dated-shutdown pattern as [the Sonnet 4.5 retirement last November](/blog/fix-n8n-anthropic-sonnet-4-5-model-retires-nov-30/), with twenty days left to act.

Quick definitions: a **model ID** is the exact string, like `claude-opus-4-5-20251101`, that your workflow sends to Anthropic's API to pick a model. **Retirement** means Anthropic switches that ID off entirely — it is not a price change or a deprecation warning, the request simply fails. **Thinking** is the model's internal reasoning step before it answers; the new models always think, which is why options that switch thinking off now cause errors.

## When does Opus 4.5 stop working, and what error will I see?

Anthropic retires `claude-opus-4-5-20251101` on January 22, 2027, and the retirement includes `claude-opus-4-5`, the same model's ID without a date, according to Anthropic's [model deprecations page](https://platform.claude.com/docs/en/about-claude/model-deprecations), which notified developers on November 23, 2026. After that date, a request naming either ID gets a 404 `not_found_error` from the Messages API, so an n8n execution that ran fine on January 21 fails at the model node on January 22 with no change on your side.

One scope limit matters before you panic or relax: those dates apply to Anthropic-operated platforms — the Claude API, Claude Platform on AWS, Anthropic-managed models on Google Cloud, and Microsoft Foundry. Partner-operated platforms such as Amazon Bedrock and Google-managed Claude models set their own retirement schedules, so if your n8n credential points at Bedrock, check that platform's dates instead of this one.

![Fig 1 — The retirement press: a model card sits under a closed stamp gate dated January 22, 2027, while the lit orange replacement card waits in its slot. Notice the dial: it marks the two replacement IDs, Opus 5.6 and Opus 5.5, and nothing else will pass the gate after that date.](/figures/fix-n8n-claude-opus-4-5-retires-jan-22-2027-retirement-press.svg)

## Which of my workflows still name Opus 4.5?

Export every workflow and grep the JSON for `claude-opus-4-5` — that one string catches both the dated and undated IDs, in Anthropic Chat Model nodes, in the Anthropic "Message a model" node, in HTTP Request bodies, and in Set or Code nodes that build a model name at runtime. On n8n Cloud, where you may not have CLI access, check the Claude Console instead: Anthropic's usage audit (Usage page, then Export) breaks usage down by API key and model, which tells you whether Opus 4.5 is still being called at all.

```bash
n8n export:workflow --all --output=all.json
grep -o 'claude-opus-4-5[0-9-]*' all.json | sort | uniq -c
```

You should see a count per exact ID; zero means this retirement does not touch you, and you can stop here. Two blind spots remain even with a clean grep. First, a model name assembled from parts — an expression joining `claude-opus-` with a variable — never appears as one string. Second, an Anthropic Chat Model node at version 1.3 or older where nobody ever chose a model sends `claude-sonnet-4-5-20250929` by default, which already retired on November 30, 2026; updating n8n does not mend that node, you have to open it and choose a model. If you run many model IDs across providers, the [OpenAI model shutdown auditor template](/templates/openai-model-shutdown-auditor/) applies this same export-and-scan pattern on a schedule, and [the OpenAI models retiring in January and February 2027](/blog/fix-n8n-openai-models-retire-jan-feb-2027/) are worth scanning for in the same pass — `gpt-4o` and `gpt-4.1` stop on January 14, eight days before Opus 4.5.

## Should I move to Opus 5.6 or Opus 5.5?

Move to `claude-opus-5-6` unless your organization cannot meet that model's data-retention requirement, in which case Anthropic's own guidance is to move to `claude-opus-5-5` instead. Both are Anthropic's named replacements for Opus 4.5, and most of the migration changes below apply to both, so the choice is about retention policy, not about workflow rewiring.

On price, the swap is not a shock: Opus 5.6 is listed at $4 per million input tokens and $20 per million output tokens, against $5 and $25 for Opus 4.5. The honest caveat is volume, not rate — the same text can produce up to about 35 percent more tokens on the new model, and thinking is billed as output, so watch the first week of usage rather than assuming the bill drops by the rate difference.

## How do I swap the model ID step by step?

Update n8n first if you are on 2.36 or older, then change the model name in each node the grep found, remove the thinking and temperature options listed in the next section, test one real execution per workflow, and press Publish. The order matters: testing the new name on an old n8n version fails for a reason that has nothing to do with your workflow, and an unpublished edit leaves production running the old ID.

1. **Check your n8n version.** Up to 2.36, the Anthropic Chat Model node switches thinking off by itself in every request, and the new models refuse that with `"thinking.type.disabled" is not supported for this model` — verified across n8n 1.123 through 2.36, and gone from 2.37 onward. If you cannot update yet, `claude-opus-4-8` still accepts thinking-off and worked on those old versions as a bridge; remove temperature there too.
2. **Change the model** in each Anthropic Chat Model and "Message a model" node to `claude-opus-5-6` (or `claude-opus-5-5`). Keep node names exactly as they are — renaming a node breaks every downstream expression that references it by name.
3. **Clear the rejected options** in the table below.
4. **Run one real execution** per workflow, with a tool call if the agent uses tools, and confirm the answer comes back complete, not cut short.
5. **Press Publish.** Until you do, n8n keeps running the previously published version — the draft-vs-published trap that also bites in [the Build with AI Claude 404 case](/blog/fix-n8n-build-with-ai-claude-404-text-to-workflow/).

## Which options do the new models refuse?

The new models refuse four things Opus 4.5 tolerated: `temperature` below 1, any `top_p` or `top_k`, thinking switched off or set with a `budget_tokens`, and a `tool_choice` of type `any` or `tool`. They also refuse a conversation whose last message has the role `assistant`. Each refusal is a 400 error at the model node, which is why a workflow can break immediately after a correct name swap.

| Your node sets | What to do |
|---|---|
| Enable Thinking, or Thinking Mode Manual / Disabled | Remove the option, or set Thinking Mode to Adaptive |
| Temperature on "Message a model" | Remove the option; guide behavior in the prompt instead |
| `top_p` / `top_k` in an HTTP Request body | Remove both keys |
| `tool_choice` type `any` or `tool` | Use `auto`, and say in the prompt when to use the tool |
| Last message role `assistant` | End with a `user` message |

Two details soften this table in practice. In a current n8n, the Anthropic Chat Model node leaves out temperature, top P and top K by itself, so agent nodes usually need no cleanup beyond the thinking option. And because thinking counts toward `max_tokens`, a tight output limit that was fine on Opus 4.5 can cut the new model's answer short — if replies arrive truncated after the swap, raise `max_tokens` before debugging anything else.

## How do I verify the fix worked?

Re-run the grep and require zero matches, then run each changed workflow once in production mode and confirm a complete answer. The grep proves no workflow still names the retiring ID; the production run proves the replacement accepts your options, because the thinking and temperature refusals only appear when a real request is sent.

```bash
n8n export:workflow --all --output=all.json
grep -c 'claude-opus-4-5' all.json
```

You should see `0`. If a workflow still fails after a clean grep, read the error before changing anything else: a 404 naming a model means a runtime-built ID or an unchosen default node survived the scan, while a 400 naming `thinking` or `temperature` means an option from the table above is still set somewhere, most often in an HTTP Request body the editor does not surface.

## How do I prevent the next retirement from surprising me?

Pin model IDs in one place, scan for them on a schedule, and treat every deprecation notice as a dated task rather than background noise. Anthropic gives at least 60 days' notice before a publicly released model retires and emails customers with active deployments, so the failure mode is never secrecy — it is a notice landing in an inbox nobody connects to a workflow.

- **Centralize the ID** in a workflow variable or a single Set node per workflow, so the next swap is one edit instead of a grep hunt.
- **Re-run the export-and-grep monthly** for every provider you use; the same command pattern covers OpenAI and Anthropic retirements.
- **Prefer undated IDs** where the provider allows them, and note the retirement table's "not sooner than" date for whatever you adopt — Opus 5.6 is listed as not retiring sooner than December 21, 2027.
- **Test replacements early.** Anthropic's guidance is to test well before the retirement date, because behavior changes even when the request shape does not.

## FAQ

### Does updating n8n fix Opus 4.5 by itself?

No. Updating to 2.37 or newer removes the thinking-off refusal, but n8n keeps the model names stored in your workflows, so a node naming `claude-opus-4-5` still sends that ID and still gets a 404 on January 22, 2027. You must change the model in each node, then publish. The one partial exception is an old node with no model ever chosen, which needs a model picked by hand regardless of version.

### What if my organization cannot use Opus 5.6?

Use `claude-opus-5-5`. Anthropic names both as replacements for Opus 4.5 and directs organizations that cannot meet Opus 5.6's data-retention requirement to Opus 5.5. The same option cleanups apply — no temperature below 1, no thinking-off, no forced tool choice — so switching between the two replacements later is a name change, not another migration project.

### Will my bill go up after the swap?

Probably not by rate: Opus 5.6 lists at $4 per million input tokens and $20 per million output, below Opus 4.5's $5 and $25. Volume is the variable — the same text can tokenize up to about 35 percent larger, and thinking counts as billed output. Compare one week of Claude Console usage before and after the swap instead of forecasting from the rate card alone.

### Does January 22 apply on Amazon Bedrock?

Not necessarily. Anthropic's dates cover Anthropic-operated platforms: the Claude API, Claude Platform on AWS, Anthropic-managed Google Cloud models, and Microsoft Foundry. Amazon Bedrock and Google-managed Claude models are partner-operated and set their own retirement schedules, so check that platform's model table for the date that applies to your credential before planning around January 22.

## Key Takeaways

1. **January 22, 2027 is a hard stop** — both `claude-opus-4-5` and `claude-opus-4-5-20251101` return 404 after it on Anthropic-operated platforms.
2. **The replacement is `claude-opus-5-6`**, or `claude-opus-5-5` when data-retention rules block 5.6.
3. **Update n8n past 2.36 first**, or the Chat Model node's built-in thinking-off makes the new model refuse every request.
4. **Clear thinking, temperature, top_p/top_k and forced tool choice** — each is a 400 waiting behind a correct name swap.
5. **Grep to zero, run once in production, press Publish** — all three, in that order.

Next step: run the export-and-grep above today and count your matches. If the count is zero, you are done in two minutes; if it is not, you have twenty days and a mechanical fix — which is exactly how a retirement should feel.
