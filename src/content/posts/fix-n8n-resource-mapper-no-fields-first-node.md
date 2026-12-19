---
title: "Fix n8n Resource Mapper Showing No Fields on the First Node"
description: "n8n resource mapper shows no fields on the first node of a type, even though a credential is selected. Close and reopen the node to reload them."
date: 2026-12-09
category: automation
tags: ["n8n", "error-fix", "resource-mapper", "credentials", "editor"]
draft: false
featured: false
image: "/og/fix-n8n-resource-mapper-no-fields-first-node.webp"
---

You add a node that maps fields from an API — a CRM, a database, a helpdesk — and the field list is empty. The credential picker at the top of the node clearly shows your credential selected, so the empty mapper looks like a permissions problem or a broken API. It is usually neither: on the first node of a type in a workflow, n8n can ask for the fields before it has attached the credential, get a 500 back, and never ask again. This was reported on December 9, 2026 against n8n 2.46.4 (GitHub issue #46885, Linear GHC-9925, still open with no fixed release named). By the end of this post you will know how to confirm this exact bug and reload the fields in seconds.

Quick definitions: a **resource mapper** is the part of some n8n nodes that fetches the destination's field list from its API so you can map your data onto real fields instead of typing field names by hand. `loadOptionsDependsOn` is the node author's list of parameters the field list depends on — when one of those values changes, n8n reloads the fields.

## The symptom: credential selected, mapper empty

The reported setup has three ingredients:

1. A node whose resource mapper fetches fields from an API that needs the node's credential, and whose dependent parameters all have defaults, so the mapper shows as soon as the node opens.
2. Exactly one credential of that type, so n8n auto-selects it.
3. The node is the **first node of its type** in a new workflow.

Open that node and the mapper shows no fields, while the credential picker shows the credential. Behind the scenes, the fields request failed with:

```text
500 "Node does not have any credentials set"
```

That message is the tell. It does not mean your credential is missing or invalid — it means the request went out before the credential was attached. A second node of the same type does not show the problem, because it receives the credential when it is created, so its first fields request already carries it.

![The mapper tray: the fields request leaves before the credential card arrives, so the tray stays empty](/figures/fix-n8n-resource-mapper-no-fields-first-node-mapper-tray.svg)

*Fig 1 — The mapper as a machine: the fields request (envelope on the rail) is sent before the credential card (front left, lit ring) is slotted in, so it comes back stamped with nothing and the field tray stays empty. Notice the credential is present the whole time — it just arrives after the one request that needed it.*

## The root cause: the fields load races credential auto-selection

Three pieces of the editor interact badly, per the source analysis in the issue:

- `ResourceMapper.vue` loads its fields once, when the node's parameters mount, and reloads only when a `loadOptionsDependsOn` value changes.
- `ParameterInputList.vue` builds those dependent values from node **parameters only** — a credential change never reaches the reload watcher.
- `NodeCredentials.vue` auto-selects the credential only after its usable-credentials fetch returns, which is after the mapper has already sent its first request.

So the sequence on a new first node is: mapper mounts → fields request sent with no credentials → backend answers 500 → credential auto-selects a moment later → nothing triggers a reload. The mapper stays empty until something forces a fresh load. **The credential was never the problem; the order of two editor events was.**

Note the limits of the evidence: this was found by reading the editor source on master and reported against 2.46.4; the reporter did not run the packaged image with debug output. The workaround below is the one named in the issue itself.

## Step 1 - Confirm it is this bug, not your API

Before changing anything, check the three markers:

| Check | This bug | Something else |
|---|---|---|
| Credential picker | Shows a credential selected | Empty, or shows an error |
| Which node | First node of its type in the workflow | Every node of that type, including later ones |
| Fields request error | 500 "Node does not have any credentials set" | 401/403 from the provider, or a timeout |

If a second node of the same type loads its fields fine, you have confirmed it: the API and credential work, and only the first node's timing is broken.

## Step 2 - Close and reopen the node

The direct fix is to force the mapper to mount again, now that the credential is attached:

1. Close the node panel (back to the canvas). You do not need to delete the node or change any parameter.
2. Reopen the same node.
3. The mapper fetches fields again — this time with the credential — and the field list populates.

That is the whole fix for a node you are configuring right now. Nothing about the workflow, the credential, or the destination API needs to change.

## Step 3 - Or nudge a dependent parameter

If closing and reopening is awkward mid-configuration, use the one reload trigger that does exist:

1. Change a parameter the field list depends on — for example the resource, operation, table, or list selector above the mapper.
2. Change it back to the value you actually want.
3. Each change reloads the fields, and the second reload carries the credential.

Only parameters listed in the node's `loadOptionsDependsOn` trigger this. If the node has no such parameter visible, or changing it would lose mapping work you have already done, use Step 2 instead.

## Verify it worked

1. After reopening, the mapper should list the destination's real fields, ready to map.
2. Map one field and run the node once against a test record; a successful execution proves the credential and API were fine all along.
3. Add a second node of the same type: its fields should load immediately, which matches the first-node-only pattern.

If the mapper is still empty after a reopen, you are not looking at this bug. Check the credential itself (test it in the credentials list), confirm the account behind it can see the resource you selected, and look at the provider's response — a 401 or 403 there is a real permissions problem, not a timing one. Two look-alikes are worth ruling out at this point: an error saying the workflow "does not have access to the credential" is the separate [credential access check failing on wrong-typed selector values](/blog/fix-n8n-credential-access-check-wrong-type-selector/), and if fields load but writes then fail with a bare 500 that blames permissions, check the payload shape — the [SharePoint node 500 error on multi-choice columns](/blog/fix-n8n-sharepoint-multi-choice-500-error/) is exactly that, Graph rejecting a value sent without its collection annotation.

## Prevent it next time

Until a fixed n8n release ships, treat "empty mapper on a brand-new node" as a reload problem first and a credential problem second. The habit that saves the most time: **when a field list is empty but a credential is visibly selected, reopen the node before touching the credential.** Recreating credentials, re-authenticating OAuth, or widening API permissions cannot fix a request that was sent too early, and each of those changes can break other workflows that share the credential.

The real fix belongs in n8n: reload the mapper when the node's credential is set or changed, the same way it reloads when a dependent parameter changes — or wait for credential auto-selection before the first fetch. This is one of a family of editor event-ordering bugs: [renaming a node rewrites references to similarly-named nodes](/blog/fix-n8n-rename-node-rewrites-similar-references/) is the same shape in the rename path, silent in the editor and only visible in the data. That is exactly what issue #46885 asks for. Watch that issue (Linear GHC-9925) and upgrade when a release names it; after upgrading, a fresh first node should populate its fields without the reopen dance.

## FAQ

### Why does the second node of the same type work?

Because it receives the credential when it is created, before its parameters mount. Its first fields request already carries the credential, so there is no failed request to get stuck on. Only the first node races auto-selection.

### The credential picker shows my credential. Why did n8n say no credentials are set?

Timing. The fields request was sent in the moment before auto-selection attached the credential. The 500 describes that instant, not the state you see in the picker afterwards — and nothing retries the request once the credential lands.

### Does this affect saved workflows or executions?

No. This is an editor loading bug: it affects whether the field list appears while you configure a node. Saved mappings and production executions use the stored credential normally.

### Should I recreate the credential or reconnect OAuth?

No. If reopening the node loads the fields, the credential was always valid. Recreating it risks breaking every other workflow that uses it, for a problem that lives in editor event order.

### Which versions are affected?

The report is against n8n 2.46.4, found by reading the editor source on master, and the issue is open as of December 9, 2026 with no fixed release named. If you see the same first-node pattern on another version, the reopen workaround applies the same way.

## Key Takeaways

1. **Empty mapper + selected credential = timing bug** — the fields request raced credential auto-selection and got a 500.
2. **Close and reopen the node** — the remount refetches fields with the credential attached.
3. **Or change a dependent parameter and change it back** — that is the only reload trigger the mapper listens to.
4. **Do not touch the credential** — it was valid the whole time; the fix belongs in n8n (issue #46885).
