---
title: "Linux 7.5 May Ship Five AI Agent Skills — Steal the Read-Only Pattern for n8n"
description: "\"linux 7.5 ai agent skills\" is breaking out in US searches. Five kernel skills inspect and report; humans commit. Here is the n8n version."
date: 2026-12-12
category: news
tags: ["linux", "ai agents", "n8n", "agent skills", "coding assistants"]
draft: false
featured: false
image: "/og/linux-75-ai-agent-skills-readonly-n8n-pattern.webp"
---

"linux 7.5 ai agent skills" is a Breakout rising related query for "AI agent" in Google Trends Explore, US, past 7 days, checked this evening. The searches point at a pull request sent on December 11, 2026: Sasha Levin, an NVIDIA engineer and longtime kernel developer, asked Linus Torvalds to merge a new top-level `agents/` directory into the Linux kernel source tree for version 7.5.

Be clear about what this is not. It is not AI built into Linux for users, and it does not make the kernel run agents. It is documentation for coding assistants — the tools developers already point at the tree — written so a machine can follow the kernel's process without guessing.

By the end of this article you will know the five skills, the one rule that makes the design worth copying, what is still undecided, and the five-step pattern that puts the same read-only discipline into an n8n agent workflow.

## What was actually submitted

The pull request describes itself in one line: "Add agents/ as a home for skills for coding assistants." A skill here is a directory with a `SKILL.md` entry point in the Agent Skills format — a short instruction file an assistant loads for one task. Each skill points at the kernel's existing process documentation and adds only the checks assistants tend to get wrong.

The kernel's own [AI Coding Assistants document](https://docs.kernel.org/next/process/coding-assistants.html) lists the five:

| Skill | What it does | Writes anything? |
| --- | --- | --- |
| `find-fixes` | Determines the `Fixes:` tag of a bug fix, or checks an existing one | No — inspect and report |
| `stable-tag` | Decides whether a fix goes to the stable kernels and returns its stable tag | No — inspect and report |
| `find-siblings` | Looks for the same bug elsewhere in the tree, with a Coccinelle semantic patch when available | No — inspect and report |
| `commit-message` | Writes, rewrites or reviews a commit message or cover letter, and writes pull-request text | Drafts text only |
| `writing-kunit-tests` | Designs, writes, verifies or reviews KUnit unit tests; written by ext4 maintainer Ted Ts'o | Yes — tests, by design |

Four of the five are read-only by design. The document states the rule plainly: unless a skill's task is to write or modify code or tests, skills only inspect and report — they do not change files, create commits or tags, or send mail. A skill returns its result with the evidence for it, or says what is missing. It must not fill a missing result with a guess or a placeholder.

That last sentence is the whole design. `find-fixes` returns no tag when the bug's origin cannot be established. The calling workflow — a human, or a tool a human supervises — writes the commit, creates the tag and sends the mail.

![An isometric inspection press: patch cards leave a cabinet and pass under a press that stamps evidence onto each card without changing the card itself. The lit orange lever is the human-only commit control; the lit gate is the approval gate that must cover every write.](/figures/linux-75-ai-agent-skills-readonly-n8n-pattern-inspection-press.svg)

*Fig 1 — The inspection press. Patch cards pass under a press that stamps evidence, never edits. The lit lever is the commit control only a human pulls; the lit gate is the approval gate your workflow must put in front of writes. Numbers from the December 11, 2026 submission and the kernel document: 5 skills, 4 read-only, 1 test-writing skill, 0 Signed-off-by tags an agent may add.*

## Why the kernel wants this

The trigger was a practical stable-kernel problem. Ted Ts'o raised incorrect `Fixes:` tags after a conversation with Hannes Reinecke, who estimated that 15 to 20 percent of those tags are wrong. That estimate is one maintainer's figure, not a measured audit — treat it as the motivation, not a statistic. Bad tags matter because the stable team relies on them to decide which fixes to backport to older kernels. An assistant that checks Git history before proposing a tag, and refuses to guess when evidence is missing, addresses that directly.

The series has been public since the autumn. Levin posted early versions to the workflows and ksummit mailing lists in October 2026; the set reached its fifth version on November 11, entered the linux-next pre-integration tree in `next-20261127`, and picked up review revisions on December 7. Levin reported no conflicts with mainline as of Linux 7.4-rc6 or with linux-next. The December submission also sharpened `stable-tag` — regressions and crash-causing data races are explicitly in scope, annotations of intentional races are not — and `commit-message` now asks for user impact, including saying when a bug was never observed in practice.

Two surrounding rules matter as much as the skills. First, AI agents must not add Signed-off-by tags: only humans can legally certify the Developer Certificate of Origin, and the human submitter reviews the code, checks licensing, adds their own tag and takes full responsibility. Second, tools do not load `agents/skills/` on their own; to have a tool load them automatically, you link the skill directories into that tool's skills directory. Nothing here runs by itself.

## What is still undecided — read this before you copy it

This is a submission, not a merge. The Linux 7.5 merge window opens at the end of December 2026, and the decision falls to Torvalds then; he had asked maintainers to send pull requests early because of the holidays. Reporting expects the skills to land, but that is a prediction, not a decision.

The layout is also contested. Some kernel developers object to a new top-level directory and argue the files belong under `Documentation/` or `tools/`. Levin kept `agents/` because the skills are Markdown with their own directory structure and can include scripts, and noted few places reference the path, so it could move later. Greg Kroah-Hartman raised a separate gap in October: tools may ignore the kernel's guidance because there is no `AGENTS.md` file, which Levin said would be handled in a different patch.

