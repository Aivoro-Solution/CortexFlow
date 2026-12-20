---
title: "Claude Duet Is On by Default — Gate It in n8n"
description: "Claude Duet switched on for Team plans on Dec 17. Its 4-tier approval model, shared-limit cost, and how to rebuild the pattern safely in n8n."
date: 2026-12-20
category: news
tags: ["claude", "ai-agents", "n8n", "anthropic"]
draft: false
featured: false
image: "/og/claude-duet-team-default-on-n8n-approval-gate-pattern.webp"
---

Claude Duet is Anthropic's proactive agent: a separate app that checks your connected email, calendar and work tools every few hours, sends a morning brief, and starts drafting before you ask. On December 17, 2026 it switched on by default for Team workspaces — and that switch-on is why "claude duet" is a Breakout rising query for "n8n" in Google Trends Explore (US, past 7 days) this morning. The useful part for builders is not the app. It is the approval machinery underneath it: four action tiers, two automated checks that run outside the model, and a shared usage budget that background work spends while you sleep. This article breaks that machinery down and rebuilds it as an n8n pattern you can run yourself.

> **How this was verified:** the trend signal is from this morning's Google Trends scan (Dec 20, 2026). The facts below are checked against Anthropic's own December 10, 2026 release post and help-center guide as reported by three independent explainers read directly (The AI Engineering, AI Frontier Post, NYC Data Science Academy, all checked Dec 12–13, 2026). The n8n pattern is pattern-verified from those docs, not live-tested against a Duet account.

## What is Claude Duet, and what changed on December 17?

Claude Duet is a standalone Claude app where the agent messages you first. Anthropic opened it as a waitlisted research preview on October 21, 2026, took it out of preview on December 10, and turned it on by default for Team organizations on December 17 unless an owner kept it off. Doing nothing was the decision.

| Date | What changed |
|---|---|
| Oct 21, 2026 | Research preview opens — US Pro/Max, waitlist, invitation waves |
| Dec 10, 2026 | Out of preview, waitlist dropped — Pro, Max, Ultra, Team; 153 countries by billing country |
| Dec 15, 2026 | Preview-era limit resets expire |
| Dec 17, 2026 | Team workspaces switch on by default unless an owner opts out |

Duet runs on Claude Opus 5.5 by default. On Pro plans and Team Standard seats you cannot change that, and Duet picks the effort level itself; Max, Ultra and most Team Premium seats can switch to Claude Fable 5.2 or set effort manually. It is included at no extra charge on those plans, runs on iPhone, Android, Mac (Apple silicon, macOS 26.5+) and the web at claude.ai/duet, and is not available on the Free plan, in the EEA, UK or Switzerland, or — beyond a private beta — on Enterprise. There is no Windows app as of December 13, 2026.

The working parts: a morning brief with meeting prep and draft replies, check-ins every few hours that flag time-sensitive items even when you were not tagged, a Tasks tab that holds active, saved and past work in one list, larger jobs (research briefs, financial models, decks) delivered in a Make tab, and routines — scheduled tasks such as a Friday commitment list. It reaches your tools through connectors (Gmail, Google Calendar, Drive, Slack, QuickBooks, HubSpot, Docusign, Calendly among them; Anthropic counted more than 15,000 connectors and plugins on December 10) and falls back to its own cloud browser where no connector exists. That browser is watchable and take-over-able, which matters for the approval design below. The same review-gate shape showed up in Anthropic's [Microsoft 365 update earlier this week](/blog/claude-microsoft-365-update-n8n-review-gate-pattern/): drafts land in front of a human, and nothing ships on the model's say-so.

## How does Claude Duet decide when to ask you first?

Duet sorts every action into four tiers. Low-risk steps run alone, ordinary writes ask first, money and account actions ask every single time, and a short list stays blocked even if you approve it. A standing rule can move some "ask first" steps into "act alone" — never the money tier.

| Tier | Behavior | Examples |
|---|---|---|
| 1 — Acts without asking | Runs on its own | Saving an email draft, adding a calendar event with no guests, steps covered by a standing rule, scheduled routines |
| 2 — Asks first by default | Approval card, then waits | Sending an email, deleting something, messaging a Claude Code session, posting in a Slack channel |
| 3 — Asks every time | Approval card, rule cannot waive it | Paying or sending money, deleting an order, creating an account |
| 4 — Blocked even with approval | Never runs | Trading securities, moving money between accounts, accessing someone else's account |

