---
title: "Anthropic Says Your Agent Harness Is Hobbling the Model — Audit Your n8n Agent Before You Add Another Rule"
description: "\"anthropic unhobbling agent harnesses\" is up 3,800% in US searches. Anthropic's Dec 8 playbook measured old rules costing 11–89% more per ticket."
date: 2026-12-14
category: ai-agents
tags: ["anthropic", "claude", "ai agents", "n8n", "agent harness"]
draft: false
featured: false
image: "/og/anthropic-unhobbling-agent-harnesses-n8n-audit-pattern.webp"
---

"anthropic unhobbling agent harnesses" is up **3,800%** as a rising related query for "AI agent" in Google Trends Explore, US, past 7 days, checked this evening. It was +400% this morning, so interest is still climbing. The dated event behind it is Anthropic's December 8, 2026 playbook, ["Unhobbling agent harnesses"](https://claude.dev/blog/unhobbling-agent-harnesses/), and its argument is uncomfortable for anyone who builds agents in n8n: much of the structure you wrapped around the model was a patch for a weaker model, and now that patch mostly costs money.

A harness is everything around the model — the system prompt, the tools, the sub-agents, the checks, the budgets, and the loop that keeps the agent running. In n8n that is your AI Agent node's system message, your tool descriptions, your reviewer nodes, and your retry and approval wiring. Anthropic's claim is not "remove the guardrails." It is that the right amount of structure — its "goldilocks zone" — moves with every model generation, so a harness tuned for last year's model is mis-tuned for this year's.

By the end of this article you will know which nine anti-patterns Anthropic measured, what each one cost on its benchmark, which structure must stay, and a safe order for auditing your own n8n agent.

## What Anthropic actually measured

To price the old rules, Anthropic built a toy support-desk benchmark: 44 customer tickets handled by Claude Opus 5.5, with tools to look up orders, issue refunds, and escalate. It then planted one old-style rule at a time and measured cost per ticket. Each test had its own baseline, so the percentages below are directional and **do not add up** — a caveat Anthropic's own charts make visible and independent coverage of the post repeats.

| Planted rule | Cost per ticket | Change |
|---|---|---|
| Look the order up again after any refund or escalation | 1.59¢ → 1.95¢ | about +23%, no accuracy gain |
| A reviewer checks every tool call | 1.81¢ → 3.42¢ | about +89%, no accuracy gain |
| Fact-finding must go to a specialist sub-agent | 1.63¢ → 2.52¢ | about +55% |
| "Be extra careful on every ticket" | 1.59¢ → 1.77¢ | about +11% |

The delegation result is the most telling. The specialist ran its own lookups, and Claude often looked up the same order anyway. The rule paid for the same work twice. The booster line did something similar: "be extra careful" did not make Claude more accurate, it made Claude add a refund-history check it did not need.

![An isometric harness press. A support ticket slides on a rail through an orange boundary gate that stays, removed rule cards stand in their slot, and a rotary dial marks the goldilocks zone of harness structure.](/figures/anthropic-unhobbling-agent-harnesses-n8n-audit-pattern-harness-press.svg)

*Fig 1 — The harness press. Remove the patch rules, keep the boundary gate; the dial is the goldilocks zone that moves with each model generation. Numbers from Anthropic's December 8, 2026 playbook: 9 anti-patterns, a per-tool-call reviewer at +89% cost, and a too-small token budget dropping late-shift resolution from 100% to 41%.*

## The nine anti-patterns, in three families

Anthropic groups the anti-patterns by what they do to the model.

**Patching a gap the model no longer has.** Verification rituals ("double-check your work") made sense when earlier Claude models declared work finished without checking it; starting with Opus 5, Anthropic says, models check their own work unprompted, and its prompting docs now recommend removing those instructions. Redundant review steps — an evaluator after every build stage — shrank to one check of the finished work by Opus 4.6. Reasoning scaffolds such as `<brainstorm>` tags or a dedicated think tool became mostly unnecessary once Claude 4 models could reason between tool calls natively; with Opus 5.5, Anthropic warns, instructions asking Claude to write out its reasoning may even cause a request to be declined.

