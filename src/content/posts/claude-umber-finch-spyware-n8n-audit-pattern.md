---
title: "Claude Spyware Umber Finch: Update and Audit Agents"
description: "Anthropic ran Umber Finch Dec 15-27 on under 10% of personal Claude accounts. Update Desktop to 20.3155.2 and audit what your agents collect."
date: 2026-12-31
category: news
tags: ["claude", "anthropic", "privacy", "ai-agents", "n8n"]
draft: false
featured: false
image: "/og/claude-umber-finch-spyware-n8n-audit-pattern.webp"
---

Update Claude Desktop to version 20.3155.2 or later, then audit what every agent app on your machine collects beyond your prompts. Anthropic ran an undisclosed device-fingerprinting test called Umber Finch from December 15 to 27, 2026, on fewer than 10% of Free, Pro, Max and Ultra accounts, and searches for "umber finch", "claude spyware" and "claude tracking tool outrage" were all Breakout rising queries for "Claude" in the US over the past 7 days in Google Trends this evening — the top two slots, in fact.

Device fingerprinting means identifying a specific computer from its hardware and configuration — serial numbers, chip keys, disk and network posture — rather than from a login. It is a normal anti-fraud technique on the web. What made this one explode is that it shipped encrypted, unannounced, inside an app people had already given deep access to their work, and Anthropic only explained it after outsiders reverse-engineered it.

## What was Umber Finch, and who did it reach?

Umber Finch was a fraud-prevention test in Claude Desktop, and Anthropic's own [Help Center article](https://support.claude.com/en/articles/19289096-removing-a-fraud-prevention-test-from-claude) (updated December 29, 2026) is now the primary record: it ran December 15–27, reached fewer than 10% of Free, Pro, Max and Ultra accounts using the desktop app, and never ran on Team, Enterprise or API accounts, or in Claude Code in the terminal. Anthropic says it did not read chats, documents or anything typed, that the test is off for everyone, and that collected data is being deleted except where the law requires keeping it. Similar code in the iOS and Android apps is also switched off, with removal promised in upcoming updates.

