---
title: "OpenCode 2.7 Agent Permissions: Add the opencode_api Rule"
description: "OpenCode 2.7 moved API calls out of shell rules. Add an opencode_api deny rule to restricted agents, or a no-shell agent can delegate shell work."
date: 2026-12-31
category: ai-agents
tags: ["opencode", "ai-agents", "permissions", "n8n", "automation-safety"]
draft: false
featured: false
image: "/og/opencode-27-agent-permissions-n8n-audit-pattern.webp"
---

If you run a restricted OpenCode agent — one that may read code but not run shell commands — add an `opencode_api` deny rule before you upgrade to 2.7. Version 2.7.0, released December 29, 2026, moved calls to OpenCode's own API out from under your `shell` rules and into a new permission that restricted custom agents get as allowed by default. Searches for "opencode 2.7 ai agent permissions" rose 2,550% in the US over the past 7 days in Google Trends (and 1,800% worldwide), which tells you builders found the same line in the release notes we did.

OpenCode is the open-source coding agent we covered when [OpenCode 2.4 turned automations on by default](/blog/opencode-240-automations-n8n-safety-pattern/). This release is the mirror image of that one: the feature is genuinely useful, the vendor documented the catch, and the catch is still easy to miss because it is one bullet in a long upgrade list.

## What changed in OpenCode 2.7?

Code Mode scripts — small programs the model writes and OpenCode runs through its `execute` tool — can now call OpenCode's own API directly, and a new `opencode_api` permission governs those calls instead of your shell rules. The [official 2.7.0 release notes](https://github.com/anomalyco/opencode/releases) put it plainly: `opencode://` requests use `opencode_api` (for example `POST /api/session`) instead of `shell` rules for `opencode api`, and you should add an `opencode_api` rule if you restrict `shell` or run locked-down custom agents.

```js
const r = await fetch("opencode:///api/session");
return r.status;
```

That snippet is the whole feature: a script inside one agent session asking OpenCode to list, create, or prompt other sessions. The routes are allowlisted — sessions, automations, projects, worktrees, models, MCP connections — not the entire API. Handing work to another session and waiting for the answer is a real workflow, and we would use it. The problem is only who else can use it: any custom agent whose rules never mention the new action.

Two defaults soften the landing, and both are worth knowing. The built-in `plan` agent denies `opencode_api` by default, matching its read-only stance. And requests targeting other directories still check `external_directory`, while saved approvals match the specific route pattern rather than the whole API surface.

## Why doesn't my shell deny rule cover this anymore?

Because the check moved to a different action name, and OpenCode's permission model starts from allow. Every agent, including custom ones, begins with a base policy whose first rule is `{ "action": "*", "resource": "*", "effect": "allow" }`, and the last matching rule wins — that is the model in the [official permissions documentation](https://opencode.ai/docs/permissions). A deny list written last month names `shell`, `edit`, and `subagent`. It says nothing about `opencode_api`, so the new action falls through to the base rule, which says yes.

![Fig 1 — The two-lane permission gate: the shell lane is barred by the deny rule a restricted agent already had, while the new opencode_api lane stands open by default and the orange token — a Code Mode script delegating work to a new session — has already passed through to the session cards. The dial rests on allow, the base rule every agent starts with.](/figures/opencode-27-agent-permissions-n8n-audit-pattern-permission-gate.svg)

