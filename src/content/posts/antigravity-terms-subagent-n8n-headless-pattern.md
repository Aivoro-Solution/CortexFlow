---
title: "Google Now Lets Other Agents Call Antigravity — Wire It Into n8n Without Breaking the Rules"
description: "Google's Dec 1, 2026 Antigravity terms let other harnesses call it as a subagent. Allowed routes, bans that stay, and the safe n8n pattern."
date: 2026-12-02
category: news
tags: ["antigravity", "n8n", "ai agents", "google", "agent harness"]
draft: false
featured: false
image: "/og/antigravity-terms-subagent-n8n-headless-pattern.webp"
---

"antigravity" is a rising related query for "MCP server" in Google Trends Explore (US, past 7 days, +60%, checked December 2, 2026). The dated event behind the interest is a rules change: on December 1, 2026, Google rewrote the Antigravity terms so other agents may call Antigravity as a subagent, and a violation now risks your Antigravity access — not your whole Google account.

That matters because the old wording treated almost any third-party access as a breach, which made a viral account-ban scare on November 29 look like an Antigravity punishment. By the end of this article you will know exactly which setups the new terms allow, which ones stay forbidden, and how to call Antigravity from an n8n workflow through the route Google actually permits.

## What changed on December 1

Antigravity is Google's agentic development platform — an app, a CLI, an SDK, and an IDE surface built around a coding-agent harness. A harness is the runtime that wraps a model: it holds the tools, the permissions, and the conversation loop, so the model can act instead of only answering.

