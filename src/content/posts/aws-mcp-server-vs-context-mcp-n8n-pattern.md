---
title: "AWS Has Two MCP Servers Now — Pick the Right One Before Your n8n Agent Touches Production"
description: "AWS Context went GA on Dec 1 with its own MCP server. It is not the AWS MCP Server. Here is which one your n8n agent should call, and for what."
date: 2026-12-09
category: news
tags: ["aws", "mcp-server", "n8n", "ai-agent", "aws-context"]
draft: false
featured: false
image: "/og/aws-mcp-server-vs-context-mcp-n8n-pattern.webp"
---

"aws mcp server" and "aws mcp" were the only two rising related queries for "MCP server" in Google Trends Explore, US, past 7 days, each up 50%. That sounds like one product. It is two. The AWS MCP Server gives an agent authenticated access to AWS itself — it can call AWS APIs. The AWS Context MCP server, generally available since December 1, 2026 at re:Invent, gives an agent your business's definitions, calculations, and rules, searched from a governed context graph. Confuse them and you will either hand a reporting agent the keys to your cloud account, or ask a context graph to restart a server it cannot touch. By the end of this article you will know which gate does which job, what each one costs, and how to wire both into an n8n workflow without letting either one write unsupervised.

## What is trending, and why now

MCP (Model Context Protocol) is the open standard agents use to call external tools and data sources through a uniform interface. An MCP server is the thing on the other end of that interface: it advertises tools, and the agent decides when to call them.