The approval card shows the action, the destination, the content and every recipient, plus a recommendation so the choice is quick. "Allow once" approves one action; a standing rule (set by telling Duet once, or under Settings > Rules) skips asking for that step next time. If you cannot answer, Duet finishes the rest of the task and brings the approval back later. Anthropic says Duet now asks about a third less often than in the preview before email, calendar and document work — an explicit defense against approval fatigue, the failure mode where people tap through cards they stopped reading. We covered the same fatigue problem from the harness side in [Anthropic's unhobbling playbook](/blog/anthropic-unhobbling-agent-harnesses-n8n-audit-pattern/): fewer, better-placed checks beat a wall of prompts.

![The check-in press: a clockwork drum wakes the agent every few hours, task cards ride a conveyor through an intent-classifier arch, and the lit orange send card waits at the approval gate under the stamp while a read-only card has already passed. A barred cage at the front holds the blocked card.](/figures/claude-duet-team-default-on-n8n-approval-gate-pattern-checkin-press.svg)

*Figure 1 — The check-in press. The drum at the back wakes the agent on a schedule (every few hours, not nonstop); cards pass an intent-classifier arch, then sort by tier: the read-only card clears the gate with its pass ring, the lit send card waits under the approval stamp, and the blocked card sits in the barred cage where no approval releases it. Numbers from Anthropic's December 10, 2026 release: 4 tiers, 2 automated checks, 153 countries.*

Two automated checks sit beside the card, both outside the model. The first, built on Claude Code's auto mode classifier, judges whether the action matches what you actually asked for. The second screens outgoing messages for sensitive information in two tiers: credentials, full card and bank numbers and government ID numbers are never shared even if you ask, while health, finance and other private details need your consent — which your own request counts as. Layering is the point: Duet reads email and web pages written by other people, those pages can carry prompt injection (instructions hidden in content the agent reads), and Anthropic's help center says plainly that no defense is perfect.

One exception deserves its own sentence: **scheduled tasks run without a fresh approval.** Anthropic's December 10 changelog says Duet "won't always ask first," for example when it runs a task you scheduled. Every routine and standing rule is a decision you make once that then repeats without you in the room. That is exactly the tier-1 surface an n8n builder has to design on purpose, not discover later.

## What does Claude Duet actually cost?

Duet has no separate fee, but it spends from the same five-hour session and weekly usage limits as Claude chat and Claude Code. Morning briefs and background check-ins count toward the weekly limit (not the five-hour one), larger jobs cost more, and at the limit the brief and check-ins pause. The allowance, not the price, is the cost.

Anthropic warns that a heavy coding week leaves less for Duet, and that complex work such as a financial model can use more than a typical conversation. What Anthropic has **not** published is the number that would settle the argument: how much of a weekly limit a typical day of briefs and check-ins consumes. "Included at no extra cost" is true on price and unproven on allowance. Until that figure exists, the honest way to reason about cost is cadence — how many background wakes you are buying per week:

| Check-in interval | Wakes per day | Wakes per week | What it buys |
|---|---|---|---|
| Every 2 hours | 12 | 84 | Fastest flagging; highest allowance burn |
| Every 3 hours | 8 | 56 | A reasonable default for a workday agent |
| Every 4 hours | 6 | 42 | Slower flags; gentler on the weekly limit |
| Every 6 hours | 4 | 28 | Morning brief plus three sweeps; urgent items can wait hours |

Anthropic chose "every few hours" deliberately: checking nonstop would use up plan limits much faster, and the help center adds the consequence — Duet might not see something urgent right away. At the limit, other work (routines included) continues only if usage credits are turned on; Team admins can let the brief and check-ins draw on credits too. Preview-era limit resets expired on December 15, 2026, so anyone trialing Duet on a Pro plan should expect it to make limit collisions happen sooner, not later. If you rebuild this pattern in n8n, meter it the same way — the [token-bucket rate limiter](/blog/n8n-token-bucket-rate-limiter/) pattern gives you a weekly budget that pauses background work instead of silently overspending.

## Where does the Duet pattern break?

The pattern's weak points are documented by Anthropic itself, which is to its credit. Four of them should shape any rebuild:

- **The browser hand-back reads your leftovers.** While you control Duet's cloud browser, Claude is not watching — but when you hand control back it can read what is on the page, including unsubmitted form input. Anthropic says the browser tries to hide password, card and code fields, and warns that websites build those fields differently and it may not catch every one. Finish or clear sensitive forms before handing back.
- **Disconnecting is not forgetting.** Switching an app off stops new access and deletes Claude's copy of its sign-in token, but what Duet already learned stays in chats, tasks and memory until you delete your Duet data. For organizations, deletion starts after seven days and requires keeping Duet off for 30 days.
- **Judgment is the unbenchmarked part.** Anthropic concedes Duet may misread a thread or get urgency wrong, and personal errands like booking tickets are weaker than work tasks. "Strongest daily driver for knowledge work" is Anthropic's characterization of Opus 5.5, not an independent benchmark, and no task-completion or false-alarm rates were published with the release.
- **The map has a Europe-shaped hole.** Availability follows the country your plan is billed in, and EEA, UK and Switzerland billing is excluded with no date given. Enterprise — the buyers with the hardest procurement questions — is still a private beta with no published Duet terms.

Two smaller catches for the record. The connector count moved between announcements (6,000+ at the October launch, 15,000+ on December 10), so treat marketplace size as a moving number, not a capability claim. And purchases work only in the US, through Link by Stripe or Shop Pay, each with a one-time card limited to the approved amount — a good design, and a narrow one. The credential design is genuinely strong and worth copying: the model never sees passwords (typed into an in-app form, encrypted with a single-use key that exists only on the browser machine), sign-in tokens sit behind a placeholder-and-proxy split borrowed from Claude Managed Agents, and the browser runs in its own virtual machine. Meta's Muse launch in India used a similar [approval-before-send pattern on WhatsApp](/blog/meta-muse-india-whatsapp-agent-n8n-pattern/) — the industry is converging on the same answer: the agent proposes, the human disposes.

## How do you rebuild the Duet pattern in n8n?

You rebuild it as four pieces: a scheduled check-in that drafts but never sends, a tier classifier that sorts every proposed action before anything runs, an approval gate that fails closed when nobody answers, and a weekly budget that pauses background work at the cap. Each piece maps to a node you already have.

**Prerequisites:** n8n with a Schedule Trigger, one chat model credential (Claude via the Anthropic Chat Model node, or any model you trust for drafting), a store for state (Google Sheets, Postgres or n8n Data Tables), and one notification channel (Telegram, Slack or email) for approval cards.

### Step 1 - Schedule the check-in, and keep it slow

Use a Schedule Trigger at a 3-hour interval during work hours, plus a separate 7 AM trigger for the morning brief. The check-in workflow reads your sources (Gmail, Calendar, Slack, your task list), asks the model to draft — replies, follow-ups, commitment flags — and writes every draft to your state store as `DRAFT`. Nothing sends from this workflow. Slowness is a feature: Anthropic's own cadence exists because nonstop checking burns the allowance, and your API bill has the same shape.

### Step 2 - Classify every action into the four tiers

Before any draft becomes an action, a Code node sorts it. The classifier is deliberately boring — string matching on action type, no model judgment — because the tier decision must be auditable:

```javascript
// Tier classifier: runs before any action executes.
// Tier 4 = blocked always. Tier 3 = ask every time (no rule can waive).
// Tier 2 = ask first (a standing rule may waive). Tier 1 = act alone.
const BLOCKED = ["trade_securities", "move_money_between_accounts", "access_other_account"];
const ASK_EVERY_TIME = ["pay", "send_money", "delete_order", "create_account"];
const ASK_FIRST = ["send_email", "delete_record", "post_slack", "message_agent_session"];
const ACT_ALONE = ["save_draft", "add_calendar_event_no_guests", "write_report"];

const action = $json.action_type;
let tier;
if (BLOCKED.includes(action)) tier = 4;
else if (ASK_EVERY_TIME.includes(action)) tier = 3;
else if (ASK_FIRST.includes(action)) tier = 2;
else if (ACT_ALONE.includes(action)) tier = 1;
else tier = 2; // unknown actions ask first — never default to act-alone

return [{ json: { ...$json, tier } }];
```

Two rules carry the design. Unknown action types fall to tier 2, not tier 1 — a new tool your agent gains should start by asking. And tier 3 ignores standing rules entirely, exactly as Duet's payment tier does. Add a second, independent check after classification: a model-based intent review (does this action match the original request?) and a sensitive-data screen (regex for card numbers, IBANs, API keys) on anything outbound. Duet runs both outside the acting model; so should you.

### Step 3 - Gate tier 2 and 3 behind a fail-closed approval

Send the approval card — action, destination, full content, every recipient, and your recommendation — then wait. The critical detail is what silence means. In Duet, an unanswered approval comes back later and the rest of the task continues; the action itself never runs on silence. Build the same semantics: write the `PENDING` row before notifying anyone, expire unanswered approvals instead of approving them, and re-check the material fields (amount, recipient) against a snapshot hash when the yes arrives, so a late approval cannot execute against numbers nobody approved. The [Fail-Closed Human Approval Guard template](/templates/approval-timeout-fail-closed-guard/) implements exactly this — pending-first logging, snapshot re-checks, late-yes blocking, backup escalation and an hourly expiry sweep — and drops in beside this step.

### Step 4 - Make standing rules narrow, dated and revocable

A standing rule is a row in your state store: action type, destination pattern, who approved it, when it expires. Start with one rule (for example, "post the daily digest to #ops") and let rules earn their place over a week of clean runs. Give every rule an expiry date — Duet's rules persist until changed, which is convenient and exactly how a stale permission outlives the context that justified it. Scheduled routines get the same treatment: each routine lists the tiers it may touch, and a routine that needs tier 3 stops and asks, every time.

### Step 5 - Meter the shared budget and pause at the cap

Track estimated cost per run in your state store and sum it weekly. When the week's background spend crosses your cap, the check-in workflow downgrades itself: brief only, no check-ins, until the reset. This mirrors Duet's at-limit behavior (brief and check-ins pause; other work continues only on credits) and prevents the classic failure where a proactive agent quietly spends the budget your interactive work needed. Log a receipt for every executed action — tier, rule or approver, timestamp, result — so "what did the agent do while I was away?" has a one-query answer.

## FAQ

### Is Claude Duet free?

There is no separate Duet fee, but it is not on the Free plan. It is included in Pro ($20/month, $17 billed annually), Max ($100), Ultra ($200) and Team plans in 153 countries, and it spends from the same five-hour and weekly usage limits as Claude chat and Claude Code.

### Does Claude Duet ask before every action?

No. Draft-saving, guest-free calendar events, standing-rule steps and scheduled routines run without a fresh approval. Sending, deleting and posting ask first by default; payments ask every time; trading securities, moving money between accounts and accessing someone else's account stay blocked even with approval.

### Can Claude Duet spend my money?

In the US, yes — through Link by Stripe or Shop Pay, each payment with your approval and a one-time card limited to that merchant and amount. Anthropic says Duet will never trade securities or move money between accounts, even if you approve it.

### Is Claude Duet available in the UK or Europe?

Not yet. As of December 10, 2026, plans billed in the EEA, UK or Switzerland cannot use Duet, and Anthropic has given no date for adding them. Enterprise access is a private beta requested through sales.

### Does Claude Duet replace an n8n proactive-agent workflow?

No — it is a consumer and small-team product with fixed tiers, fixed cadence and a shared consumer allowance. If you need custom tiers, your own budget accounting, self-hosted data boundaries or actions Duet blocks, the n8n rebuild above gives you the same pattern under your control.

## Key Takeaways

1. **December 17 was the real launch.** Duet left preview on December 10, but Team workspaces switching on by default on December 17 is what put a proactive agent in ordinary offices — and what makes "claude duet" a Breakout query this week.
2. **Four tiers, two outside checks.** Act-alone, ask-first, ask-every-time and blocked-always, plus an intent classifier and a sensitive-data screen that run outside the model, is a complete approval design you can copy node for node.
3. **The allowance is the price.** No extra fee, but briefs and check-ins spend your weekly limit while you sleep, and Anthropic has not published the typical burn. Cadence is your cost knob: 84 wakes a week at 2-hour intervals, 28 at 6-hour.
4. **Routines are silent decisions.** Scheduled tasks and standing rules act without fresh approval. In your own build, give every rule an expiry date and keep tier 3 unwaivable.
5. **Silence must never mean yes.** Log the pending approval before notifying, expire unanswered cards, and re-check amount and recipient when a late yes arrives.

Next step: pick one recurring draft you already write by hand — the Monday status update, the stale-thread follow-up — and run it through Steps 1–3 for a week with a single standing rule. If the approval cards stay readable and the receipts stay boring, widen the rules. If they do not, the tiers just told you something Duet's launch numbers cannot. The same gate-first design applies when the instruction arrives by voice instead of on a schedule: see [Claude Quick Write and voice tasks, gated in n8n](/blog/claude-quick-write-voice-tasks-n8n-approval-gate-pattern/).

*Sources: Anthropic, "Work has a new rhythm with Claude Duet" and Claude Duet changelog (December 10, 2026); Claude Help Center, "Get started with Claude Duet" (updated December 10, 2026); Anthropic, Claude Duet safety, privacy and security post (October 23, 2026) — all as reported and checked by The AI Engineering (Dec 13, 2026), AI Frontier Post (Dec 13, 2026) and NYC Data Science Academy (Dec 12, 2026). Trend signal: Google Trends Explore, "claude duet" Breakout rising query for "n8n", US past 7 days, checked December 20, 2026.*
