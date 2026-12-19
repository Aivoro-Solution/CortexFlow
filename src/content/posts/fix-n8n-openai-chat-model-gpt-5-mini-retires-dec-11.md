---
title: "Fix n8n OpenAI Chat Model Failing After gpt-5-mini Retires on Dec 11"
description: "OpenAI retires gpt-5-mini on Dec 11, 2026, and n8n's OpenAI Chat Model node still defaults to it. Switch to gpt-6.1-terra now to avoid 404 errors."
date: 2026-12-07
category: automation
tags: ["n8n", "error-fix", "openai", "gpt-5-mini", "ai-agent"]
draft: false
featured: false
image: "/og/fix-n8n-openai-chat-model-gpt-5-mini-retires-dec-11.webp"
---

If your n8n workflow uses an OpenAI Chat Model node you added months ago and never touched since, it is about to break. OpenAI retires `gpt-5-mini` on December 11, 2026 — four days from now — and n8n's OpenAI Chat Model node ships that exact model as its default in every node version. After the retirement date, every request to the retired model fails. By the end of this post you will know how to check whether your workflows are exposed, switch them to the replacement model, dodge the two traps that turn a clean swap into a 400 error, and verify the switch before the deadline hits.

Quick definitions: the **OpenAI Chat Model node** is n8n's node for calling OpenAI models from an AI Agent, a Basic LLM Chain, or any other chain. A **retired model** is one OpenAI no longer serves at all — unlike a deprecated model, which still works, requests to a retired model fail outright.

## The symptom: a 404 starting December 11

Nothing is broken yet, which is what makes this dangerous. Your workflows run fine today. On December 11, 2026, OpenAI shuts down `gpt-5-mini` and its snapshot `gpt-5-mini-2025-08-07`. Per OpenAI's [model deprecations page](https://platform.openai.com/docs/deprecations), a shutdown model "no longer accepts requests through the standard API" — requests to it fail with a 404, the model-not-found error OpenAI returns for a model ID it no longer serves.

So the failure shape to expect is sudden and total: every execution of every workflow whose OpenAI node still points at `gpt-5-mini` starts erroring on the same day, with a 404 from the API rather than anything wrong in your workflow logic. If you run scheduled agents, they will fail on their first run after the retirement.

## The root cause: n8n's node default is the retiring model

