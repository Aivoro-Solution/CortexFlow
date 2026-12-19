---
title: "Fix n8n Build with AI 404: Publisher Model claude-sonnet-4-5 Was Not Found"
description: "n8n Build with AI fails with a Claude 404 you did not configure. Read the text-to-workflow path, skip the builder, and import or build manually."
date: 2026-12-12
category: automation
tags: ["n8n", "error-fix", "claude", "ai-builder"]
draft: false
featured: false
image: "/og/fix-n8n-build-with-ai-claude-404-text-to-workflow.webp"
---

You open n8n's Build with AI, describe a workflow that uses no Claude node at all, and get a 404 naming `claude-sonnet-4-5`. There is no setting in your workflow that picks that model, because the failing call is not your workflow — it is n8n's builder backend. By the end of this post you will know how to prove that from the error path, and how to keep building while the builder is broken.

Quick definitions: **Build with AI** (also called text-to-workflow) is n8n's prompt-to-workflow generator. A **publisher model** is Google Vertex AI's name for a third-party model served through Google Cloud, addressed by a `projects/.../publishers/.../models/...` path.

## The symptom: a Claude 404 in a workflow with no Claude

The reported case, from [community.n8n.io t/335541](https://community.n8n.io/t/keep-running-into-a-404-error-with-claude-but-i-am-not-using-it-in-the-automation-no-matter-what-i-try-i-cant-build-with-the-ai-agent/335541) on December 11, 2026, looks like this:

```text
404 {"error":{"code":404,"message":"Publisher model
`projects/text-to-workflow/locations/global/publishers/anthropic/models/claude-sonnet-4-5`
was not found or your project does not have access to it. Ensure you are
using a valid model name and that the model is available in the specified
region.","status":"NOT_FOUND"}}
```

The reporter tried new workflows, manual building, and externally generated JSON, and could not find any setting to adjust the Build with Agent LLM model. That missing setting is the clue: **there isn't one on your side to adjust.**

## The root cause: the builder's own model retired

Read the path segment by segment:

| Segment | What it tells you |
| --- | --- |
| `projects/text-to-workflow` | The Google Cloud project is named for the builder feature, not your instance |
| `locations/global` | The request went to Vertex AI's global endpoint |
| `publishers/anthropic` | The model publisher is Anthropic, served through Google |
| `models/claude-sonnet-4-5` | The exact model the builder asked for |

Claude Sonnet 4.5 was retired on Anthropic-operated platforms on **November 30, 2026**, and Google's managed Vertex offering shut it down on **December 8, 2026**. A builder backend still pinned to `claude-sonnet-4-5` after those dates gets exactly this `NOT_FOUND` — before it ever touches your canvas, your credentials, or your nodes.

![The retired builder model: the prompt press feeds the builder rail, but the model drum at the back is stuck on a retired model, so every build request returns 404 before reaching the canvas](/figures/fix-n8n-build-with-ai-claude-404-text-to-workflow-retired-builder.svg)

*Fig 1 — The retired builder model. Notice the request never reaches the canvas tray on the right: the builder's own pinned model was retired on Nov 30 / Dec 8, 2026, so Vertex answers 404 first.*

> **Warning:** Do not recreate credentials, add an Anthropic node, or hunt through workflow settings for a builder-model picker. None of those change the model in the `text-to-workflow` project path, so none of them can clear this 404.

## Step 1 - Confirm it is the builder, not your workflow

Check two things:

1. The error path contains `projects/text-to-workflow/` — that is the builder's project, not yours.
2. Opening an existing workflow and running it manually still works, and only the Build with AI prompt fails.

If both are true, this is a backend model problem for n8n to fix by moving the builder to a live model. Your job is only to route around it.

If the 404 instead names a model inside your own Anthropic Chat Model node, that is the separate node-default retirement — see [Fix n8n Anthropic Chat Model Failing After Sonnet 4.5 Retires](/blog/fix-n8n-anthropic-sonnet-4-5-model-retires-nov-30/).

## Step 2 - Build manually, or import JSON instead of prompting

Two paths never call the builder:

1. **Blank workflow, manual nodes.** Create a new workflow, skip the AI prompt, and add nodes from the panel yourself.
2. **Import from file.** If an external AI already generated workflow JSON for you, save it as a clean `.json` file and use the workflow menu's **Import from File…** instead of pasting it into the builder prompt.

Importing skips the builder entirely, so it cannot hit the `text-to-workflow` 404. If importing *also* throws the same publisher-model error, screenshot it — that would be a different bug worth reporting with the exact path.

## Step 3 - Validate external JSON before you import it

External LLMs generate n8n JSON with three recurring defects, and each one looks like a "build error" after import:

1. **Connection key mismatch** — a node is renamed in `nodes[].name` but `connections` still uses the old name.
2. **Retired model IDs** — the JSON still names `claude-sonnet-4-5`, `gpt-4o`, or `tts-1`.
3. **Markdown wrappers** — code fences or trailing commas copied straight out of chat.

This check catches the first two in one second. Save it as `check-workflow.js` next to your `workflow.json`:

```js
const fs = require("fs");

const wf = JSON.parse(fs.readFileSync("workflow.json", "utf8"));

const names = new Set((wf.nodes || []).map((n) => n.name));
const badConns = Object.keys(wf.connections || {}).filter((k) => !names.has(k));
const retired =
  JSON.stringify(wf).match(/claude-sonnet-4-5|claude-3-5-sonnet|gpt-4o|tts-1|whisper-1/g) || [];

console.log({
  nodeCount: names.size,
  missingConnectionNodes: badConns,
  missingIds: (wf.nodes || [])
    .filter((n) => !n.id || !n.type || !Array.isArray(n.position))
    .map((n) => n.name),
  deprecatedModelsFound: [...new Set(retired)],
});
```

Run it with `node check-workflow.js`. You want `missingConnectionNodes: []`, `missingIds: []`, and `deprecatedModelsFound: []` before importing. If a retired model shows up, replace it inside the chat-model sub-node after import — for Anthropic nodes, `claude-sonnet-5-5` is Anthropic's named replacement for Sonnet 4.5. For the OpenAI IDs in that list, [gpt-4o, tts-1 and whisper-1 retire in Jan–Feb 2027](/blog/fix-n8n-openai-models-retire-jan-feb-2027/), with named replacements for each — swap those in the same pass rather than importing a workflow with a dated failure built in.

To catch the next retirement before it breaks a build, our [OpenAI Model Shutdown Auditor template](/templates/openai-model-shutdown-auditor/) scans workflow JSON for sunsetting model IDs on a schedule.

## Step 4 - Report it with the exact path

If Build with AI still 404s, report it where n8n can act on it, and include:

- The full publisher-model path (`projects/text-to-workflow/.../claude-sonnet-4-5`)
- Whether you are on n8n Cloud or self-hosted, and your n8n version
- The date and time, and confirmation that manual building and Import from File work

That combination tells the team immediately that the builder backend is pinned to a retired model, rather than sending them into your workflow.

## Verify it worked

Create a blank workflow, add one trigger and one action node manually, and run it once. Then import your validated JSON via **Import from File…** and confirm the canvas renders with every connection intact. Neither path should show the publisher-model 404 — if the builder prompt is the only thing still failing, you have routed around the bug correctly.

## Prevent it next time

- **Treat builder features as a dependency.** A prompt-to-workflow tool has its own model pin, and model retirements break it on the vendor's schedule, not yours. Keep the manual/import path practiced.
- **Audit model IDs in your own JSON.** Grep exports for retired IDs after every deprecation announcement; the check in Step 3 takes a second.
- **Read the project segment first.** In any Vertex-style error, `projects/<name>` tells you whose call failed before you change anything.

## Key Takeaways

1. **The 404 is the builder's, not yours** — `projects/text-to-workflow` in the path proves the failing call belongs to n8n's backend.
2. **Sonnet 4.5 retired Nov 30 / Dec 8, 2026** — a builder still pinned to `claude-sonnet-4-5` gets `NOT_FOUND` from Vertex.
3. **There is no builder-model setting to fix** — recreating credentials or adding nodes cannot clear it.
4. **Route around it** — build manually or use Import from File, and validate external JSON for connection mismatches and retired model IDs first.

Next: if your own Anthropic nodes also name Sonnet 4.5, work through the [Anthropic Chat Model retirement fix](/blog/fix-n8n-anthropic-sonnet-4-5-model-retires-nov-30/) before the next run.

## FAQ

### Why does the error mention Claude when my workflow does not use it?

Because Build with AI itself calls Claude to generate the workflow. The model in the error is the builder's internal choice, made in n8n's `text-to-workflow` Google Cloud project — it has nothing to do with the nodes in your automation.

### Can I change the Build with AI model myself?

No. As of December 12, 2026 there is no user-facing setting for the builder's model, which is why the reporter could not find one. The fix has to happen on the backend by moving the builder to a live model.

### Will importing JSON hit the same 404?

No. Import from File parses your JSON locally in the editor and never calls the builder backend, so it cannot produce the `text-to-workflow` publisher-model error.
