---
title: "Fix n8n Workflows Before gpt-4o, tts-1 and whisper-1 Retire in Jan–Feb 2027"
description: "gpt-4o, tts-1 and whisper-1 retire in Jan–Feb 2027. Audit every n8n workflow for hidden model IDs and swap them before they return 404."
date: 2026-12-10
category: automation
tags: ["n8n", "error-fix", "openai", "model-retirement", "gpt-4o"]
draft: false
featured: false
image: "/og/fix-n8n-openai-models-retire-jan-feb-2027.webp"
---

Nothing in your n8n instance is failing today. That is the problem. OpenAI has dated shutdowns for the models a large share of production workflows still call — `tts-1` on January 6, 2027, the `gpt-4o` and `gpt-4.1` families on January 14, `gpt-realtime` and `gpt-audio` on January 20, and `whisper-1` on February 26 — and executions stay green until the morning each date passes, then the node returns a 404. By the end of this post you will have audited every workflow for those IDs, including the ones hiding in expressions and Set nodes, and swapped each one to its named replacement.

Quick definitions: a **model retirement** (OpenAI calls it a deprecation with a shutdown date) means the API stops serving that model ID after the date; requests naming it fail instead of quietly upgrading. A **model ID** is the exact string in a node's Model field, such as `gpt-4o-mini` — including dated snapshots such as `gpt-4o-mini-2024-07-18`.

## The symptom: green today, `model_not_found` on a fixed date

There is no error to search for yet. The failure you are preventing looks like this, on the first run after each shutdown date:

```text
404 model_not_found: The model `gpt-4o-mini` does not exist or you do not have access to it.
```

