---
title: "Amazon Ergo Is a 1.1T Open-Weights Agent Model — Wire It Into n8n Without the 626 GB Surprise"
description: "\"amazon ergo\" is Breakout in Trends. Amazon's Dec 1 open-weights model brings 1.1T MoE, $1/$3 Bedrock pricing and a 626 GB catch. Wire it safely."
date: 2026-12-05
category: news
tags: ["amazon ergo", "n8n", "ai agents", "amazon bedrock", "open weights"]
draft: false
featured: false
image: "/og/amazon-ergo-open-weights-n8n-agent-pattern.webp"
---

"amazon ergo" is a Breakout rising related query for "AI agent" in Google Trends Explore (US, past 7 days, checked December 5, 2026), and it is up 1,450% in the Worldwide past-7-days view. The dated event behind the interest is Amazon Ergo, released December 1, 2026: an open-weights model for software engineering and long-running agent work, available on Amazon Bedrock and as downloadable weights.

That matters because agent builders usually choose between a closed frontier API and a smaller open model they can actually host. Ergo tries to split the difference: frontier-scale weights you can download, with a managed Bedrock price that is low enough to test in real workflows. By the end of this article you will know what Ergo is, which numbers are Amazon-reported, where the license and self-hosting catches sit, and a safe pattern for wiring it into n8n without letting a fast model make unapproved changes.

## What Amazon shipped

