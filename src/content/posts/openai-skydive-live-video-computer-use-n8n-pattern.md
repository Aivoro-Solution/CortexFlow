---
title: "OpenAI Skydive Streams Your Screen Live — Steal the Supervision Pattern for n8n"
description: "\"skydive\" is a Breakout AI agent query. OpenAI replaced screenshot loops with live video: 17x reaction, 2 min vs 11 min tasks, 2.7 h/week fastest."
date: 2026-12-15
category: news
tags: ["openai", "skydive", "ai agents", "computer use", "n8n"]
draft: false
featured: false
image: "/og/openai-skydive-live-video-computer-use-n8n-pattern.webp"
---

"skydive" is a Breakout rising related query for "AI agent" in Google Trends Explore, US, past 7 days, and #14 on Trending Now US (50K+, +600%) when checked this evening. The dated event behind it: on December 14, 2026, OpenAI launched Skydive, a mode in the ChatGPT desktop app for macOS that watches a live video feed of your screen and clicks, types, and navigates apps while you talk or type.

Computer use means an AI model operating a real desktop — mouse, keyboard, apps — instead of calling an API. Until now that meant a screenshot loop: take a picture, send it, decide, act, take another picture. Skydive replaces the loop with two continuous streams, and that change, not a new model, is the story.

By the end of this article you will know what shipped, which speed number is real for your planning, what it costs in weekly hours, and how to steal its supervision pattern for n8n agents that act faster than you can review.

## What shipped on December 14

