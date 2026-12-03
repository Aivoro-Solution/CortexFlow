---
title: "Manus Now Runs Inside Microsoft's Windows Sandbox — Steal the Containment Pattern for n8n"
description: "Manus added Microsoft Execution Containers on Dec 2, 2026. What MXC enforces, its 4 backends and 3 modes, and the containment pattern to copy in n8n."
date: 2026-12-03
category: news
tags: ["manus", "mxc", "n8n", "ai agents", "sandbox"]
draft: false
featured: false
image: "/og/manus-mxc-windows-sandbox-n8n-containment-pattern.webp"
---

"manus ai" is a Breakout rising related query for "n8n" in Google Trends Explore (US, past 7 days, checked December 3, 2026). The dated event behind the interest is a sandbox release: on December 2, 2026, Manus said it now supports Microsoft Execution Containers (MXC) on compatible Windows 11 devices, with the feature managed in Manus Desktop under Settings > General > Security.

That matters because Manus is a computer-use agent: in Manus 2.0, its Computer Use mode works in an authorized session on your own computer, using the files, browser, and apps you approved. An agent with your desktop needs a boundary it cannot rewrite. By the end of this article you will know what MXC actually enforces, where it stops, and how to copy the same containment pattern in n8n — policy outside the agent, isolation matched to risk, and writes behind an approval gate.

## What changed on December 2

Manus announced the support on its official X account on December 2, 2026. The claim is specific: Windows can enforce file and network boundaries natively at the operating-system level, without admin setup or hidden accounts, on compatible Windows 11 devices. To get it, you update Manus Desktop and manage the feature under Settings > General > Security.

This closes a loop Microsoft opened on October 7, 2026. That day, Microsoft made MXC generally available on Windows 11 and listed Manus among the agents that "will be releasing support for MXC." December 2 is Manus moving from that future list to shipped support. I verified the December 2 claim from the recorded official announcement and the MXC details from Microsoft's own developer documentation; I did not live-test Manus Desktop on Windows 11, so treat the wiring below as pattern-verified, not hands-on tested.

![Anatomy figure: the containment cage](/figures/manus-mxc-windows-sandbox-n8n-containment-pattern-containment-cage.svg)

*Figure 1 — The containment cage: the agent works inside an OS-enforced cell on the laptop, actions ride out to an approval gate, and the policy drum feeds the declared boundaries back in. Notice that the policy sits outside the cell — the agent can ask for more access, but it cannot grant it. The readout carries the real numbers: December 2, 2026, 4 containment backends, 3 operating modes, 5 policy areas, and zero self-grants.*

## What MXC enforces

MXC (Microsoft Execution Containers) is a policy-driven execution layer for untrusted or dynamically generated workloads. A developer or administrator declares the resources a workload may use — files, network destinations, processes, desktop access — and Windows enforces that boundary at runtime. The policy remains outside the agent's control, so generated code, a plugin, or the model itself cannot grant itself additional access.

Microsoft's own example makes the point concrete. A coding agent updating a website needs to read and write the repository and use build tools. It may need to read production server configuration, but it should not modify that configuration. With MXC, the policy grants the first two and blocks the third, even if the agent decides editing the config is the fastest way to finish the task.

**Four backends, matched to risk.** A process container gives lightweight isolation for responsive workloads, using AppContainer on Windows, Seatbelt on macOS, and Bubblewrap on Linux. A session container, Windows 11 only, runs the agent under a distinct Windows account and session with its own desktop, clipboard, UI, and input boundaries. A WSL container provides a Linux environment for Linux-first toolchains. A MicroVM backend, still experimental, adds a hardware-backed boundary for higher-risk workloads.

**Five policy areas.** A policy controls the containment environment, the process (command, arguments, working directory, environment), the file system (what can be modified, read, or not accessed at all), the network (inbound and outbound, including loopback), and the user interface (desktop access). The agent gets the narrowest combination that lets the task finish.

**Three modes for tuning the policy.** On Windows process containers, MXC can run in Enforcement mode (block ungranted access, no report), Learning mode (block and record a JSON activity report), or Permissive mode (allow and record what would have been denied). The intended workflow is to observe first, tighten the policy from evidence, then enforce.

## The catches to keep in view

Containment is not a prompt-injection cure. MXC limits what an agent can reach; it does not make the agent's reasoning trustworthy inside the allowed boundary. If the policy allows a network endpoint and a folder, a manipulated agent can still send allowed files to that allowed endpoint. The boundary shrinks the blast radius; it does not remove the need for approval gates on consequential actions.

