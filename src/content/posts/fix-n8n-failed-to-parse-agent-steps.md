---
title: "Fix n8n \"Failed to Parse Agent Steps\" on Basic LLM Chain"
description: "Basic LLM Chain + Structured Output Parser fails with 'Failed to parse agent steps' even on valid JSON. It is a version bug — upgrade past 2.30.0."
date: 2026-12-01
category: automation
tags: ["n8n", "error-fix", "ai-agents", "structured-output"]
draft: false
featured: false
image: "/og/fix-n8n-failed-to-parse-agent-steps.webp"
---

Your Basic LLM Chain fails with `Failed to parse agent steps` — an agent error from a node that is not an agent — even though the model returned clean JSON that matches your schema. The Structured Output Parser never even runs. This is a confirmed n8n version bug (GitHub issue #29903), not a prompt problem, and the fix shipped in n8n 2.30.0. By the end of this post you will know how to confirm you have this exact bug, upgrade past it, and verify the parser runs again.

Quick definitions: the **Basic LLM Chain** is n8n's node for a single model call — prompt in, answer out, no tools and no agent loop. The **Structured Output Parser** is a sub-node you attach to it (after enabling **Require Specific Output Format**) that validates the model's reply against a JSON schema and passes parsed fields downstream. The **AI Agent** node is the separate tool-calling node — it matters here only because it does *not* have this bug.

## The symptom: valid JSON, agent error, parser skipped

The reported case (n8n 2.25.6, self-hosted Docker on Ubuntu with Postgres) is a Basic LLM Chain with a Structured Output Parser attached. Every run fails with:

```
Failed to parse agent steps
```

Two details make this failure recognizable. First, the workflow never reaches the Structured Output Parser node — the chain errors before parsing happens. Second, the same setup works when the Basic LLM Chain is swapped for an AI Agent node. A second builder hit the same wall while classifying form submissions: the raw model output was perfectly fine, the schema was corrected, and the execution still failed with the identical error.

That combination — correct model output, untouched parser, agent-flavored error text — is the signature. If your model is actually returning prose, markdown fences, or missing fields, you have a different error ("Model output doesn't fit required format") with a different fix, covered at the end of this post.

## The root cause: one library loaded twice, so a type check fails

Inside n8n, `@langchain/core` — the library that defines message types like `BaseMessage` — was being loaded as both an ES module and a CommonJS module. Node therefore held two separate copies of the same library in memory. The Basic LLM Chain checks whether the model's reply is a `BaseMessage` with an `instanceof` test, and `instanceof` compares against one copy's class — so a genuine message created by the other copy fails the check.

When that check fails, the chain's output falls through to `getAgentStepsParser()`, code written for agent flows that expects an `AgentFinish` or an `AgentAction[]`. A plain chain answer is neither, so the parser throws `Failed to parse agent steps`. This explains every odd part of the reports: why a non-agent node throws an agent error, why the AI Agent node was unaffected, and why reconnecting the parser sub-node or editing the schema changed nothing — one reporter confirmed both dead ends before the update fixed it.

The fix (PR #33338, merged July 1, 2026) replaces the `instanceof` test with `BaseMessage.isInstance()`, which matches on a symbol shared across module copies. It shipped in **n8n 2.30.0** (July 7, 2026), with a backport to the 2.29.4 beta. Anything from 2.30.0 up is clear; a reporter confirmed the parser being called correctly again on 2.34.6.

![Anatomy figure: the double-loaded sorting gate](/figures/fix-n8n-failed-to-parse-agent-steps-sorting-gate.svg)

*Figure 1 — The sorting gate as a machine: the same message arrives carrying one of two identical-looking library keys (the ESM copy and the CommonJS copy of `@langchain/core`). The `instanceof` gate only recognizes its own key, so a genuine message is rejected and diverted down the agent-steps chute, where `getAgentStepsParser()` expects `AgentFinish` or `AgentAction[]` and throws. Notice the lit orange symbol stamp — `BaseMessage.isInstance()` matches on a shared symbol instead of a single copy's class, which is the PR #33338 fix in n8n 2.30.0.*

## Pick your fix

| Fix | What changes | Trade-off |
|---|---|---|
| **A. Upgrade to n8n 2.30.0 or later (preferred)** | The type check matches across module copies; no workflow changes needed | Requires an n8n upgrade and a restart |
| **B. Swap in an AI Agent node (bridge only)** | The agent node takes a different execution path and parses structured output on affected versions | Different node, different behavior — re-test output quality; treat as temporary |

Fix A is the entire fix: the reporters needed no workflow changes after upgrading. Use B only to keep a workflow running while you schedule the upgrade.

## Step 1 - Confirm you have this exact bug

Check three things before touching your prompt or schema:

1. **Version.** You are on an n8n version before 2.30.0. The original report was on 2.25.6. Check the version in the n8n editor, or on a Docker Compose install run `docker compose exec <n8n-service> n8n --version`, replacing `<n8n-service>` with your n8n service name from `docker-compose.yml`.
2. **Error text and node.** The failing node is a Basic LLM Chain with a Structured Output Parser, and the error is exactly `Failed to parse agent steps`.
3. **Raw output.** Open the failed execution and read the chat model sub-node's raw response. If it is valid JSON matching your schema and the run still failed, your prompt and schema are not the problem.

If all three hold, stop debugging the workflow. Rewiring the parser connection and schema tweaks are confirmed dead ends for this bug.

## Step 2 - Upgrade past 2.30.0

Back up first: export your workflows, back up the database, and make sure your `N8N_ENCRYPTION_KEY` is stored somewhere safe — without it, stored credentials cannot be decrypted after a restore. Then, on a Docker Compose install:

```bash
docker compose pull
docker compose up -d
```

`docker compose pull` downloads the current n8n image, and `docker compose up -d` recreates the containers on it. 2.30.0 is the minimum version containing the fix; pulling gets you a current release, which also clears it. The 2.29.4 beta contains the backport, but a current stable release is the safer target. After the containers restart, confirm the running version is 2.30.0 or later with the version check from Step 1.

> **Note:** test the upgrade on a copy of your instance first if the workflow is production-critical. The fix itself needs no workflow changes, but any upgrade can surface unrelated changes.

If you cannot upgrade yet, apply the bridge: replace the Basic LLM Chain with an AI Agent node, keep the same chat model and Structured Output Parser, and re-test. The original reporter confirmed the agent node handles the same structured-output setup on the affected version. Plan to swap back — or stay upgraded — once you are past 2.30.0, because the agent node runs a tool-calling loop your chain never asked for — and if that loop halts when a tool errors, that behaviour has its own fix in [AI Agent stopping when a tool fails or returns empty](/blog/fix-n8n-ai-agent-tool-fail-stop/).

## Step 3 - Verify the fix worked

Re-run the exact input that failed before the upgrade. The Structured Output Parser node must now execute — before the fix it was skipped entirely — and the chain output must carry the parsed fields your schema defines, with downstream nodes receiving the values. Run one more input with different field values to confirm the parser is validating, not just passing text through.

If the run now fails with "Model output doesn't fit required format" instead, the version bug is gone and you are looking at a genuine model-output problem: read the raw response and check for a sentence before the JSON, markdown code fences, a null or wrong-typed field, or a missing required field. That error is fixed in the prompt and schema, not the version. For the related tool-call validation failure, see [our guide to the AI Agent trigger-fields error](/blog/fix-n8n-ai-agent-trigger-fields-leak-into-tool-calls/). And if the AI Agent node you bridged to starts failing on turn 3 or forgetting between runs, see [AI Agent memory errors: "role tool" 400s, replayed tool calls, and amnesia](/blog/fix-n8n-ai-agent-memory-errors/) — those failures live in the memory replay, not the parser.

## Prevent it next time

Treat error text that names a feature your node does not use as a version clue. "Agent steps" from a node with no agent loop was the tell here, and it pointed at library internals, not at the workflow. When a parser error appears, read the raw model output first and check your n8n version second — before rewriting prompts or schemas. Both reporters who skipped that order spent their time on changes that could not help.

Finally, keep self-hosted n8n on a current stable release. This bug lived in a library-loading detail that no workflow edit could reach; staying current is what keeps that class of failure off your instance.

## Key Takeaways

1. **The error is a version bug, not a prompt bug.** On versions before 2.30.0, `@langchain/core` loads twice (ESM + CommonJS), `instanceof BaseMessage` fails, and Basic LLM Chain output falls into agent-step parsing (GH #29903).
2. **The signature is unmistakable.** Exact error `Failed to parse agent steps`, parser node never reached, raw model output valid, AI Agent node unaffected.
3. **Upgrade to 2.30.0 or later.** PR #33338 replaces the check with `BaseMessage.isInstance()`; no workflow changes are needed after upgrading.
4. **Reconnecting nodes and editing schemas do not help.** Both are reporter-confirmed dead ends for this bug — check version and raw output first.

Next step: check your n8n version now. If it is before 2.30.0 and a Basic LLM Chain with a Structured Output Parser is failing, schedule the upgrade, then re-run the failing input to watch the parser execute.

*Sources: [community.n8n.io — Failed to parse agent steps](https://community.n8n.io/t/failed-to-parse-agent-steps/298911); [community.n8n.io — Fixing "Failed to parse agent steps" with Basic LLM Chain and Structured Output Parser](https://community.n8n.io/t/tutorial-fixing-failed-to-parse-agent-steps-with-basic-llm-chain-and-structured-output-parser/310501); [GH #29903](https://github.com/n8n-io/n8n/issues/29903).*