AWS now operates two managed MCP servers with similar names and opposite jobs. The [AWS MCP Server](https://aws.amazon.com/blogs/aws/the-aws-mcp-server-is-now-generally-available) is part of the Agent Toolkit for AWS and reached general availability earlier in 2026. [AWS Context](https://dev.classmethod.jp/en/articles/20261201-aws-context-is-now-generally-available/) is the December 1, 2026 launch: a new service that builds a context graph over your data and documents and exposes it to agents over MCP. The trend signal is builders searching for "aws mcp server" in the week after re:Invent and landing on both.

## Gate one: the AWS MCP Server does things

The AWS MCP Server is a managed, remote MCP server that gives AI agents and coding assistants authenticated access to AWS services through a small, fixed set of tools. The load-bearing tool is `call_aws`, which executes any of 15,000+ AWS API operations using your existing IAM credentials — IAM being AWS Identity and Access Management, the permission system that decides who may do what in an account. Two documentation tools, `search_documentation` and `read_documentation`, retrieve current AWS docs at query time, and a `run_script` tool runs a short Python script server-side in a sandbox that inherits your IAM permissions but has no network access.

Three properties matter for automation builders:

- **It acts with your permissions.** Whatever the IAM identity can do, the agent can do through `call_aws`. AWS supports IAM context keys and Service Control Policies so you can restrict the MCP server to read-only actions even when the human using it can mutate resources.
- **It is auditable.** CloudWatch metrics under the `AWS-MCP` namespace separate MCP calls from direct human calls, and CloudTrail captures the API calls themselves.
- **It is free as a server.** There is no additional charge for the AWS MCP Server itself; you pay for the AWS resources your agent creates or uses. It runs in US East (N. Virginia) and Europe (Frankfurt) and can call APIs in any Region. Authentication is IAM SigV4, bridged to MCP's OAuth world by the open-source MCP Proxy for AWS (`mcp-proxy-for-aws`), or OAuth directly in supported clients.

This is an action surface. It is the right gate when the job is "check the state of my infrastructure" or "provision this, carefully."

## Gate two: AWS Context knows things

AWS Context answers a different question: what do our numbers mean? It connects to data and knowledge where they already live — AWS Glue Data Catalog, Amazon S3, Redshift, Aurora, RDS, DynamoDB, plus SharePoint, Google Drive, Confluence, Salesforce, and more — and builds a context graph mapping business terms, how figures are calculated, and which rules apply. The working object is an Agent Context; you can create up to 20 per account. Table data is not copied in: AWS Context indexes metadata and documents, and queries the source directly when an answer needs real rows.

Agents reach an Agent Context through a hosted MCP endpoint, `https://context-mcp.<region>.api.aws/mcp`, over Streamable HTTP, naming the Agent Context with an `agentContextId` on each tool call. Through those tools an agent can search the graph, traverse relationships across systems, get answers that cite their sources, and run read-only SQL against supported sources. Every request is scoped to the permissions of the requesting user or agent, and curation policies decide whether each proposed change to the graph is applied, held for expert review, or discarded.

The catches are in the fine print:

- **Three Regions only.** AWS Context is generally available in US East (N. Virginia), US West (Oregon), and Europe (Ireland), with no cross-Region access — sources must sit in the same Region as the Agent Context.
- **GA does not mean everything is GA.** Ontologies, learning from agent feedback, and connections to SageMaker AI, AWS streaming services, Databricks, and Snowflake are in preview. Some RDS engines other than Oracle are public preview too, even though the announcement lists "Amazon RDS" without splitting engines.
- **It is metered.** Agentic operations cost $0.04 per agent unit after a one-time trial of 3,750 free units in the first 30 days; graph creation and storage are free for supported AWS structured sources, while other graphs cost $5 per GB-month to store. Budgets in agent units are listed as coming soon, so there is no hard spend cap to set yet.
- **The accuracy numbers are vendor-reported.** AWS cites BBVA early testing where correct answers on a loan default-risk question rose from 54% with raw data to 89% with AWS Context and up to 97% after specialist corrections, and 3M reporting doubled accuracy on top questions. Those are named-customer results published by AWS, not independent benchmarks.

![The AWS two-gates press](/figures/aws-mcp-server-vs-context-mcp-n8n-pattern-two-gates-press.svg)

*Fig 1 — The two-gates press. Records ride the rail into a press fed by two drums: one gate acts on AWS, the other supplies governed business meaning, and the lit orange gate is the IAM permission boundary both must pass. Notice the separation — the drums feed the same press but never swap jobs. Verified numbers: AWS Context GA December 1, 2026 in 3 Regions; the AWS MCP Server's `call_aws` covers 15,000+ API operations.*

## Side by side

| | AWS MCP Server | AWS Context MCP server |
|---|---|---|
| Job | Act on AWS | Explain your business data |
| Endpoint | `https://aws-mcp.us-east-1.api.aws/mcp` (also eu-central-1) | `https://context-mcp.<region>.api.aws/mcp` |
| Writes | Yes — any API your IAM allows | No — read, search, cited answers, read-only SQL |
| Regions | 2 server Regions, calls any Region | 3 Regions, no cross-Region access |
| Cost | Server free; pay for resources used | $0.04/agent unit after 3,750 free units |
| Status | GA (2026) | GA Dec 1, 2026; ontologies/feedback preview |

**The one-line rule: if the agent needs to change AWS, it goes through the AWS MCP Server; if it needs to understand your data, it goes through AWS Context.**

## The pattern for n8n

n8n's AI Agent node can call MCP servers as tools, which makes it easy to attach both gates to one workflow — and easy to attach the wrong one. This sequence keeps them separated.

### Step 1 - Decide which question the workflow answers

Write the workflow's job in one sentence. "Every Monday, report churn by plan using our finance definition" is a meaning question: AWS Context. "Every night, check for unencrypted buckets and open a ticket" is an action question: AWS MCP Server, read-only. If the sentence contains both, split the workflow into a read phase and an act phase with a human gate between them.

### Step 2 - Scope a dedicated IAM identity per gate

Never point either server at your personal admin credentials. Create one IAM role for the Context gate with only the data permissions the caller should see, and a separate role for the AWS MCP Server gate restricted to read-only actions via policy or Service Control Policy. The whole point of both designs is that identity scopes the request — that only protects you if the identity is narrow.

### Step 3 - Connect the Context gate first, and prove the definition

Create the Agent Context in a supported Region, connect one source, and ask the question your workflow will ask, checking that the answer cites its sources and uses your definition — weighted, filtered, and ruled the way finance expects. Add data dictionaries and retrieval instructions until it does. This is where the BBVA-style gap closes: the definition lives in the graph, not in each agent's prompt.

### Step 4 - Attach it to n8n as a read-only tool

Add the Context MCP endpoint to your n8n AI Agent as an MCP tool, passing the `agentContextId`, and keep the agent's other tools unable to write. The agent's job in this phase is to produce a cited answer, not to act on it. Log the citations with the execution so a human can audit which definition produced which number.

### Step 5 - Gate every write behind approval

If the workflow must act — open the ticket, tag the bucket, send the report — route that step through a human approval before any mutating call, whether the call goes through the AWS MCP Server or a plain n8n node. Our [AI Agent Safety Guard template](/templates/ai-agent-safety-guard/) implements exactly this checkpoint pattern for outbound actions. Read-only by default, write by approval, is the only sane posture for a tool that can reach 15,000+ API operations.

### Step 6 - Watch the meter

Track agent-unit consumption during the 3,750-unit trial and extrapolate before it ends: AWS's own guide figures put the trial at roughly 2,700 agentic retrieval calls with answer generation, 20,000 graph searches, or 125,000 traversals if spent on one operation type. A chatty n8n loop that searches the graph per row will burn that faster than a once-per-run summary. Batch the question; do not loop it.

## Honest limits

I have not live-tested either server from n8n; this pattern is verified against AWS's announcement and documentation reporting, not a running account. AWS Context only helps if your data already lives in or near AWS in one of its three Regions — a self-hosted stack gains nothing today except the architectural lesson. The preview list is long enough that you should check your exact source and engine before designing around it. And neither server removes the need for judgment: a context graph with a wrong definition produces confidently cited wrong answers, and an action server with broad IAM produces confidently executed mistakes.

## FAQ

### Is AWS Context the same as the AWS MCP Server?

No. The AWS MCP Server acts on AWS through `call_aws` and documentation tools. AWS Context, GA December 1, 2026, exposes a governed context graph of your business definitions through its own MCP endpoint. Different endpoints, different jobs, different pricing.

### Can an n8n agent use both in one workflow?

Yes, and that is often the right design: AWS Context for the cited, definition-correct answer, then a human-approved action step. Keep separate IAM identities per gate and never let the read phase write.

### What does AWS Context cost after the trial?

$0.04 per agent unit for agentic operations, with 3,750 free units in the first 30 days. Graph creation and storage are free for supported AWS structured sources; other graphs cost $5 per GB-month. Check the pricing page before budgeting — budgets in agent units are still coming soon.

## Key Takeaways

1. **Two servers, two jobs** — the AWS MCP Server acts on AWS (15,000+ API operations under IAM); AWS Context explains your data through a governed context graph.
2. **AWS Context went GA on December 1, 2026** in three Regions, with ontologies, feedback learning, and several connections still in preview.
3. **Identity is the boundary** — scope a narrow IAM role per gate; read-only by default, writes only behind human approval.
4. **Mind the meter** — $0.04 per agent unit after 3,750 free units, and no budget cap feature yet, so batch questions instead of looping them.

Next step: pick one recurring report whose definition your team argues about, build a single-source Agent Context for it, and check whether the cited answer matches finance's number before wiring anything to act on it.