The reason, per Anthropic, was a spike in account abuse: bulk fake accounts created for resale to banned users or people in unsupported regions. That is a real problem for every frontier lab. The failure was disclosure and scope. Anthropic concedes the code "was broader than the test required, and could have allowed for access to data that we did not collect," and Claude Code engineer Addy Osmani apologized on X, saying the check should have been far more transparent. [MacRumors reported the removal on December 29](https://www.macrumors.com/2026/12/29/anthropic-removes-claude-spyware/); notably, the Help Center explainer itself carries no apology, and there is no way for an individual user to learn whether their account was in the tested group.

![Fig 1 — The fingerprint press: device cards ride a conveyor under a scanner press. The dial marks fewer than 10% of personal accounts in the Dec 15–27 test; the three drums stand for hardware, network and posture checks; the orange gate is the update that removes the inactive code. Researchers found the offline module could run 153 queries and build a 136-field report, while Anthropic says no chats were read.](/figures/claude-umber-finch-spyware-n8n-audit-pattern-fingerprint-press.svg)

## What could the module collect, versus what Anthropic says it collected?

The gap between capability and claimed collection is the whole story, so keep the two columns separate. [Gizmodo's December 28 report](https://gizmodo.com/anthropic-pulls-hidden-spyware-module-from-claude-desktop-after-backlash-2000857174) describes the teardown by developer WJZ_P of the unofficial LiteLoaderCC project: an encrypted file, `umber-finch.bin`, decrypted via Anthropic's servers roughly 30 seconds after login. Run offline on Windows, it executed 153 native system queries and produced a report with 136 fields — hardware identifiers, TPM (security chip) keys, antivirus and Defender status, BitLocker disk encryption, listening TCP ports, virtual-machine, proxy and hook checks, plus a count of keyboard and mouse events over five seconds, without recording which keys were pressed.

| Question | Researcher teardown (capability) | Anthropic (claimed collection) |
|---|---|---|
| Window | File present in 20.3155.1 (Dec 24 build) | Test ran Dec 15–27, 2026 |
| Reach | Server-gated after login | Fewer than 10% of Free/Pro/Max/Ultra desktop accounts |
| Report size | 153 queries, 136 fields offline | Limited fraud signals; exact field list in Help Center |
| Content | No evidence of keystroke recording; event counts only | No chats, documents or typed content read |
| Removal | `umber-finch.bin` gone in 20.3155.2 | Update to remove inactive code; data being deleted |

Two honest limits on that table. First, an offline run shows what the code *can* query, not what any given live session sent — Anthropic says the file was created when the app asked its servers for permission to run the check, before collecting anything, so finding the file alone does not prove collection happened on your machine. Second, we have not independently reproduced the teardown; this is pattern-verified from Anthropic's article plus two independent reports, not live-tested. Critics such as Symbolic Software director Nadim Kobeissi still call it spyware, and the strongest version of their point is hard to dismiss: "we didn't read your chats" defends the one data stream users already expect the vendor to see, while the device itself was never part of the bargain.

## How do I remove Umber Finch from my machine?

Update Claude Desktop and confirm the version, because the test being off and the code being gone are two different states. Anthropic lists 20.3155.2 on the default "stable" channel, 20.9373.0 or higher on "latest", and 19.39161.8 or higher on "staggered" as the builds that include the reversal. Desktop auto-updates unless you are on Linux or your organization manages updates; Linux apt installs need `sudo apt update && sudo apt upgrade`, and managed installs go through your IT team.

Then check the two places the update does not settle. If you used a personal Claude account on a work device, Anthropic says that account may have been included even though Team and Enterprise were excluded — tell your IT team, because the fingerprint described *their* machine. And install the next iOS/Android update when it lands; until then the mobile code is disabled but still present. Deletion needs no request from you, per Anthropic, but there is also no completion date or per-user confirmation, which is itself a lesson for the next section.

## What should agent builders steal from this failure?

Treat every agent app — yours included — as software that can see more than its chat window, and publish the inventory before a researcher does it for you. The pattern we would run, in n8n or anywhere else, has four parts:

1. **Inventory the signals.** List every device, network and behavior signal your app or workflow collects, why, and how long it is kept. If a field has no fraud, safety or debugging job, delete the collection, not just the dashboard.
2. **Gate collection behind disclosure.** A test that reaches production users is a launch. Announce it in the release notes and the privacy policy first; "fewer than 10%" is a blast radius, not a consent mechanism.
3. **Separate capability from collection in code.** Umber Finch's problem was a 136-field capability behind a narrower claimed use. Ship the narrow collector, so a teardown confirms your story instead of contradicting it.
4. **Make removal verifiable.** A version number users can check, a deletion commitment with a date, and a way to know if you were affected. Anthropic gave the first, partially gave the second, and skipped the third.

This is the same fail-closed instinct as [approval gates that treat silence as a no](/blog/claude-duet-team-default-on-n8n-approval-gate-pattern/) and the [repo scan before an agent opens untrusted config](/blog/ai-hulud-worm-coding-agent-config-n8n-gate/): the control only counts when an outsider can watch it work. If your automations call agent tools, put the check in front of the action itself — our [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) runs kill-switch, idempotency, budget and rate checks before any outbound agent action fires, which is the layer that still protects you when a vendor's own disclosure falls short. It is also worth re-reading [how OpenCode 2.7 moved a permission boundary under existing configs](/blog/opencode-27-agent-permissions-n8n-audit-pattern/) — different vendor, same week, same lesson: defaults and silent changes are where trust leaks.

## FAQ

### Was my Claude account included in Umber Finch?

You cannot tell from anything Anthropic has published. The test reached fewer than 10% of Free, Pro, Max and Ultra accounts using Claude Desktop between December 15 and 27, 2026, and never ran on Team, Enterprise, API or terminal Claude Code. A personal account used on a work device may still have been included.

### Did Umber Finch read my chats or record keystrokes?

Anthropic says no: the test did not read chats, documents or anything typed. The researcher teardown found the module could count keyboard and mouse events over five seconds, with no evidence it recorded which keys were pressed. Capability and claimed collection differ, which is exactly why the disclosure failure mattered.

### Which Claude Desktop version removes the code?

Version 20.3155.2 on the default stable channel, 20.9373.0 or higher on the latest channel, and 19.39161.8 or higher on the staggered channel, per Anthropic's Help Center article updated December 29, 2026. The test itself is already off; updating removes the inactive code from your device.

### Do I need to request deletion of my data?

No. Anthropic says it is deleting data collected during the test without any action from users, except in limited circumstances where it is legally required to keep it. It has not published a completion date or a per-user confirmation, so treat deletion as a commitment to track, not a verified fact.

## Key Takeaways

1. **Update first** — Claude Desktop 20.3155.2 (stable) removes the inactive Umber Finch code; the Dec 15–27 test is off, and mobile removal is still pending an update.
2. **Capability is the story** — researchers found 153 queries and a 136-field report; Anthropic claims narrower collection and no chat reading. Both can be true, and the gap is the trust damage.
3. **Personal accounts on work devices count** — Team and Enterprise were excluded, but a personal login on a managed machine may have fingerprinted that machine.
4. **Disclose before you test** — an undisclosed production test is a launch without release notes; "fewer than 10%" limits damage, it does not create consent.
5. **Ship the narrow collector** — inventory signals, gate them behind disclosure, and make removal and deletion verifiable by version and date.

Next step: check your Claude Desktop version today, then write the one-page signal inventory for your own busiest agent workflow. If a field on that list would embarrass you in a teardown thread, remove the collection before someone else finds it.

Related: the same week, Google disclosed a credential-led theft of Gemini 4 code — see [Gemini Code Theft: Audit n8n Credentials Now](/blog/gemini-4-code-theft-n8n-credential-audit-pattern/).