Per [OpenAI's announcement](https://openai.com/index/meet-skydive/), Skydive turns spoken or typed instructions into desktop actions in real time, inside the ChatGPT app for macOS. It can overlay graphics on your screen — circling where to click while teaching you, for example, layer masks in a photo editor — and you can switch between voice and text in the same session. It often starts on the first step while you are still describing the full request.

Access at launch is narrow: all Pro users outside the European Economic Area, United Kingdom, and Switzerland, plus all Business Premium users globally. Free, Go, and Plus users are excluded, per [MacRumors' launch report](https://www.macrumors.com/2026/12/14/openai-skydive-real-time-mac-control/). Windows and the excluded Pro regions are "soon," with no date given.

![An isometric stream press. A desktop card slides on a rail toward an orange review gate; a cursor key stands in its slot and a rotary dial marks reaction speed.](/figures/openai-skydive-live-video-computer-use-n8n-pattern-stream-press.svg)

*Fig 1 — The stream press. Live video and audio flow continuously into the model; the lit gate is the few-second review pause before sending a message or permanently deleting files. Numbers from OpenAI's December 14, 2026 announcement: 17x Default reaction, 26x Fastest, about 2 minutes vs 11 minutes per OSWorld 2.1 task, 2.7 hours/week at Fastest on the top plan.*

## Two streams replace the screenshot loop

OpenAI says it rebuilt both its inference stack and the client software to stream real-time audio and images to the model. Your screen arrives as a live video feed, including while an action is still running, and your voice arrives as a stream of audio tokens. The model therefore sees change over time instead of comparing still frames — OpenAI calls this an understanding of the passage of time.

The model underneath is GPT-6.1 Terra, the same model that powered the previous computer use — not the GPT-6.3 Astra flagship announced three days earlier. Accuracy on OpenAI's evaluation was similar to that same model in the old feature. **Skydive is a runtime upgrade, not a model upgrade.** If your agent is slow because it waits for screenshots, a bigger model was never the fix; the plumbing was.

## Read the speed numbers in the right order

Three different numbers are circulating, and they measure three different things:

| Number | What it measures | Source |
|---|---|---|
| 17x Default / 26x Fastest | Reaction time: see new pixels, then click, vs the same model in old computer use | OpenAI |
| ~2 min vs ~11 min per task (over 5x) | End-to-end task time on OSWorld 2.1, a desktop-tasks benchmark, at similar accuracy | OpenAI |
| 1.6 hours per task | Reported median human time on the same benchmark | OpenAI, citing the benchmark |
| 300 clicks/minute | Fastest mode click rate, from the launch livestream | [TechCrunch](https://techcrunch.com/2026/12/14/openais-skydive-offers-high-speed-voice-controlled-computer-use/) |

For planning, the 5x end-to-end figure matters; the 17x–26x headline is the smallest unit of analysis. All of these are OpenAI's own measurements — no independent test had published by the time of writing, and apps or websites that load slowly still cap how fast Skydive can go, by OpenAI's own admission.

## The real price list is hours per week

Skydive draws from your existing ChatGPT and Codex usage limits both while acting and while listening. OpenAI publishes what a full allowance buys if you spent all of it on Skydive:

| Plan | Skydive time per week |
|---|---|
| Pro 100 | 5 hours (Default) |
| Pro 200 | 10 hours (Default) |
| Pro 500 | 25 hours (Default) |
| Pro 500 | 2.7 hours (Fastest) |
| Business Premium | 5 hours (Default) |

Fastest is Pro 500 only. So the mode in the demo headlines — 26x, 300 clicks a minute — is a 2.7-hour weekly budget on the most expensive plan, before you use any allowance on anything else. Budget agent work in hours per week, not in subscription names; that unit survives every vendor's pricing page. To decide whether those hours pay, compare the plan cost against the human hours the agent replaces in our [automation ROI calculator](/tools/automation-roi-calculator/).

## The catches, before you hand it your desktop

**First, the review pause is a few seconds.** Skydive asks for your review and pauses briefly before actions like sending a message or permanently deleting files, and moving your mouse takes control back. That presumes you are watching. An agent that starts acting on your first clause treats every later clause as a correction, not an instruction — the supervision model only works if your attention is actually on the screen.

**Second, the safety stack is new because the old one was too slow.** Per TechCrunch's launch coverage, prompt-by-prompt checks were infeasible at this speed, so OpenAI built a two-stage system: a probe over the model's internal activations flags potential misbehavior, and a second reasoning system reviews the flag in real time. That is a reasonable design and an unproven one in public; you are trusting a safeguard whose accuracy figures have not been published.

**Third, privacy is specific, with a qualifier.** OpenAI says screen images, video, and microphone audio are never stored or retained and are not used for training. It may retain a transcript of what you said or typed, a text summary of the screen, and a record of actions if safety checks flag a concern. Nothing is logged unless the safeguard logs it — which is exactly as reassuring as the safeguard is accurate.

## Steal the pattern for n8n

You cannot call Skydive from n8n; it is a supervised desktop mode, not an API. What transfers is the supervision design for any agent that acts faster than review:

### Step 1 - Stream state, do not poll screenshots

Where your workflow checks a system, prefer events and continuous feeds — webhooks, change streams, queue callbacks — over scheduled snapshots. Every poll interval is a blind window where the agent acts on stale state.

### Step 2 - Separate reaction speed from task time

Measure both in your own runs: time to first action, and time to finished, verified task. Optimizing the first while the second stalls on slow apps or retries is how demos mislead.

### Step 3 - Gate writes with a pause a human can actually use

Put sends, deletes, payments, and publishes behind an explicit approval that waits for a person, not a few-second countdown. The [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) gives you that gate as a reusable n8n workflow; place it before every write tool your agent can reach.

### Step 4 - Budget in agent-hours

Cap each workflow's weekly model spend in time or tokens, alert at half the budget, and log what each completed task cost. Listening and idle monitoring count against the budget too — Skydive charges for both, and so does every vendor.

### Step 5 - Log receipts, keep the kill switch closer than the mouse

Record prompts, actions, and outcomes for every run, and make stopping one action: disable the workflow, revoke the credential, or flip the gate. If stopping takes longer than the agent takes to send, you do not have supervision.

## FAQ

### Is Skydive a new model?

No. It runs GPT-6.1 Terra, the same model as the previous computer use, with a rebuilt streaming runtime. The December 11 flagship, GPT-6.3 Astra, is a separate release.

### Who can use Skydive today?

Pro users outside the EEA, UK, and Switzerland, and Business Premium users globally, on macOS. Windows and the excluded regions have no announced date.

### Does OpenAI store my screen or voice?

OpenAI says images, video, and audio are never stored or retained. Transcripts, screen summaries, and action records may be retained when safety checks flag a concern.

### Can I automate Skydive from n8n?

No API was announced. Use the pattern — streaming state, write gates, agent-hour budgets, receipts — inside your own n8n agents instead.

## Key Takeaways

1. **Live video replaced the screenshot loop** — Skydive's gain is plumbing, on the same GPT-6.1 Terra model, at similar accuracy.
2. **Plan on 5x, not 26x** — about 2 vs 11 minutes per OSWorld 2.1 task; 17x–26x is reaction time, all vendor-measured.
3. **Fastest is 2.7 hours a week** on Pro 500 if you spend your whole allowance; budget agents in hours, not plan names.
4. **A few-second pause is not supervision** unless you are watching; gate writes in n8n on a human decision, with receipts and a fast kill switch.

Next: pick your fastest agent workflow, time its first action and its finished task separately this week, and put one write behind a real approval gate before you make anything faster.