**Telling the model how to solve the problem.** Fixed process guidance is the big one: for Opus 5 and Fable 5, Claude Code removed over 80% of its system prompt, including many fixed rules, with no measurable loss on coding evaluations. One example: a rule to avoid comments by default became a request to match the surrounding code's comment density, naming, and idiom — a goal with a reason instead of a step. Narrow tools set a ceiling the tool author decided in advance; in Anthropic's Fermat's Last Theorem formalization, agents given a shared SQL database instead of a messaging tool designed their own coordination tables, and a later run with general tools (git and SQL) finished faster on one-third of the output tokens — though that run started from parts of the earlier proof, so treat the drop as directional. Mis-calibrated sub-agents round out the family: across several enterprise deployments, Anthropic found a single agent using skills to manage its context often outperformed a pre-defined team of specialist sub-agents.

**Hiding or distorting resource signals.** This family did the most damage, and it went the other way — too little budget, not too much structure. Anthropic gave Claude a shift of 12 tickets and a 6,000-token budget shown as a countdown. Nothing enforced the limit, but as the countdown ran low, Claude wrapped up early and wrote hand-off notes nothing picked up: it resolved only 37 of 90 late-shift tickets (41%) across 18 shifts, against 90 of 90 with a 40,000-token budget. Budgets go stale the same way rules do — thinking was off by default in Opus 4.8 and earlier and is always on in Opus 5.5, so a budget sized for the old model is too small before anyone touches it. The same family covers giving the model no sense of elapsed time against a timeout, and boosters like IMPORTANT, MUST, and CRITICAL, which Anthropic now calls a secondary, uncalibrated effort signal; the effort parameter is the calibrated control.

## What must stay: boundaries, not patches

This is the part that is easy to misread. Anthropic's own checklist keeps several kinds of structure:

- **Checks on finished work**, run against clear completion criteria, with specific failures sent back and retries limited. What goes is the check after every step, not the check at the end.
- **Required approvals.** If Claude stops early, name the kinds of stops to avoid, "but keep required approvals."
- **Hard limits as backstops.** Do not starve the agent with a tiny budget, but keep a hard ceiling.
- **Narrow tools that enforce a boundary.** A tool that can only refund up to a set amount is a control, not a crutch. Keep it, and keep any narrow tool your tests show is useful.
- **A way to report problems** in unattended runs — a missing file, a credential that does not work, a tool that fails without an error.

The cleanest way to sort your own harness, and the read independent coverage of the post lands on: a **boundary** protects the world from the agent — permissions, approvals, spend caps, what data it may touch. Those live in code and stay. A **patch** protects the agent from itself — "double-check," "think step by step," "always use the specialist." Those are the rules to re-test every time the model changes.

## Step 1 - Inventory every rule and name the weakness it patched

Open your n8n AI Agent node and list every instruction in the system message, every reviewer or validator node, every forced delegation, and every budget or timeout. Beside each one, write the failure it was added to fix and the model you were running then.

If you cannot remember why a rule is there, that rule is the first one to test. A rule with no named weakness is a patch by default. Before you remove anything, baseline what the agent costs per run today — our [AI agent cost estimator](/tools/ai-agent-cost-estimator/) turns your steps and token counts into that number, so each rule you cut has a before-and-after.

## Step 2 - Run the audit commands where they apply

Anthropic shipped two audit commands with the post, in its claude-api skill. For Claude Code instructions such as `CLAUDE.md` and skills:

```bash
claude update
claude
# then, in the session:
# /doctor prompt-audit
```

For a custom harness on the Claude Platform, `/claude-api prompt-audit` checks prompts, tool descriptions, and skills, and `/claude-api harness-audit` checks the harness code itself. To show what an audit can do, Anthropic planted eight anti-patterns in its support-desk harness, one at a time, and ran the matching audit on each: cost per ticket fell from 2.23¢ to 1.72¢, down about 23%, and accuracy rose from 99.1% to 99.9%. Anthropic is upfront that it planted the patterns itself, so treat that number as an illustration, not a forecast for your workflow.