Two platform limits matter. The session container — the strongest desktop separation — is Windows 11 only, and Manus's support is for compatible Windows 11 devices, so the full pattern does not travel to every machine. And parts of Microsoft's governance story were still "coming soon" in the October documentation: Intune policy management for MXC process containers and Entra-based agent identity were announced as upcoming, so do not plan a rollout assuming they are already in your tenant.

## The n8n pattern: policy outside the agent

You do not need Windows to copy the design. The pattern below applies MXC's three ideas — declare the boundary outside the agent, match isolation to risk, observe before enforcing — to an n8n agent workflow.

**Prerequisites:** an n8n instance with an AI Agent workflow, a small set of tools the agent may call, and a place to store execution logs you actually read.

**Example terminology:** `<allowed-folder>` is the one directory the agent may read or write; `<allowed-endpoint>` is an API host the workflow may call; the approval gate is an n8n Wait node or equivalent pause that holds a write until a human confirms.

## Step 1 - Declare the boundary in config, not in the prompt

Write the allowlist down as workflow configuration: these tools, these folders, these endpoints, nothing else. A prompt instruction ("please don't touch other files") is advice the model can forget or be talked out of. A tool list the workflow simply does not expose is a boundary. If a capability is not wired, the agent cannot grant it to itself.

You should see: a reviewer can read the workflow and list everything the agent could possibly touch, without reading the prompt.

## Step 2 - Match isolation to the task's risk

Read-only research can run with narrow read tools and no write path at all — the process-container equivalent. Anything that drives a desktop, runs generated code, or touches credentials belongs in a stronger compartment: a separate account, a separate machine, or a disposable environment with no access to your real desktop, clipboard, or browser profile. Never give a desktop-driving agent your signed-in session by default.

You should see: the riskiest tool in the workflow runs somewhere you could wipe without losing anything you care about.

## Step 3 - Run in Learning mode before you enforce

For the first week, log every tool call the agent attempts, including the ones your boundary blocks. Blocked attempts are your policy evidence: they show what the workload actually needs and what it merely tried. Tighten or widen the allowlist from that log, then switch to enforcement. This is MXC's Learning mode translated into workflow discipline.

You should see: a short list of attempted accesses, each either granted deliberately or left blocked on purpose — no silent failures.

## Step 4 - Put writes behind an approval gate

Containment decides what the agent can reach; the gate decides what it may change. Let reads flow, but route sends, payments, posts, deletes, and record updates through a draft step that pauses for human confirmation. The agent proposes with its evidence attached; a person disposes.

You should see: a test run where the agent drafts a consequential action, the workflow pauses, and nothing changes until approval — with the draft and the decision in the log.

## Step 5 - Keep receipts, and re-check the boundary monthly

Store the activity log with the execution record: tools called, resources touched, approvals given, denials hit. Once a month, re-read it against the allowlist. Agent workloads drift — new tools get added, endpoints change — and a boundary nobody re-checks quietly becomes the old unrestricted access with extra steps.

You should see: one page that answers "what did this agent touch this month, and was all of it inside the declared boundary?"

## FAQ

### Does MXC stop prompt injection?

No. MXC enforces resource boundaries at the operating-system level, so an injected instruction cannot make the agent read a blocked folder or call a blocked endpoint. But inside the allowed boundary, the agent can still be manipulated — which is why writes still need an approval gate.

### Do I need Windows 11 to use this pattern in n8n?

No. MXC itself is a Windows platform feature (with macOS and Linux backends for process containers), and Manus's December 2 support targets compatible Windows 11 devices. The n8n pattern — declared allowlist, risk-matched isolation, observe-then-enforce, approval gate, receipts — works on any stack.

### What should I check before enabling MXC in Manus?

Update Manus Desktop, open Settings > General > Security, and confirm your device is a compatible Windows 11 machine. Then start narrow: grant the folders and apps one real task needs, watch what gets blocked, and widen only from evidence.

## Key Takeaways

1. **The boundary must live outside the agent** — a policy the agent cannot rewrite beats a prompt instruction it can forget.
2. **Match isolation to risk** — lightweight containment for reads, a separate session or machine for desktop and code execution.
3. **Observe before enforcing** — blocked attempts are evidence; tune the allowlist from logs, not guesses.
4. **Containment is not approval** — MXC shrinks the blast radius, but consequential writes still wait for a human.

Next: pick one n8n agent workflow you already run, write its allowlist down as config, and log a week of attempted tool calls before you change anything else. The blocked list will tell you exactly where your boundary is wrong.