The dates and replacements below are from [OpenAI's deprecations page](https://platform.openai.com/docs/deprecations), verified December 10, 2026. A December 8, 2026 [community.n8n.io thread](https://community.n8n.io/t/334469) shows how this bites in practice: one reporter's scan of their own instance found `gpt-4o-mini` in a WhatsApp support workflow, `gpt-4.1-mini` in a voice-note workflow, and `whisper-1` in its transcription step — three different shutdown dates in two workflows.

| Shutdown date | Retiring model IDs | OpenAI's named replacement |
|---|---|---|
| Jan 6, 2027 | `tts-1`, `tts-1-hd`, `gpt-4o-mini-tts` (incl. `-2025-03-20`, `-2025-12-15`) | `gpt-realtime-2.1-mini` |
| Jan 14, 2027 | `gpt-4o`, `gpt-4o-mini`, `gpt-4.1`, `gpt-4.1-mini` (incl. dated snapshots) | `gpt-6-luna` |
| Jan 20, 2027 | `gpt-realtime`, `gpt-audio`, `gpt-4o-realtime`, `gpt-4o-audio` (incl. dated) | `gpt-realtime-2.1` / `gpt-audio-1.5` |
| Feb 26, 2027 | `whisper-1`, `gpt-4o-transcribe`, `gpt-4o-mini-transcribe` (incl. `-2025-12-15`) | `gpt-transcribe` or `gpt-live-transcribe` |

Two traps in that table. First, the dated snapshots retire with the family — pinning `gpt-4o-mini-2024-07-18` does not buy you time. Second, `gpt-4o-mini-tts-2025-12-15` and `gpt-4o-mini-transcribe-2025-12-15` look like the "new" versions but are listed in the same shutdown rows; do not migrate *to* them.

## The root cause: model IDs hide where a field search cannot see them

The obvious audit — open each OpenAI node, read the Model field — misses three places, all confirmed in the community thread:

1. **Set / Edit Fields nodes** that store the model name and feed it into the Model field through an expression. One reporter's scan found `gpt-4o-mini` in a config node in two of three affected workflows, not in the model field itself.
2. **HTTP Request nodes** calling `api.openai.com` directly, with the model ID inside the JSON body.
3. **Runtime values** — a model ID passed into a sub-workflow as input, or resolved from a variable — which never appears in the workflow JSON at all. Only execution data shows what was actually sent.

So the audit has two passes: scan the workflow JSON for every string, then check recent executions for the runtime cases.

![The retirement press: four dated shutdown stamps — Jan 6, Jan 14, Jan 20 and Feb 26 — pressing down on workflow cards that still name the old models](/figures/fix-n8n-openai-models-retire-jan-feb-2027-retirement-press.svg)

*Fig 1 — The retirement press. Notice the four separate dates: fixing the chat model (Jan 14) does nothing for the voice steps retiring before and after it.*

## Step 1 - Scan every workflow's JSON for the retiring IDs

Export all workflows and grep the export. On a self-hosted instance with the n8n CLI available in the container:

```bash
docker compose exec -T n8n n8n export:workflow --all > workflows.json
grep -oE 'gpt-4o(-mini)?(-[0-9]{4}-[0-9]{2}-[0-9]{2})?|gpt-4\.1(-mini)?(-[0-9]{4}-[0-9]{2}-[0-9]{2})?|tts-1(-hd)?|whisper-1|gpt-realtime|gpt-audio' workflows.json | sort | uniq -c
```

The count tells you whether you have a problem and how big it is. To find *which* workflow and node holds each hit, walk the JSON with a short script instead of eyeballing it:

```bash
python3 - <<'EOF'
import json, re
pat = re.compile(r'gpt-4o|gpt-4\.1|tts-1|whisper-1|gpt-realtime(?![-\d])|gpt-audio(?![-\d])')
data = json.load(open('workflows.json'))
for wf in (data if isinstance(data, list) else [data]):
    for node in wf.get('nodes', []):
        s = json.dumps(node.get('parameters', {}))
        for m in sorted(set(pat.findall(s))):
            print(wf.get('name'), '|', node.get('name'), '|', m)
EOF
```

This scans every parameter string — model fields, Set node values, HTTP Request bodies, Code node source — which is exactly the coverage the field-by-field check lacks. One false positive to expect: if you build an audit workflow that contains this list, it will flag itself. Skip the audit workflow by name or ID.

You should see one line per affected node. No output means no *static* hits — you still need Step 2.

## Step 2 - Check recent executions for runtime model IDs

If any Model field starts with `=` (an expression), or a workflow receives its model as sub-workflow input, the JSON scan cannot resolve it. Open recent executions of those workflows and read the model that was actually sent — the Chat Model node's output and the execution data show the resolved ID. Flag any execution naming a retiring model, then trace back to where that value is set: the Set node, the variable, or the calling workflow.

> **Note:** a clean JSON scan plus one unexamined expression is how a workflow still dies on January 14. Treat every expression-fed Model field as unaudited until an execution proves what it resolves to.

## Step 3 - Swap each ID to its named replacement, in date order

Work earliest date first: text-to-speech (Jan 6), chat (Jan 14), realtime/audio (Jan 20), transcription (Feb 26). For each hit from Steps 1–2:

1. Replace the model ID with the replacement from the table — `gpt-6-luna` for the `gpt-4o`/`gpt-4.1` families, `gpt-realtime-2.1-mini` for the TTS models, `gpt-transcribe` for `whisper-1` and the transcribe models.
2. If the node is an OpenAI Chat Model with a **Sampling Temperature** option added, remove that option before testing. GPT-6-family reasoning models reject custom temperature values with a 400; n8n only sends temperature when that option exists, so removing it is the whole fix.
3. Publish the workflow. Production triggers run the published version, so an edited-but-unpublished swap changes nothing on the shutdown morning.

Do not swap blindly where cost matters: a replacement model can price differently from the retiring one, so check the replacement's pricing for high-volume extraction or classification loops before the date forces the change at production volume.

## Step 4 - Put the model name in one Variable so the next retirement is one edit

The durable fix for the runtime blind spot is to stop scattering model IDs. Create variables under **Settings → Variables** — for example `MODEL_CHAT`, `MODEL_TTS`, `MODEL_TRANSCRIBE` — and set each node's Model field to an expression:

```text
{{ $vars.MODEL_CHAT }}
```

Use `$vars`, not `$env`: environment access inside nodes is blocked by default on recent n8n versions (`N8N_BLOCK_ENV_ACCESS_IN_NODE`), while Variables are built for exactly this. The next retirement then becomes one value change plus a smoke test, and your audit has a single place to look. Keep the model reference inside the workflow that calls the model — passing it in as sub-workflow input hides it from the JSON scan again.

## Step 5 - Verify with one smoke run per node type

Run each changed workflow once with realistic input — one chat/agent run (including a tool call, if the agent uses tools), one text-to-speech run, one transcription run. You should see a successful execution whose model output names the replacement ID, not the retiring one. Then re-run the Step 1 scan: it should print nothing.

## Prevent it next time

- **Audit on a schedule, not on a scare.** Re-run the export-and-grep scan monthly, or keep it as a small workflow that alerts when a hit appears. OpenAI publishes shutdown dates months ahead; the scan turns each announcement into a list instead of an outage. Our [OpenAI Model Shutdown Auditor template](/templates/openai-model-shutdown-auditor/) is that workflow: it scans every workflow on your instance weekly for the retiring Jan–Feb 2027 model IDs, logs each finding with its shutdown date and replacement, and sends a Telegram summary.
- **Centralize model IDs in Variables** (Step 4) so each future swap is one edit.
- **Mind the scope:** these dates are for OpenAI's own API. A credential pointed at Azure or another OpenAI-compatible base URL follows that platform's schedule instead — check its model table before assuming January 14 applies. Other providers run the same calendar, and the pins are not only in your nodes: Anthropic's Sonnet 4.5 retirement broke n8n's own builder, surfacing as a [Build with AI 404 on the retired claude-sonnet-4-5 publisher model](/blog/fix-n8n-build-with-ai-claude-404-text-to-workflow/) in workflows that never used Claude.
- The same pattern already applied once this month: the `gpt-5-mini` family retires December 11, 2026 — see [Fix n8n OpenAI Chat Model Default `gpt-5-mini` Retiring Dec 11, 2026](/blog/fix-n8n-openai-chat-model-gpt-5-mini-retires-dec-11/) if you have not cleared that one yet. The image side had its own December deadline — [gpt-image-1-mini retired on December 1, 2026](/blog/fix-n8n-openai-gpt-image-1-mini-retired/), and `gpt-image-2` follows on February 10, 2027 — so include image nodes in the same scan.

## FAQ

### Does pinning a dated snapshot like `gpt-4o-2024-08-06` avoid the shutdown?

No. OpenAI's deprecations table lists the dated snapshots in the same shutdown rows as the family names — `gpt-4o-2024-08-06` and `gpt-4o-2024-11-20` shut down January 14, 2027 with the rest of the family.

### My scan found nothing. Am I done?

Only if no Model field is expression-fed. A model ID stored in a Set node *is* caught by the JSON scan, but one resolved at runtime — from a variable or sub-workflow input — is not. Check recent executions for those workflows before calling the audit clean.

### Which replacement should a `gpt-4o-mini` agent move to?

OpenAI names `gpt-6-luna` for the whole `gpt-4o`/`gpt-4.1` wave. Test tool calling after the swap and remove any Sampling Temperature option, which GPT-6 reasoning models reject.

The same dated-shutdown pattern hit search this week: [Google discontinued the Custom Search JSON API on January 1, 2027](/blog/fix-n8n-google-custom-search-api-discontinued/), so scan for `customsearch/v1` alongside your model IDs. Anthropic has a January date too: [Claude Opus 4.5 retires on January 22, 2027](/blog/fix-n8n-claude-opus-4-5-retires-jan-22-2027/), so grep for `claude-opus-4-5` in the same pass.

## Key Takeaways

1. **Four dates, not one:** TTS models retire Jan 6, 2027; `gpt-4o`/`gpt-4.1` families Jan 14; realtime/audio Jan 20; `whisper-1` and transcribe models Feb 26.
2. **Dated snapshots retire too** — including the `-2025-12-15` TTS and transcribe variants that look like safe havens.
3. **Scan strings, not fields:** export all workflows and grep every parameter, then check executions for expression-fed model IDs the JSON cannot resolve.
4. **Swap to the named replacements** (`gpt-6-luna`, `gpt-realtime-2.1-mini`, `gpt-transcribe`), remove custom temperature on chat nodes, and publish.
5. **Centralize in `$vars`** so the next retirement is one edit and one smoke test.

Next step: run the Step 1 export and grep today. If it prints even one line, you have a dated list of nodes to fix while there is still time to test them — starting with anything that speaks, which retires first on January 6.