> **Note:** These commands audit Claude harnesses. If your n8n agent runs a different provider, the commands will not read it — but the nine anti-patterns still give you a checklist to apply by hand in Step 1.

## Step 3 - Remove one patch at a time, keep every boundary

Record two numbers first: your eval score and your cost per run. Then remove **one** patch — the verification ritual, the per-step reviewer, the booster words — and run the same evals again. Keep the change if the score holds and the cost drops. Repeat when the model changes, because the right amount of structure moves with it.

While you cut, make the boundary explicit in the workflow itself rather than in the prompt: approvals before writes, spend and rate caps in code, and a final check against completion criteria. Our [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) wires exactly that gate into an n8n workflow, so the boundary survives even as the prompt gets shorter.

## Step 4 - Show the agent its real limits, sized to the task

Replace hidden or undersized budgets with the real time and token limits the agent should plan around, and say whether to finish quickly or use the resources available. Keep the hard ceiling as a backstop — the lesson of the 41% result is not "no budget," it is "a budget the model can see, sized for the model you actually run." If work looks shallow, Anthropic's advice is to try higher effort before adding instructions.

## The honest limits

The numbers come from one toy benchmark — 44 tickets, 18 twelve-ticket shifts — run by Anthropic on recent Claude models, with each anti-pattern measured against its own baseline and no independent third-party reproduction yet. Anthropic itself says the guidelines are generally useful but may not apply to every harness, and that you should run evals before and after on your own harness rather than trust its percentages. The Fermat token drop started from an earlier proof. The 23% audit saving is self-planted and illustrative. None of that weakens the method; it means the method — measure, remove one patch, re-measure — matters more than any single percentage. This article is pattern-verified from Anthropic's post and independent coverage, not live-tested against a production n8n agent.

## FAQ

### Does "unhobbling" mean removing approval gates?

No. Anthropic explicitly says to keep required approvals, hard limits as backstops, checks on finished work, and narrow tools that enforce a boundary. What goes is structure that patches a weakness the current model no longer has.

### Which anti-pattern should I test first?

The one whose original reason you cannot name, or a verification ritual or per-step reviewer — those carried the largest measured costs (+23% and +89%) with no accuracy gain on Anthropic's benchmark.

### Do the audit commands work on an n8n workflow?

Not directly. `/doctor prompt-audit`, `/claude-api prompt-audit`, and `/claude-api harness-audit` audit Claude Code instructions and custom Claude Platform harnesses. For n8n, apply the same nine anti-patterns as a manual checklist to your system message, tool descriptions, and reviewer nodes.

### How often should I re-audit?

Every model change. The goldilocks zone of structure moves from generation to generation, so a harness that was right for the last model is the first suspect when you upgrade.

## Key Takeaways

1. **Old rules have a price.** On Anthropic's 44-ticket benchmark, a per-tool-call reviewer cost +89% and a verification ritual +23%, with no accuracy gain — measured separately, not additive.
2. **Too little budget is worse than too much structure.** A visible 6,000-token countdown dropped late-shift resolution to 41%; 40,000 tokens resolved 100%.
3. **Boundaries stay, patches get re-tested.** Approvals, hard caps, final checks, and boundary-enforcing tools are controls; "double-check" and forced delegation are patches.
4. **Audit on every model change.** Inventory each rule's original weakness, remove one patch at a time, and keep the change only if score holds and cost drops.

Next: pick your busiest n8n agent, run Step 1 on its system message today, and test removing the first rule whose reason nobody remembers. For the approval side of the same audit — which checks are boundaries and which are fatigue-generating patches — see [how Claude Duet's four approval tiers sort actions](/blog/claude-duet-team-default-on-n8n-approval-gate-pattern/) before adding another prompt to your harness.
