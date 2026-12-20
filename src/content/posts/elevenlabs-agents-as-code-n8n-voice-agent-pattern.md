---
title: "ElevenLabs Now Lets You Define a Voice Agent in Code — Wire the Push Pattern Into n8n"
description: "ElevenLabs' Nov 23, 2026 agents-as-code release puts settings, tools and workflow in one definition. The push pattern, the catches, and the n8n wiring."
date: 2026-12-03
category: news
tags: ["elevenlabs", "n8n", "voice agents", "ai agents", "sdk"]
draft: false
featured: false
image: "/og/elevenlabs-agents-as-code-n8n-voice-agent-pattern.webp"
---

"elevenlabs" is a Breakout rising related query for "n8n" in Google Trends Explore (US, past 30 days, checked December 3, 2026). The dated event behind the interest is a developer-workflow release: on November 23, 2026, [ElevenLabs](https://try.elevenlabs.io/cortexflow) listed "Agents as code" in its changelog, shipped in the Python and JavaScript SDKs from version 2.80.0.

That matters because building an ElevenAgents voice agent by hand means assembling three separate things — a large nested config, webhook and client tools created one by one, and a workflow that refers to those tools by ID — then copying the returned IDs into the right places. By the end of this article you will know what one `push()` call actually does, where the pattern stops, and how to wire a code-defined voice agent into n8n so the agent talks and n8n does the deterministic work.

## What agents as code changes

ElevenAgents is ElevenLabs' voice-agent platform: you configure a prompt, a voice, tools the agent can call mid-call, and a workflow graph that routes the conversation. Before this release, the SDK way to build one was a sequence of separate calls — create each tool, keep its ID, create the agent with those IDs attached, update the workflow with the same IDs again.

The November 23 release collapses that sequence into one definition. An `Agent` object holds the agent's settings, its tools, and its workflow together, and `agents.push()` creates or updates every webhook and client tool the agent uses, then the agent itself, with the tool IDs filled in for you. The docs name the two failure modes this removes: a missing ID that only surfaces once the agent runs, and a setup script that creates duplicate tools every time someone runs it twice.

![Anatomy figure: the code press](/figures/elevenlabs-agents-as-code-n8n-voice-agent-pattern-code-press.svg)

*Figure 1 — The code press: one definition card (settings, tools, workflow) passes the validate gate before anything is written, the push press stamps out the tools and fills in their IDs, and the git drawer records those IDs so the next run updates instead of duplicating. Notice the lit gate arm at the front: validation runs before any request, so an invalid agent writes nothing. The readout carries the real numbers: November 23, 2026, SDK v2.80.0, one definition, validate before write, and the 100,000-character Eleven v4 request limit from the same changelog entry.*

## How push() behaves, step by step

**Validation runs before any request.** `push()` calls `agent.validate()` first, so an invalid agent writes nothing at all. Validation needs no API key, which means a CI job can check every agent in a project on each pull request and push on merge. When validation fails it raises an `AgentValidationError` whose `issues` list every problem found, not just the first one.

**Tools are matched by name, inside your agent only.** With an agent ID, push lists the tools that agent already uses and matches them by name. A tool with the same name that belongs to another agent is never touched. For each tool the result reports one of four actions — created, updated, unchanged, or detached — so a re-run touches only what changed. A detached tool is removed from the agent but not deleted, because another agent may still use it.

**Partial failures are reported, not hidden.** If a request fails partway through, `push()` raises an `AgentPushError` whose result lists the tools it had already created. You get a receipt of what exists instead of a half-built agent you have to discover by hand.

**The definition can live in git.** `AgentProject` reads and writes the ElevenLabs CLI's project layout — `agents.json`, `tools.json`, and one config file per agent and tool under `agent_configs/` and `tool_configs/`. The project records each agent's and tool's ID, so running a script again updates them instead of making copies, and `agents.pull()` brings an agent built in the dashboard into the repo. The same repository works with the SDK and with `elevenlabs agents push`. One limit is stated plainly in the SDK: AgentProject supports JSON configs only for now, and a project using YAML or TOML configs raises an error.

The same release also rebuilt the pieces underneath the definition. Workflows are written with chained verbs — `converse()` for a subagent node, `tool()` for a node that runs tools, `transfer()` for a handoff, `end()` for the close — with `when()` opening conditional branches and `build()` checking the whole graph before anything ships. Tools are defined the same way, and every schema property takes its value from exactly one source: the LLM, a dynamic variable, a constant, the system, or nothing. A property with two value sources fails validation instead of failing on a live call.

## The catch that reaches your deployed clients

One warning in the SDK documentation deserves its own paragraph. A client tool's schema is stored on the server with the tool, and every client that talks to the agent gets the same schema — including copies of your app still running an older version. A pushed change reaches all of them right away. Adding an optional parameter is safe; renaming or removing a parameter, changing its type, or making it required breaks clients already deployed. The documented fix is to ship that kind of change under a new tool name, such as `add_to_cart_v2`, and remove the old tool once no client uses it.

The November 23 changelog entry carried three more changes worth knowing. Swift SDK v4.0.0 is the first stable release of the redesigned SDK for ElevenAgents conversations, built around one reusable `ConversationClient`. Text-to-speech requests to Eleven v4 and Eleven v4 Turbo now accept up to 100,000 characters, up from 10,000. And ElevenAgents gained four new LLM options: GPT-6.2 Sol, GPT-6.2 Astra, Gemini 4 Hydrogen, and Gemini 4 Neon.

## The n8n pattern: the agent talks, n8n acts

A voice agent is good at conversation and bad at being a system of record. The pattern below keeps ElevenLabs on the talking side and puts n8n on the acting side, with the code-defined agent as the contract between them.

**Prerequisites:** an ElevenLabs account, the Python or JavaScript SDK at v2.80.0 or newer, a git repository for the agent project, and an n8n instance reachable over HTTPS for webhook tools.

**Example terminology:** `<n8n-webhook-url>` is the production URL of an n8n Webhook node; `<agent-id>` is the ID returned by your first push, recorded in `agents.json` after that.

## Step 1 - Define the agent and its tools in one file

Write the agent definition with its webhook tools pointing at n8n. A read tool such as `get_order` calls an n8n workflow that looks the order up and returns a short JSON answer the agent can speak. Keep each tool's schema narrow: one value source per property, optional only where the caller may genuinely not know the answer.

You should see: one file a reviewer can read top to bottom — prompt, voice, tools, workflow — with no tool IDs pasted in by hand.

## Step 2 - Validate in CI before anything ships

Run `validate()` in your pull-request checks. It needs no API key, so the check is free and fast, and it catches the structural mistakes — duplicate tool names, a workflow that fails graph validation, a schema property with two value sources — before they reach a caller.

You should see: a pull request that breaks the agent definition fails its checks with a list of issues, and nothing in ElevenLabs changes.

## Step 3 - Push on merge, and keep the receipt

On merge, run the push and store the result. The per-tool actions (created, updated, unchanged, detached) are your deploy receipt: they tell you exactly what the release changed. If a push fails partway, the error's result names the tools already created, so you fix forward instead of guessing.

You should see: a second push of the same definition reporting every tool as unchanged, with no duplicates in the dashboard.

## Step 4 - Put writes behind an n8n approval gate

Let the agent read freely through webhook tools, but route anything that changes state — refunds, bookings, record updates — through an n8n workflow that drafts the action, pauses at a Wait node or approval step, and executes only after a human confirms. The voice agent proposes; n8n disposes. This is the same separation we use for other agent tool layers, and it matters more on a phone call, where a confident mishearing can otherwise become a real refund. Our [AI Voice Agent for Lead Calling & Appointment Booking](/templates/ai-voice-agent-lead-calling/) template applies the same split to outbound calls: the AI qualifies the lead, a human approves the call, and the booking lands on the calendar only after that check.

You should see: a test call where the agent offers a refund, the workflow pauses, and the refund exists only after approval — with the transcript, the draft, and the result in the execution log.

## Step 5 - Version breaking tool changes, then listen to test calls

When a tool schema must change incompatibly, push it under a new name (`issue_refund_v2`) and retire the old tool after deployed clients move. Then do the step validation cannot do: place test calls and listen. Code review catches config mistakes; it does not tell you how the agent sounds, how it handles an interruption, or whether the workflow routes a confused caller to a human.

You should see: test-call recordings attached to the release, not just a green CI check.

If you are choosing between voice platforms before committing to this pattern, our earlier [Vapi and n8n voice-agent wiring guide](/blog/vapi-n8n-voice-agents-vapicon-2026/) compares the orchestration side, and the [VoiceStudio local alternative](/blog/voicestudio-local-elevenlabs-alternative-n8n/) covers the self-hosted end of the trade-off.

## Limits of this article

This pattern is verified from ElevenLabs' official Python SDK documentation and its November 23, 2026 changelog entry as reported on December 3, 2026. It was not live-tested against an ElevenLabs account pushing an agent wired to n8n. Agents as code is an SDK workflow: it helps teams that deploy often and want a diff for every change, and it adds little for a team that wants calls running next week without maintaining scripts and CI. AgentProject reads JSON configs only for now. Validation checks structure, not conversation quality, telephony behavior, or per-minute cost once model and phone charges are added up — price those before you build a business process on the pattern.

## FAQ

### What is agents as code in ElevenLabs?

It is a way to define an ElevenAgents voice agent — its settings, tools, and workflow — in one code definition with the Python or JavaScript SDK (from v2.80.0), then create or update everything with one `agents.push()` call that fills in the tool IDs.

### Does pushing an agent twice create duplicate tools?

No. Push matches tools by name among the tools that agent already uses, leaves matching tools unchanged, updates changed ones, creates missing ones, and reports each as created, updated, unchanged, or detached.

### Can I validate an ElevenLabs agent in CI without an API key?

Yes. `validate()` runs locally with no API key, and `push()` runs it before any request, so an invalid agent writes nothing.

### What happens to a tool my agent stops using?

It is reported as detached: removed from the agent, but not deleted, because another agent may still use it.

### How does this connect to n8n?

Through webhook tools. The agent definition points a tool at an n8n Webhook node; n8n runs the lookup or the approved write and returns the result the agent speaks. The definition lives in git, so the contract between the agent and n8n is reviewable like any other code.

## Key Takeaways

1. **One definition, one push.** From SDK v2.80.0, an ElevenLabs voice agent's settings, tools, and workflow live in a single `Agent` definition, and `push()` creates or updates everything with IDs filled in.
2. **Validation is free and first.** `validate()` needs no API key and runs before any request, so CI can reject a broken agent before a caller ever hears it.
3. **Re-runs are safe, receipts are explicit.** Tools are matched by name inside your agent only, reported as created, updated, unchanged, or detached, and partial failures name what was already created.
4. **Schema changes reach live clients instantly.** Ship incompatible tool changes under a new tool name, and retire the old one after clients move.
5. **Let the agent talk and n8n act.** Webhook tools into n8n, writes behind an approval gate, and test calls you actually listen to — validation checks structure, not sound.

Next step: take one existing dashboard agent, pull it into a git project with `agents.pull()`, and run validation in CI for a week before you push anything. That tells you whether your team's changes are frequent enough to earn the code workflow. For the input side of the same problem — a spoken instruction that can start work — see [how Claude Quick Write's voice tasks get gated in n8n](/blog/claude-quick-write-voice-tasks-n8n-approval-gate-pattern/).
