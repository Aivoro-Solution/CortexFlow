---
title: "Fix n8n MCP search_projects Missing Team Projects You Didn't Create"
description: "search_projects hides team projects from owners and admins who didn't create them. Access still works — here is the projectId fix that unblocks your agent."
date: 2026-12-17
category: automation
tags: ["n8n", "error-fix", "mcp", "team-projects"]
draft: false
featured: false
image: "/og/fix-n8n-mcp-search-projects-missing-team-projects.webp"
---

Your AI assistant, connected to n8n's instance-level MCP server, insists a team project does not exist. The project is right there in the n8n UI, you are a Full access member of it, and you can open every workflow inside it — but `search_projects` never returns it. This was reported on December 16, 2026 in [GitHub issue #47923](https://github.com/n8n-io/n8n/issues/47923), tracked internally as GHC-9974, and the cause is verified in n8n's own source: project *discovery* and project *access* use two different checks, and instance owners and admins fall through the gap between them. By the end of this post your agent will reach the missing project again, without recreating or re-sharing anything.

Quick definitions: **MCP** (Model Context Protocol) is the open standard that lets an AI client call tools on a server; n8n's **instance-level MCP server** exposes tools such as `search_projects` and `search_workflows` to clients like Claude Code, Cursor, or Amp. A **team project** is a shared n8n workspace with its own members and roles, separate from your personal project. A **project relation** is the database row that records "this user is a member of this project with this role" — it turns out to be the whole story here.

## The symptom: the project exists, discovery says it doesn't

The report in issue #47923 is precise. Two users, one instance Owner (User A) and one instance Admin (User B), each created one team project and added the other as a Full access member:

| User | Instance role | Created | Full access member of | `search_projects` returns |
|---|---|---|---|---|
| A | Owner | "Sales Prospecting" | "My project" | personal, Sales Prospecting |
| B | Admin | "My project" | "Sales Prospecting" | personal, My project |

Every discovery call for the missing project comes back empty — `search_projects({})`, `search_projects({ type: "team" })`, and even an exact-name search `search_projects({ query: "Sales Prospecting" })`. The response still reports `teamProjectsEnabled: true`, so licensing is not the issue.

The decisive detail: **access itself works.** User B calls `search_workflows({ projectId: "<Sales Prospecting id>" })` and gets back workflows from that project. Only discovery is broken. And because the `search_projects` tool description tells agents to "call this whenever the user names a project," a well-behaved agent concludes the project does not exist — unless a human copies its ID out of the browser URL.

The reporter already ruled out the usual suspects: signing the MCP client out and back in (twice), toggling instance-level MCP off and on, and upgrading the instance. None of it changes the result, which is exactly what the source predicts.

## Root cause: admins get access without a membership row, and discovery only reads membership rows

Two pieces of n8n code combine to produce this:

1. **Adding an owner or admin to a project writes no membership row.** In `packages/cli/src/services/project.service.ee.ts`, both add paths run the member list through `withoutInstanceAdmins`, which drops instance owners and admins before saving. The comment in the source says why: *"Their project access comes from their global role, so project membership does not apply to them."* So an owner or admin who is "added" to a project never gets a `project_relation` row for it. The one exception is the creator: project creation inserts a relation row for the creator with role `project:admin` (`packages/@n8n/db/src/repositories/project.repository.ts`), which is why projects you created *do* appear.

2. **`search_projects` discovers projects through membership rows only.** The tool (`packages/cli/src/modules/mcp/tools/search-projects.tool.ts`) calls `getAccessibleProjectsAndCount` and `getAccessibleProjectsByExactName`, and both build their ID list with an inner join on `projectRelations` filtered to your user ID. No relation row, no result — regardless of your instance role. The repository even carries a warning comment that this method has "strict semantics: returns only projects the user has a relation to."

Access checks elsewhere (like `search_workflows` with an explicit `projectId`) honor the global owner/admin role, so they succeed. Discovery never got the same treatment. That is the entire bug: **for owners and admins, visibility in `search_projects` equals "projects I created," not "projects I can access."**

![Fig 1 — The membership ledger: the creator's card is stamped into the ledger at creation, the admin member's card is dropped before filing, and the discovery reader only sees filed cards.](/figures/fix-n8n-mcp-search-projects-missing-team-projects-membership-ledger.svg)

Scope check before you apply the fix: this affects **instance Owners and Admins** only. A regular member added to a team project *does* get a relation row, so their `search_projects` results are complete. If a plain member cannot see a project, that is a different problem — check their actual project membership first.

## Step 1 - Confirm it is discovery-only, not access

Before changing anything, prove the project is reachable by ID:

1. Open the project in the n8n UI (owners and admins can list every project there).
2. Copy the project ID from the browser URL — the project page URL contains it.
3. From your MCP client, call:

```json
{ "tool": "search_workflows", "arguments": { "projectId": "<project-id-from-url>" } }
```

You should get the project's workflows back. If you do, permissions, licensing, and the MCP connection are all fine — you have the discovery bug, and Step 2 is the whole fix. If this call *also* fails, stop here: your problem is real access or licensing, not this issue.

## Step 2 - Give your agent the project ID directly

Since discovery cannot find the project, skip discovery for it. Two ways, depending on how you work:

**One-off:** in your prompt, name the project *and* its ID, and tell the agent to use the ID instead of searching:

```text
Work in the n8n team project "Sales Prospecting" (projectId: <id>).
Do not use search_projects for it — pass this projectId directly
to search_workflows and create_workflow_from_code.
```

**Standing setup:** put a name → ID map in your MCP client's project instructions (for example `CLAUDE.md`, Cursor rules, or your client's system prompt), so every session starts already knowing the projects discovery cannot see:

```markdown
## n8n projects (IDs from the n8n UI — search_projects cannot discover these)
- Sales Prospecting: <project-id>
- My project: <project-id>
When the user names one of these projects, pass its projectId directly.
Only use search_projects for projects not listed here.
```

Why this works: every tool that acts on a project (`search_workflows`, `create_workflow_from_code`, folder tools) accepts an explicit `projectId`, and the access check behind them honors your owner/admin role. You are only bypassing the one broken step — the name-to-ID lookup.

> **Note:** do not "fix" this by recreating the project under your own account so discovery can see it. That fragments the team's work across duplicate projects to work around a lookup bug. The ID map above achieves the same result with zero restructuring.

## Step 3 - Verify the agent now reaches the project

In a fresh MCP session, ask for something that requires the missing project, using only its name:

```text
List the workflows in the Sales Prospecting project.
```

You should see the agent either use your mapped ID directly or call `search_workflows` with the `projectId` — and return the real workflow list. If the agent still calls `search_projects`, gets nothing, and reports the project missing, your instruction file is not being loaded by that client; check where that client reads its project instructions and move the map there. Once the agent can reach the project, verify its edits actually landed before trusting them: [setNodeParameter silently ignoring nested-path edits](/blog/fix-n8n-mcp-set-node-parameter-nested-path/) reports success while the workflow keeps running the old value, so a read-back plus a test execution is the real confirmation after any MCP edit.

## What will not help

Save yourself the loops the reporter already closed:

- **Re-adding yourself as a member** — `withoutInstanceAdmins` drops owners/admins from the add request by design, so no relation row is ever written. The UI may show you as a member; the ledger stays empty.
- **Re-authenticating the MCP client or toggling MCP off/on** — the result set is computed from the database on every call; session state changes nothing. (If the connection itself is failing with a blank `Streamable HTTP error` instead of returning empty results, that is a different bug — [the MCP Client error that hides the HTTP status](/blog/fix-n8n-mcp-client-error-hides-http-status/) — and re-authenticating may well be the fix there.)
- **Upgrading** — as of December 17, 2026 there is no fixed release; issue #47923 is open under Linear GHC-9974. Upgrading is still good hygiene, just not this fix.

## Prevent it next time

- **Keep the name → ID map as your source of truth** for shared team projects until the upstream fix ships, and add each new team project to it at creation time — the ID is in the URL the moment the project exists.
- **Watch [issue #47923](https://github.com/n8n-io/n8n/issues/47923)** (GHC-9974). The proper fix is on n8n's side: discovery should treat owners/admins as implicit members, the same way access checks already do. When a release names GHC-9974, upgrade, then re-test with a bare `search_projects({ type: "team" })` and retire the map entries that discovery now returns.
- **If you administer MCP access for a team**, tell owner/admin users up front that their project list is creator-filtered. Otherwise every admin's first agent session starts with a phantom "project not found" investigation. Keep [the MCP + n8n troubleshooting checklist](/blog/mcp-n8n-troubleshooting/) next to the ID map, so the next "project not found" report gets sorted into discovery, access, or connection trouble in one pass.

## Key Takeaways

1. **`search_projects` is relation-based; access is role-based.** Owners/admins get access from their global role but never receive a `project_relation` row unless they created the project — so discovery silently omits every team project they merely belong to.
2. **The symptom is unmistakable:** exact-name and `type: "team"` searches return nothing, `teamProjectsEnabled` is true, and `search_workflows({ projectId })` works fine.
3. **The fix today is one ID:** copy the project ID from the n8n UI URL, pass `projectId` explicitly, and keep a name → ID map in your agent's instructions.
4. **Re-sharing, re-login, and upgrades do not help** — the membership row is dropped by design, and no fixed release exists yet (GHC-9974).

Next step: run the Step 1 check on your own instance now. If `search_workflows` by ID returns results while `search_projects` by name returns nothing, add that project to your instruction map and your agent stops hallucinating missing projects today.