This was filed as [GitHub issue #46557](https://github.com/n8n-io/n8n/issues/46557) on December 7, 2026, from a source review of n8n master. The OpenAI Chat Model node defaults its model parameter to `gpt-5-mini` in every version of the node: node versions 1.2 and later carry `default: { mode: 'list', value: 'gpt-5-mini' }`, and versions before 1.2 carry `default: 'gpt-5-mini'`. Any node where you accepted the default — or picked `gpt-5-mini` deliberately — is wired to a model with a retirement date of December 11, 2026.

OpenAI announced the retirement on June 11, 2026, with `gpt-6.1-terra` as the recommended replacement. As of this writing the issue is open and no n8n release has changed the default — so do not wait for an update to save you. The fix is a two-minute edit in each affected node.

There is one nasty audit trap here. n8n does not save a parameter you left at its default, so the model name may not appear anywhere in an exported workflow JSON. Grepping your exports for `gpt-5-mini` catches every node where the model was picked explicitly, and misses every node that is silently running on the default. Treat "I never set a model" as exposed, not as safe.

![A retirement press: the press lifts the retiring gpt-5-mini cartridge out of the OpenAI node bay while a lit orange gpt-6.1-terra cartridge slides in on the rail toward the empty slot, the small temperature lever in front of the bay is the trap to notice, and the workflow canvas on the right keeps running. The calendar dial reads DEC 11 and the error gauge reads 404.](/figures/fix-n8n-openai-chat-model-gpt-5-mini-retires-dec-11-retirement-press.svg)

The figure is the whole fix in one machine. The press lifts the `gpt-5-mini` cartridge out of the node bay before its December 11 retirement; the orange `gpt-6.1-terra` cartridge on the rail is the replacement sliding in. The small lever in front of the bay is the part to notice — left in its old Sampling Temperature position, it turns the clean swap into a 400 error. After December 11, the old cartridge earns only a 404.

## The fix: move every gpt-5-mini node to gpt-6.1-terra

### Step 1 - Find every exposed node

Open each workflow that uses OpenAI and check its OpenAI Chat Model node. You are exposed if the model field shows `gpt-5-mini` or `gpt-5-mini-2025-08-07` — or if you never set the model at all, because the untouched default is `gpt-5-mini` in every node version. Do not rely on a JSON grep alone; the default-not-saved trap above means a clean grep is not proof.

For a faster sweep, use OpenAI's own audit: in the OpenAI Platform dashboard, open Usage and filter by model. Any recent usage of `gpt-5-mini` under the API key your n8n credential uses confirms live exposure, and tells you which key's workflows to check first.

### Step 2 - Change the model to `gpt-6.1-terra`

In each exposed node, set the model to `gpt-6.1-terra` — OpenAI's recommended replacement for `gpt-5-mini`. Pick it from the node's model list rather than typing from memory, so a typo does not trade one 404 for another.

If the node is an old version and the model list does not offer `gpt-6.1-terra`, add a fresh OpenAI Chat Model node instead, select the model there, reconnect it where the old node sat, and delete the old node. A fresh node also sidesteps the option traps in Steps 3 and 4.

### Step 3 - Remove Sampling Temperature and Top P before you save

This is the step that turns a clean migration into a 400 error. GPT-5 and GPT-6 reasoning models reject custom `temperature` and `top_p` values — the API answers `Unsupported value: 'temperature' does not support 0.2 with this model. Only the default (1) value is supported.` The OpenAI Chat Model node only sends a temperature if you added **Sampling Temperature** under **Options**, where it starts at 0.7 — so a node that never had the option added is safe, but a node where someone once set it will 400 on the new model.

So: open the node's Options and remove **Sampling Temperature** and **Top P** if either is present. If the model still needs deterministic output, set reasoning effort to `none` first and re-test — do not just re-add the temperature.

### Step 4 - Keep Use Responses API on when the agent uses tools

A second 400 hides in the API path. With function tools attached, a reasoning model on the Chat Completions API fails with `400 Function tools with reasoning_effort are not supported for <model> in /v1/chat/completions. To use function tools, use /v1/responses or set reasoning_effort to 'none'.` Node versions 1.3 and later send Responses API requests by default, which is the path OpenAI recommends — so leave **Use Responses API** on, especially on AI Agent nodes with tools. If you turned it off deliberately for an older setup, either turn it back on for the new model or set the reasoning effort to `none` before your first test run.

### Step 5 - Verify before December 11

Run each migrated workflow once, end to end, today. Success looks like this: the OpenAI node returns a normal response with no 404 and no 400, and the output quality matches what `gpt-5-mini` produced. Then check the OpenAI Platform usage page again after a day of runs — `gpt-5-mini` usage under your key should drop to zero while `gpt-6.1-terra` appears. Zero old-model usage before December 11 is the proof the deadline cannot hurt you.

## While you are in there: five more models retire the same day

December 11 is not a single-model deadline. OpenAI retires the whole GPT-5 and o3 line that day:

| Retiring Dec 11, 2026 | Recommended replacement |
| --- | --- |
| `gpt-5`, `gpt-5-2025-08-07` | `gpt-6.2-sol` |
| `gpt-5-mini`, `gpt-5-mini-2025-08-07` | `gpt-6.1-terra` |
| `gpt-5-nano`, `gpt-5-nano-2025-08-07` | `gpt-6-luna` |
| `gpt-5-pro`, `gpt-5-pro-2025-10-06` | `gpt-6.2-sol` (`reasoning.mode: pro`) in the Responses API |
| `o3`, `o3-2025-04-16` | `gpt-6.2-sol` |
| `o3-pro`, `o3-pro-2025-06-10` | `gpt-6.2-sol` (`reasoning.mode: pro`) in the Responses API |

If any node, credential, or hardcoded API call uses one of these — including the plain OpenAI node, not just the Chat Model node — migrate it in the same pass, with the same temperature and Responses-API checks. The next wave is already dated too: the GPT-4o family (`gpt-4o`, `gpt-4o-mini`, `gpt-4.1`, `gpt-4.1-mini`) retires January 14, 2027, replaced by `gpt-6-luna`.

One scope note: OpenAI's dates apply to OpenAI's own API. A credential that points the node at Azure or another OpenAI-compatible base URL follows that platform's date instead — Azure lists July 13, 2027 for `gpt-5-mini`. If your node reaches OpenAI through a gateway, check that platform's model table for its own date.

## Prevent it next time

- **Never leave a model on its node default.** Pick the model explicitly when you build the node. A default you chose is a decision you can revisit; a default you inherited is a surprise with a date on it. The same default trap already bit the image node: [gpt-image-1-mini, the OpenAI image node's default model, retired on December 1](/blog/fix-n8n-openai-gpt-image-1-mini-retired/) — check your image nodes in the same pass.
- **Check the deprecations page quarterly.** OpenAI gives at least 6 months' notice before retiring a generally available model — `gpt-5-mini` was announced June 11 for a December 11 retirement. A quarterly check of the [model deprecations page](https://platform.openai.com/docs/deprecations) catches every retirement with time to spare. You can also monitor shutdowns programmatically: the List Models endpoint (`GET /v1/models`) returns an optional `shutdown_date` field per model. Pair that with a workflow-side scan — our [OpenAI Model Shutdown Auditor template](/templates/openai-model-shutdown-auditor/) checks every workflow on your instance weekly for retiring model IDs and reports which nodes still reference them, so an announced retirement becomes a fix list instead of a December surprise.
- **Audit by API key, not by memory.** The Platform usage page shows exactly which models your keys actually called. Run it whenever a retirement is announced instead of guessing which workflows are exposed — and remember that a JSON grep misses nodes running on the untouched default.
- **Note the next one now:** the GPT-4o family retires January 14, 2027, replaced by `gpt-6-luna`. If any node uses `gpt-4o` or `gpt-4o-mini`, schedule that migration today while the pattern is fresh.

## Honest limits

The December 11 retirement date and the `gpt-6.1-terra` replacement are verified on OpenAI's own deprecations page, and the `gpt-5-mini` default is verified in n8n's source via issue #46557. What is not verified is your instance: the issue was found by source review, not reproduced on a live instance, and whether n8n stores a parameter that equals its default in saved workflows is an open question — that uncertainty cuts one way only, so if your node shows `gpt-5-mini` in the model field, or you never set a model, treat it as exposed. Model behavior also shifts between versions; `gpt-6.1-terra` will not answer identically to `gpt-5-mini`, so the verification run in Step 5 should include an output-quality check, not just a green execution. Finally, the temperature and tools traps are verified for the GPT-5/GPT-6 reasoning family generally, not reproduced against `gpt-6.1-terra` specifically — if your first run after the swap 400s, the Options panel is the first place to look.

## FAQ

### My node shows `gpt-5-mini-2025-08-07`. Am I affected?

Yes. OpenAI's deprecation row lists the snapshot `gpt-5-mini-2025-08-07` alongside `gpt-5-mini`, both shutting down December 11, 2026. Treat both spellings as exposed.

### Will updating n8n fix this automatically?

Not as of December 7, 2026. Issue #46557 is open, and no release has changed the default yet. Update n8n for other reasons if you like, but make the model change yourself.

### I changed the model and now get a 400 error. Why?

Almost certainly one of the two option traps: a **Sampling Temperature** (or **Top P**) left in the node's Options, which reasoning models reject, or function tools running over Chat Completions instead of the Responses API. Remove the temperature options first; if the agent uses tools, make sure **Use Responses API** is on.

### My credential points at Azure, not OpenAI directly. Does the December 11 date apply?

No — Azure sets its own schedule and lists July 13, 2027 for `gpt-5-mini`. The December 11 date is for OpenAI's own API. Check your platform's model table for the date that applies to your deployment.

### I use `gpt-5-mini` in the plain OpenAI node too. Same problem?

Yes. Any node or call that names the retiring model fails after December 11, not just the Chat Model node. Audit every OpenAI node, every Basic LLM Chain, and any HTTP Request node that hardcodes a model name in its body.

## Key Takeaways

1. **`gpt-5-mini` retires December 11, 2026** — after that, requests fail with a 404 because OpenAI no longer serves the model.
2. **n8n's OpenAI Chat Model node defaults to exactly that model in every version**, so untouched nodes are exposed; issue #46557 tracks it and no fixed release has landed yet.
3. **The fix is explicit**: set the model to `gpt-6.1-terra`, remove any Sampling Temperature or Top P options, and keep Use Responses API on when the agent uses tools.
4. **Verify with the Platform usage page** — zero `gpt-5-mini` calls under your API key before December 11 means the deadline cannot break you.

Next step: open your OpenAI Platform usage page now and filter by `gpt-5-mini`. If it appears, you have a short list of nodes to fix and four days to fix them. The same audit-and-swap pattern covers the five other models retiring the same day, and the GPT-4o family on January 14, 2027.