And the honest limit: nobody has published measurements showing these skills reduce wrong tags or review rounds. The design is well argued and reviewed in public, but its effect is unproven until real use. Copy the discipline, not a promised outcome.

## The five-step read-only pattern for n8n

You do not need a kernel tree to use this. Any n8n agent that touches records, tickets, code or money benefits from skills that inspect and report while a human — or a gated node — does the writing.

### Step 1 - Split every agent task into inspect and write

List what your agent does today and label each action. Reading a ticket, searching history, checking whether a similar case exists and drafting a reply are inspection. Updating the record, sending the message, creating the tag and charging the card are writes. If one prompt does both, split it into two steps with a visible boundary between them.

You should end with two lists. The inspect list can run freely; the write list is what the rest of this pattern protects.

### Step 2 - Write one short skill per inspection task

Follow the kernel shape: one directory or document per task, pointing at your real process docs and adding only the checks assistants get wrong. Keep each skill short enough to review in one sitting.

```markdown
# Skill: find-duplicate-ticket
Purpose: decide whether this report duplicates an existing ticket.
Read first: docs/support-triage.md (sections 2 and 4)
Checks agents get wrong:
- Search by error code AND by customer, not by title alone.
- A closed ticket with the same error code is evidence, not a duplicate.
Output: verdict + the ticket IDs you checked + what is missing.
If the evidence is missing, say so. Do not guess a match.
```

The output contract is the load-bearing part: verdict, evidence, and an explicit "what is missing" field. A skill that cannot say "I don't know" will invent an answer instead — exactly the failure `find-fixes` is built to refuse.

### Step 3 - Make the agent return evidence, not actions

Wire the inspect step so its only output is a structured report your workflow can check: the verdict, the records it examined, and the gaps. In n8n, that means the AI Agent node's tools in this step are read-only — search and fetch nodes, no update or send nodes attached at all. Removing the tool is stronger than instructing the model not to use it.

> **Warning:** A prompt that says "do not send email" while an email tool is attached is a suggestion, not a boundary. The kernel skills are read-only by construction. Match that: if a step must not write, do not give it a write tool.

### Step 4 - Put a human gate in front of every write

The write step runs only after approval, showing the human the agent's evidence and the exact action proposed. In n8n that is a Wait node or an approval step between the report and the node that executes it. Our free [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) implements this approval pattern for agent workflows — place it between the inspection report and every tool that writes.

Keep the kernel's accountability rule too: the approver is responsible for the result, the way the human submitter owns the Signed-off-by. An approval click that nobody reads is not a gate.

### Step 5 - Log the report, the decision and the gap

Store each run's verdict, evidence, missing-information field and the human's decision. When a skill reports a gap, that log entry is your backlog: it tells you which process document to fix or which check to add to the skill. Review the gaps weekly and revise the skill, the way the kernel series revised `stable-tag` between November and December instead of treating the first version as final.

Verify the pattern with one deliberate test: feed the agent a case with missing evidence — a bug report with no origin commit, a ticket with no matching record. You should see a report that names the gap and proposes no write. If it guesses, the skill's output contract needs work before the workflow goes near production.

## FAQ

### Is AI being added to the Linux kernel itself?

No. The proposal adds instruction files for coding assistants working on kernel development. Nothing in it runs inside the kernel or changes what Linux does for users.

### Has Linus Torvalds merged the skills?

Not as of December 12, 2026. Levin submitted the pull request on December 11 for the Linux 7.5 merge window, which opens at the end of December. The skills are already in linux-next, the pre-integration tree, which is where they were tested against mainline.

### Do the skills work with my coding assistant automatically?

No. Tools do not load `agents/skills/` on their own. You link the skill directories into your tool's skills directory to have it load them automatically, per the series description.

### Can the agent sign off its own patch?

No. The kernel document is explicit: AI agents must not add Signed-off-by tags. Only the human submitter can certify the Developer Certificate of Origin and take responsibility for the contribution.

## Key Takeaways

1. **Five skills, four read-only** — `find-fixes`, `stable-tag`, `find-siblings` and `commit-message` inspect and report; only `writing-kunit-tests` writes, and only tests.
2. **Evidence or an admitted gap** — a skill returns its result with evidence or says what is missing; it never fills the gap with a guess.
3. **Submission, not merge** — sent December 11, 2026 for the late-December 7.5 window; the top-level `agents/` layout is still debated and no effect measurements exist yet.
4. **Humans keep the legal act** — agents must not add Signed-off-by tags; the human reviews, certifies and owns the result.
5. **Copy the boundary into n8n** — read-only tools for inspection, a structured evidence report, a human gate before writes, and a log of every gap.

Next step: pick one agent workflow you already run, split its actions into inspect and write lists, and remove the write tools from the inspection step today. That single change is the kernel pattern, whether or not `agents/` survives the merge window.

*Sources: the kernel's [AI Coding Assistants document](https://docs.kernel.org/next/process/coding-assistants.html) (read directly December 12, 2026); reporting on the December 11 submission by [SoftwareDevelopment.hu](https://softwaredevelopment.hu/articles/linux-7-5-ai-agent-skills/) and [Joho no Todai](https://joho-todai.com/en/linux-7-5-ai-agent-development-skills/), both read directly. This article is pattern-verified from those sources, not live-tested against a kernel tree.*