Amazon Frontier Model Research (FMR) released Ergo on December 1, 2026. AWS describes it as an open-weight foundation model for software engineering and agentic AI workflows, available on [Amazon Bedrock](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-ergo-open-weight-foundation-model-amazon-bedrock/) through US and Global cross-Region inference. The [model card](https://huggingface.co/Amazon-FMR/Ergo) lists the core shape: a mixture-of-experts (MoE) transformer with 1.1 trillion total parameters, 55 billion active per token, 256 routed experts per layer with 8 active per token plus 1 shared expert, a 1,048,576-token context window, and up to 131,072 output tokens.

MoE means the model does not use every parameter for every token. A router sends each token to a subset of expert subnetworks, so the stored model can be huge while the active compute per token stays smaller. That is the whole Ergo bet: keep the knowledge capacity of a 1.1T model, but pay closer to a 55B-active model when generating.

![Anatomy figure: the expert switchyard](/figures/amazon-ergo-open-weights-n8n-agent-pattern-expert-switchyard.svg)

*Figure 1 — The expert switchyard: a token carriage reaches the router, eight expert drawers open for that token, and one shared drawer stays engaged. Notice the split between stored scale and active work: the cabinet is large, but only the selected drawers do the token's work. The readout carries the real numbers: December 1, 2026, 1.1T total parameters, 55B active per token, 8 of 256 routed experts plus 1 shared expert, and the 626 GB MXFP4 download.*

AWS also documents Bedrock AgentCore harness support for Ergo. The harness can set `amazon.ergo-1.0` as a default or switch to it for a single invocation, using the Bedrock Converse API with a cross-Region inference profile: `us.amazon.ergo-1.0` for US Geo or `global.amazon.ergo-1.0` for Global. That profile detail matters in n8n, because the model you select is an inference profile, not just a bare model name.

## The numbers that decide whether it fits

| Item | Ergo number | Why it matters |
| --- | --- | --- |
| Release date | December 1, 2026 | Fresh enough that benchmarks are still mostly vendor-reported |
| Architecture | 1.1T total, 55B active per token | Stored scale is frontier-sized; active compute is smaller |
| Experts | 256 routed, 8 active + 1 shared | The router is the mechanism to watch for cost and quality |
| Context / output | 1,048,576 in, 131,072 out | Large codebases fit, but long outputs can still burn budget |
| Bedrock price | $1 input, $0.03 cached input, $3 output per 1M tokens | Cheap enough for agent loops if you cap tasks |
| Speed | Over 400 output tokens/sec on Bedrock | Amazon-reported; Turbo 2,200 tok/sec is limited preview |
| Smallest download | 626 GB MXFP4 | Self-hosting is a data-center decision, not a laptop decision |

The price is the practical headline. A workflow run that sends 2 million input tokens and receives 200,000 output tokens costs $2.60 on the global Bedrock rates before cache savings: $2.00 for input plus $0.60 for output. If 1.5 million of those input tokens are cached, the same run drops to about $1.15. That is why Ergo belongs in the routing conversation beside models such as [Gemini 4 Neon](/blog/gemini-4-neon-n8n-agent-wiring/): the question is not only which model is smartest, but which model should receive which step. Run the same arithmetic for your own token profile in our [AI agent cost estimator](/tools/ai-agent-cost-estimator/) before you route production steps to it.

The speed claim needs the same discipline. Amazon reports over 400 output tokens per second on Bedrock, served on Trainium3, and a Turbo mode reaching 2,200 tokens per second in limited preview with pricing to be announced later. Treat 400+ as the planning number and Turbo as preview capacity, not as a production promise.

## Benchmarks: strong, narrow, and still vendor-led

Amazon's model card reports 74.2% on DeepSWE, 31.5% on FrontierSWE v2, 46.2% on Terminal-Bench 4.0, and 65.4% on FMR-Bench AI SWE, its internal software-engineering benchmark. Read the table honestly: Ergo leads the internal FMR-Bench rows, but Kimi K3.1 Pro is ahead on DeepSWE (77.9 vs 74.2) and Terminal-Bench 4.0 (63.3 vs 46.2) in Amazon's own comparison. The card also says first-attempt accuracy trails the strongest closed models and recommends letting the agent test and verify its own changes.

That limitation is not a reason to skip Ergo. It is a reason to use it where verification is cheap: code changes with tests, migrations with dry runs, support drafts with review, and agent loops that can check their own output before anything writes to a real system.

## The catches to keep in view

**Open weights is not open source.** The weights are free to download under the Amazon Ergo Open-Weights License. AWS says you can run, fine-tune, modify, redistribute, and build Ergo into commercial products if you follow the license and Acceptable Use Policy. The sharp edge is Model-as-a-Service: if you offer Ergo or a customized version through an API or hosted endpoint and your combined affiliate revenue exceeds US$20 million in any consecutive 12-month period, you need a separate written agreement.

**Self-hosting starts at 626 GB.** The MXFP4 checkpoint is 626 GB; MXFP8 is 1.17 TB and BF16 is 2.22 TB. SGLang and vLLM support Ergo from day one, but the hardware question is the product question. If you do not already run multi-GPU inference, Bedrock is the sane first test.

**Ergo is text-only and always reasons.** It cannot read images, screenshots, or diagrams in this release. Fixed reasoning effort helps on hard tasks but uses more output tokens on simple ones, so do not send classification, extraction, or routing chores to Ergo just because the context window is large.

**Bedrock privacy depends on the profile you choose.** AWS says Bedrock runs Ergo with zero data retention and zero operator access, subject to automated abuse detection, and prompts/outputs are not used to train models. US cross-Region inference keeps routing among listed US Regions; Global can route to any Region where the model is enabled, including EU and Asia Pacific. Pick the profile as a data-residency decision, not as a default.

**Self-hosted safety is your job.** Amazon's card is explicit: customers who fine-tune or self-host Ergo are responsible for evaluating and safeguarding their deployments, including runtime data and controls. Open weights give you control; they also move the guardrail work onto your team.

## The safe pattern: Ergo proposes, n8n verifies

The pattern below treats Ergo as a fast reasoning engine inside a controlled workflow. Ergo can read, plan, draft, and test. It does not merge, deploy, send, delete, or pay without a separate gate.

**Prerequisites:** an AWS account with Bedrock access to Ergo, an n8n instance with the AWS Bedrock Chat Model node, and one workflow where a wrong answer is detectable by tests or review. Self-hosting is optional and only makes sense if you already operate vLLM or SGLang on suitable GPUs.

**Example terminology:** a lane is one model route in the workflow; the US profile is `us.amazon.ergo-1.0`; the Global profile is `global.amazon.ergo-1.0`; a write step is any node that changes an external system.

## Step 1 - Choose the lane before you choose the prompt

Use Bedrock first unless data residency or customization forces self-hosting. Bedrock gives you the managed endpoint, zero-retention posture, and a per-token bill you can measure. Self-hosting gives you weight control, but the smallest checkpoint is 626 GB before KV cache, replicas, and failover.

You should see: one written lane decision — Bedrock US, Bedrock Global, or self-hosted — with the reason recorded beside the workflow.

## Step 2 - Wire Bedrock through the inference profile

In n8n, attach the AWS Bedrock Chat Model node to your AI Agent or chain. Use AWS IAM or Assume Role authentication, then select the Ergo inference profile. n8n's Bedrock node lists on-demand foundation models and cross-Region inference profiles together; if the profile is missing, the IAM role may lack `bedrock:ListFoundationModels` or `bedrock:ListInferenceProfiles`.

You should see: a test execution that returns text from Ergo and an AWS usage record tied to the profile you intended to use.

## Step 3 - Cap the job, not just the model

Set a maximum output length for the task and keep the 1M context window for jobs that truly need a repository or long document set. Ergo always reasons, so a small task can still produce a long answer. Route extraction, labeling, and short rewrites to a cheaper or smaller model; reserve Ergo for multi-step coding, debugging, migration planning, and agent tasks with verifiable outputs.

You should see: the workflow log shows input tokens, cached input tokens, output tokens, latency, and cost per run — not just the final answer.

## Step 4 - Put a human gate before every write

Let Ergo produce a patch, a plan, or a draft. Then stop. Run tests, show the diff, and require approval before merge, deploy, send, or update steps execute. This follows Amazon's own limitation note: first-attempt accuracy trails the strongest closed models, so the agent should test and verify changes before they land.

You should see: no path from Ergo output to an external write that skips tests and a recorded approval.

## Step 5 - Score Ergo on your tasks, not Amazon's table

Build a small eval set from real work: five bugs, five refactors, five support drafts, and five tasks where the correct answer is "do not change anything." Measure pass rate, minutes per task, output tokens, and reviewer edits. Keep Ergo only where it beats your current lane on cost per accepted result.

You should see: a routing rule backed by your own numbers, such as "Ergo for repository-scale debugging, smaller model for summaries, closed frontier model for final review."

## FAQ

### Is Amazon Ergo open source?

No. It is open weights under Amazon's own license. You can download, run, fine-tune, modify, redistribute, and use it commercially under the license terms, but a large Model-as-a-Service business needs a separate agreement.

### Can I run Ergo on my laptop?

Not in any practical sense. The smallest published checkpoint is 626 GB, and that is before serving memory and replicas. Use Bedrock for evaluation unless you already run multi-GPU inference.

### Which model ID should n8n use?

Use the Bedrock inference profile that matches your residency choice: `us.amazon.ergo-1.0` for US Geo or `global.amazon.ergo-1.0` for Global. If the profile does not appear in n8n, check the IAM role's Bedrock list permissions first.

### Does Ergo read screenshots or diagrams?

No. This release is text-only. Send code, logs, diffs, and documents as text; use a vision model or a human for screenshots and diagrams.

### Is Turbo mode ready for production planning?

No. Amazon lists Turbo at 2,200 tokens per second in limited preview, with pricing to be announced later. Plan around the standard Bedrock claim of over 400 output tokens per second and verify latency on your own tasks.

## Key Takeaways

1. **"amazon ergo" is a real Trends signal** — Breakout for "AI agent" in the US past 7 days and +1,450% Worldwide, tied to the December 1, 2026 release.
2. **Ergo's mechanism is MoE routing** — 1.1T stored parameters, 55B active per token, 8 of 256 routed experts plus 1 shared expert.
3. **Bedrock is the practical first lane** — $1/$3 per million tokens, $0.03 cached input, and over 400 output tokens/sec claimed by Amazon.
4. **The self-hosting catch is size** — the smallest checkpoint is 626 GB, so open weights do not mean easy local hosting.
5. **Use Ergo where verification is cheap** — tests, diffs, dry runs, and approval gates should decide whether its output becomes a real change.

Next: pick one n8n agent workflow with a measurable outcome, run the same ten tasks through your current model and Ergo on Bedrock, and compare cost per accepted result. If Ergo wins only on speed but loses on reviewer edits, keep it in the drafting lane and leave the final write to a stricter gate.