This is not theory. An independent lab test published December 30 ran the official Linux builds of 2.6.7 and 2.7.0 against the same restricted "reviewer" agent (deny `edit`, `shell`, and `subagent`) with a fake local model sending an identical tool call. On 2.6.7 the delegation was blocked with `Permission denied: shell`. On 2.7.0, same config, the script created a new session with the full-access `build` agent and a shell command ran — no approval question. Adding the `opencode_api` deny blocked it again, and the built-in `plan` agent was blocked throughout. The full setup and results are in [the test write-up](https://blog.karthickdk.com/posts/opencode-2-7-opencode-api-permission-restricted-agents-test/); treat it as one careful reproduction on Linux, not a claim that a real model will do this unprompted.

| Setup | Result in the Dec 30 lab test |
|---|---|
| 2.6.7, reviewer agent | Blocked: `Permission denied: shell` |
| 2.7.0, same config | Command ran via a delegated `build` session |
| 2.7.0, old V1 config (`bash: deny` etc.) | Command ran |
| 2.7.0, `experimental.opencode_api: false` | Command ran — the flag graduated and is now ignored |
| 2.7.0, reviewer + `opencode_api` deny | Blocked |
| 2.7.0, built-in `plan` agent | Blocked |

The row that should worry automation builders is the fourth one. The `opencode_api` experimental flag graduated to always-on in 2.7.0 along with `subagent_join`, `codemode_shell_timeout`, `compaction_jobs`, and `litellm_gateways`, and leftover `experimental.<flag>` entries are ignored — so a `false` opt-out you set earlier no longer applies, silently.

## Who is affected, and who is not?

You are affected if you defined custom agents by listing what they must not do — deny `shell`, deny `edit` — and left everything else open, because the new action inherits the base allow. You are not affected if you use the built-in `plan` or `explore` agents, or if your agents start from deny-everything and allow specific actions, because a wildcard deny already covers actions that did not exist when you wrote it.

That distinction is the same one we keep hitting in n8n work: [agent guardrails](/blog/n8n-2430-agent-guardrails-release/) only hold when the default is closed. A deny list is a list of yesterday's action names. The next release can always add a name your list has never heard of, and under an allow-by-default base rule, the new name is permitted until you say otherwise.

## How do I fix my restricted agents?

Add one rule as the last entry in each restricted agent's `permissions` array, before upgrading, so there is no window where the old config runs on the new version. Order matters because the last matching rule wins, and agent rules are appended after global rules.

```jsonc
{ "action": "opencode_api", "resource": "*", "effect": "deny" }
```

If the agent legitimately needs to read session state, allow reads only — deny everything first, then allow `GET` routes after it, in that order:

```jsonc
{ "action": "opencode_api", "resource": "*", "effect": "deny" },
{ "action": "opencode_api", "resource": "GET /api/*", "effect": "allow" }
```

Know what that second option grants: listing sessions includes reading their messages, so a read-only reviewer can read every other session's history. For shared machines and CI runners, the stronger move is a top-level policy, which sits above all agent rules and can only turn allow or ask into deny, never grant access:

```jsonc
"policies": [
  { "action": "tool.use", "resource": "opencode_api:*", "effect": "deny" }
]
```

The policy version also covers the agent work gets delegated to, which a per-agent rule does not. The durable fix, though, is to rewrite restricted agents as allowlists — deny `*` first, then allow `read`, `grep`, and `glob` — so the next new action is closed by default. One trap in that pattern: a broad `read` allow placed after the base policy also allows `.env` files, because it overrides the base rule that asks first, so add explicit `*.env` and `*.env.*` denies at the end.

## How do I audit every agent I already have?

Run `opencode debug agents` in each project — it prints every agent with its final resolved rules, including old V1 files and Markdown agents — and check whether any agent that denies `shell`, `edit`, or `subagent` still resolves `opencode_api` to allow or ask while `execute` is available. Projects can define their own agents, so one check at the top level is not enough; run it per project, and wire it into CI so a new restricted agent cannot merge without the rule.

Then keep one negative test: a request that must fail, run after every upgrade. Ask your reviewer agent to create a session through the API and confirm it is refused. Permission systems for agents change every few weeks, and a deny rule you have never seen deny anything is a hope, not a control. This is the same fail-closed instinct behind [approval gates that treat silence as a no](/blog/claude-duet-team-default-on-n8n-approval-gate-pattern/) — the gate is only real when you have watched it stay shut.

If you orchestrate agents from n8n rather than a terminal, put the same check in front of the action itself: our [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) runs kill-switch, idempotency, budget, and rate checks before any outbound agent action fires, which is the layer that still protects you when a tool's own permission model shifts under you.

## What else in 2.7 can bite during the upgrade?

The standalone `webfetch` tool is gone: fetching a page is now `fetch()` inside Code Mode, still gated by the `webfetch` permission, and the built-in `explore` agent now allows `execute` by default so it keeps working. A custom agent that denies `execute` but allows `webfetch` loses web access silently — the tool simply is not in its list, with no error. Check any research or browsing agent after upgrading, and allow `execute` explicitly where fetching is intended.

Smaller items worth a glance: Code Mode shell commands now default to a 10-minute timeout (pass `0` to disable), session and worktree tools enforce permission checks including `edit` for `worktree_create`, and `opencode api` no longer appends a trailing newline when stdout is not a TTY, which can break scripts that parse its output line by line. None of these is dangerous; all of them are the kind of change that surfaces as a mysteriously hanging or empty automation at 2 a.m.

## FAQ

### Does OpenCode 2.7 let a no-shell agent run shell commands directly?

Not directly — the reviewer still has no shell tool. The gap is delegation: a Code Mode script can ask the API to start a new session with a full-access agent, or switch its own session to another agent, and that session's shell does the work. Denying `opencode_api` closes both paths.

### Is this a security vulnerability in OpenCode?

The vendor documented the change and the required rule in the 2.7.0 upgrade notes, so it is a documented breaking change rather than a hidden flaw. The risk is operational: nothing warns you at upgrade time, an old experimental opt-out is silently ignored, and a config that was safe on 2.6.7 is not safe on 2.7.0 unchanged.

### Should I allow GET routes so my agent can check session status?

Only if you accept that session reads include other sessions' messages. For a reviewer or summarizer that is often acceptable; for anything handling client work on a shared machine, deny the whole action and pass status in through your own workflow instead, where you control exactly what is shared.

### What is the safest default for new restricted agents?

Start from deny-everything and allow named actions one by one. An allowlist survives new permission actions because unknown names resolve to your wildcard deny, while a deny list silently permits every action invented after you wrote it. Re-check with `opencode debug agents` after each upgrade either way.

## Key Takeaways

1. **The check moved, your rule did not** — 2.7.0 governs API calls with `opencode_api`, not `shell`, and restricted custom agents inherit the base allow rule for the new action.
2. **One line fixes it** — add an `opencode_api` deny as the last rule of every restricted agent before upgrading; use a top-level policy on shared machines and CI.
3. **Old opt-outs are dead** — `experimental.opencode_api: false` is ignored now that the flag graduated to always-on.
4. **Allowlists outlive releases** — deny `*` first, then allow specific actions, and keep a negative test that must fail after every upgrade.
5. **Check the webfetch trap too** — agents that deny `execute` lost direct web fetching in 2.7, silently.

Next step: run `opencode debug agents` in your busiest project today and look at what your most restricted agent actually resolves to. If `opencode_api` is not denied, you have found the gap before an upgrade finds it for you.

Related, same week: [Claude's Umber Finch fingerprinting test](/blog/claude-umber-finch-spyware-n8n-audit-pattern/) is the disclosure version of this lesson — a silent change under existing trust, found by outsiders first.