The new text sits in clause 6 of the [Google Antigravity Additional Terms of Service](https://antigravity.google/terms/). The clause does two things. First, it names the abuse patterns that stay banned. Second, it adds a sentence the old terms never had: running the unmodified Antigravity harness through its supported interfaces is permitted.

Varun Mohan, who leads Antigravity at Google, announced the update on X at about 04:00 Berlin time on December 1, saying the previous terms "caused some confusion" and that developers may now call the AGY harness from other harnesses. A [line-by-line comparison](http://i10x.ai/news/google-antigravity-terms-update-other-harnesses-allowed-what-changed) of the November 29 and December 1 terms and FAQ confirms the change is in the operative text, not just in the announcement.

## The four permitted routes

Clause 6 permits four ways of reaching the harness, as long as the harness itself stays unmodified:

1. **A third-party user interface** wrapping Antigravity through the Agent Client Protocol — a different window, Google's runtime underneath.
2. **A tool or subagent call from another harness** — for example, Claude Code or Codex handing a task to Antigravity and reading back the result.
3. **The Antigravity CLI in headless mode** — the `agy -p` pattern, run from your own scripts, CI, or another harness.
4. **Supported customization** — custom agents, MCP servers (MCP is the Model Context Protocol, an open standard for exposing tools to AI models), skills, rules, hooks, plugins, and supported prompt extensions.

The common thread: Antigravity does the work, inside its own runtime, with its own sign-in. Where the request starts no longer decides legality.

## The three bans that stay

The same clause keeps three prohibitions, and they are the ones that used to catch people:

- **No credentials outside the runtime.** Using entitlements or credentials such as OAuth tokens directly within third-party software, tools, or services outside the official Antigravity runtime is banned. A tool that logs in with your Antigravity account and then calls Gemini directly — the OpenClaw pattern — is still a breach.
- **No runtime bypass, no raw model proxy.** Modifying or bypassing the Antigravity runtime, or repurposing the harness to act as a raw model proxy for an external agent loop or inference backend, is banned. Your Antigravity plan is not a cheap Gemini API key.
- **No shared entitlements.** Sharing, pooling, or reselling individual entitlements across multiple users is banned.

The penalty also changed. Violations may now result in suspension of your Antigravity access with an appeal path for re-enablement, and the terms state this will have no impact on your broader Google account. The old wording threatened suspension or termination of Antigravity and Gemini CLI accounts, which is why the November 29 scare spread: a developer's disabled-account post went viral, his own follow-up said the cause was an inactive account plus a trial activation tripping fraud signals (3.1 million views by December 1), and Sundar Pichai confirmed automated account-security signals — not Antigravity usage — caused the lockdown. The new clause does not switch off Google's normal account protection; it only scopes what an Antigravity terms violation can cost you.

![Anatomy figure: the permit gate](/figures/antigravity-terms-subagent-n8n-headless-pattern-permit-gate.svg)

*Figure 1 — The permit gate: the harness carriage passes through the official gate on its rails — the four permitted routes — while the side slot that would extract a token key stays shuttered. Notice the lit gate arm: legality now depends on the harness doing the work inside its own runtime, not on where the request started. The readout carries the real numbers from clause 6: December 1, 2026, four permitted routes, three forbidden moves, one penalty scope.*

## Why this is worth money, in one calculation

Until now, the safe way to bring Gemini 4 Neon into another harness was an API key. Neon lists at $3 per million input tokens and $15 per million output tokens. A subagent task that reads 200,000 tokens and writes 20,000 therefore costs about $0.90 through the API ($0.60 of input plus $0.30 of output). Calling the unmodified harness as a subagent instead lets a team use the Antigravity plan it already pays for. That estimate comes from the i10X comparison, computed from the Neon list prices — it is arithmetic, not a benchmark.

Two questions stay open, and the terms do not answer them: whether accounts suspended under the old wording get reviewed again automatically, and how plan quotas behave when another harness fires many headless calls in parallel. Treat both as unknown until Google says otherwise.

## The safe n8n pattern: call the harness, never the token

n8n cannot hold your Antigravity sign-in, and after December 1 it does not need to. The permitted shape is: n8n starts the official runtime on a machine where Antigravity is installed and signed in, Antigravity does the work, n8n reads the result.

**Prerequisites:** an Antigravity plan with the CLI installed on a machine n8n can reach (the same host, or a host you can run commands on), and an n8n workflow with a node that can execute a command there, such as Execute Command or SSH.

**Example terminology:** `<agy-host>` is the machine running Antigravity; `<task-prompt>` is the single task you hand to the harness; `<result-file>` is where the run's output lands for n8n to read.

## Step 1 - Keep the sign-in on the Antigravity machine

Install and sign in to Antigravity on `<agy-host>` through Google's own flow. Nothing from that sign-in — no OAuth token, no cookie, no copied credential — goes into an n8n credential or an environment variable. This is the line clause 6 draws, and it is the whole design constraint.

You should see: Antigravity runs interactively on `<agy-host>` under your account, and n8n holds no Antigravity secret at all.

## Step 2 - Hand one task to the headless CLI

From n8n, run the CLI headless on `<agy-host>` with one bounded task:

```bash
agy -p "<task-prompt>" > <result-file>
```

The `-p` flag is the headless prompt mode the updated terms name as permitted, including when another harness calls it. One task per call keeps the run auditable: the prompt in, the result out, nothing pooled across users.

You should see: `<result-file>` contains the harness's answer for that one task, and the Antigravity usage panel on `<agy-host>` shows the run against your plan.

## Step 3 - Gate anything that writes

Treat the subagent's output as a draft, not an action. If the result would change a file, a ticket, or a record, route it through a Wait node or an approval step before the write executes. The harness is allowed to think and propose; your workflow still decides what lands.

You should see: a run where the subagent proposes a change and the workflow pauses for approval instead of applying it.

## Step 4 - Cap the calls and keep the receipts

Google has not said how quotas behave under many parallel headless calls, so serialize first: one subagent call at a time per workflow, with the prompt, the result, and the timestamp logged. If quota becomes the bottleneck, that log is the evidence you need to decide between a bigger plan and the API route.

You should see: a run log where every subagent call can be matched to its prompt and result.

If what you actually want is raw Gemini inside n8n's own agent loop, the terms point you back to the API: use a Gemini API key from Google AI Studio or Gemini Enterprise, which is the route our [Gemini 4 Neon wiring guide](/blog/gemini-4-neon-n8n-agent-wiring/) already covers. And if you are connecting MCP servers to n8n agents more generally, start with [how to connect an MCP server to n8n](/blog/how-to-connect-mcp-server-n8n/).

## What did not change

Three things the December 1 rewrite left alone:

- **Data use.** Interactions are still recorded and used to evaluate and improve Google products and machine-learning technologies; Google employees and contractors may review them. You can change the preference in settings, and you can request deletion, but even with telemetry off Google still uses your data to provide the service, process feedback, and keep Antigravity safe. Do not submit confidential information you would not want a reviewer to see.
- **Your responsibility for the agent.** Clause 4 still makes you solely responsible for the actions your AI agents perform and for supervising them in production. Permission to call the harness is not permission to skip the approval gate.
- **The product kept shipping.** The [official changelog](https://antigravity.google/docs/changelog) lists a November 30, 2026 release adding plan-upgrade prompts to the model selector and drag-in links and conversations (4 improvements, 7 fixes), plus a second release with a floating composer in maximized panels, expanded Auto mode edits, and voice context carried into local conversations (13 improvements, 26 fixes). New versions roll out gradually, so your surface may lag the changelog by a few days.

## Limits of this article

This pattern is verified from the official terms, the official changelog, and a dated line-by-line comparison of the old and new text — it was not live-tested with an Antigravity plan calling `agy -p` from n8n. Quota behavior under parallel headless calls and the fate of old suspensions are unstated by Google as of December 2, 2026. Terms also change without a version number on the page, so re-read clause 6 before you build a business process on it.

## FAQ

### Can Claude Code or Codex call Antigravity now?

Yes, if the Antigravity harness is unmodified and does the work inside its own runtime. Calling it as a tool or subagent from another harness is one of the four routes clause 6 permits.

### Can I put my Antigravity login token into n8n or another tool?

No. Using Antigravity credentials such as OAuth tokens directly within third-party software outside the official runtime is still banned. Keep the sign-in on the Antigravity machine and call the runtime instead.

### Can I use my Antigravity plan as a cheap Gemini API?

No. Repurposing the harness as a raw model proxy for an external agent loop or inference backend is banned. For raw Gemini in your own loop, use a Gemini API key from Google AI Studio or Gemini Enterprise.

### What happens if I break the Antigravity terms now?

Violations may result in suspension of your Antigravity access with an appeal path for re-enablement, and the terms state this has no impact on your broader Google account. Google's general account-security systems still operate independently.

## Key Takeaways

1. **December 1, 2026 flipped the default** — running the unmodified Antigravity harness through supported interfaces (Agent Client Protocol UI, subagent calls, headless CLI, supported customization) is now explicitly permitted.
2. **The bans moved to the token, not the doorway** — OAuth credentials outside the runtime, runtime bypass or raw-model-proxy use, and shared entitlements stay forbidden.
3. **The penalty is scoped** — suspension of Antigravity access with an appeal path, and no impact on your broader Google account.
4. **The n8n pattern is call-the-runtime** — sign in on the Antigravity machine, run one headless task per call, gate writes behind approval, serialize calls, and log every receipt.
5. **Two unknowns remain** — parallel-call quota behavior and automatic review of old suspensions are unstated; design as if quotas are tight until Google says otherwise.

Next step: re-read clause 6 of the [Antigravity terms](https://antigravity.google/terms/) against your current setup, then run one headless task from a test workflow and check the usage panel before you wire it into anything that writes.
