---
title: "Fix n8n \"Workflow dependency not included\" on Instance Promote"
description: "n8n Instance Promote aborts with '1 workflow dependency not included in the package'? Find the hidden reference and reselect the sub-workflow."
date: 2026-12-02
category: automation
tags: ["n8n", "error-fix", "self-hosting", "source-control"]
draft: false
featured: false
image: "/og/fix-n8n-instance-promote-workflow-dependency-not-included.webp"
---

Your Instance Promote to GitHub stops cold: **"Couldn't promote the instance — 1 workflow dependency not included in the package. Export aborted."** You checked every workflow, none of them points at a personal project, and the error refuses to name the workflow it means. By the end of this post you will know how to make n8n name that hidden dependency for you, and how to clear it — including the copied-workflow case the reporter confirmed on December 2, 2026.

Quick definitions: an **Instance Promote** exports your team projects as a package and pushes it to your connected Git repo so another instance can apply it. A **workflow dependency** is any workflow ID one of your exported workflows points at — most often through an Execute Sub-workflow node. The promote refuses to ship a package whose pointers lead outside the package.

## The symptom: export aborted, and the error names nobody

The reported case is short and maddening. Instance Promote to GitHub fails with a count — "1 workflow dependency" — and nothing else. The reporter double-checked all workflows for personal-project dependencies and found none, which is exactly what the docs suggest checking first. The count is real; the pointer is just somewhere the obvious check does not look.

That is the shape of this bug class: the error tells you *how many* workflow IDs are missing, never *which* one or *who* references it. Guessing means opening every workflow by hand. There is a better way, and it takes two minutes.

## The root cause: one workflow ID points outside the package

The "1" is one workflow ID that a workflow inside the promote package references, but that the package itself does not include. Instance Promote exports team projects only, so the classic trigger is a team workflow calling a sub-workflow that lives in a personal project. But the December 1–2 thread pinned down several less obvious counters, all of which produce the same bare count:

- **A stale ID from a copied workflow.** Copy a workflow — with its sub-workflows — from another instance, and the Execute Sub-workflow node can keep pointing at the *old instance's* workflow ID. The sub-workflow sitting next to it in your project is a different ID, so the promote counts the old one as missing. This was the reporter's actual cause, confirmed December 2.
- **A deleted sub-workflow.** The referencing node survives; the target does not. AI tool nodes that call a workflow count the same way.
- **Archived workflows.** Instance Promote exports them too, so a reference inside an archived workflow still counts.
- **The error workflow.** A workflow's Settings → Error workflow selection is a dependency like any other.
- **Disabled nodes and unpublished drafts.** Disabled nodes still count, and the promote reads each workflow's current draft, not only its published version. Only fixed IDs count — an ID set by expression is ignored. That draft-versus-published split causes its own production surprises, covered in [workflow changes not taking effect in production](/blog/fix-n8n-workflow-changes-not-taking-effect/).

One more trap: promoting selected workflows from a single project does **not** stop on this. A project promote merely references sub-workflows from other projects, while an instance promote refuses to. So "the single-workflow promote worked" rules nothing out.

## Step 1 - Make n8n name the missing dependency

Do not open workflows one by one. Export the same team projects with the n8n CLI in a mode that *records* missing workflows instead of aborting. First list your projects to get every team project ID:

```bash
npx @n8n/cli project list
```

Then export all of them — pass every team project ID — with the reference-only dependency policy:

```bash
npx @n8n/cli package export --project-id=<team-id-1> --project-id=<team-id-2> --dependency-policy=reference-only --include-archived=true --include-variable-values=false --output=check.n8np
tar -xzf check.n8np
```

Here's what each part does:

- `--dependency-policy=reference-only` — the key flag. Instead of aborting, the export writes the missing workflow IDs into the package manifest as requirements, which is exactly the list the Promote dialog withholds.
- `--include-archived=true` — matches Instance Promote, which exports archived workflows; without it, a reference living in an archived workflow stays invisible. On n8n 2.47 or 2.48, use `npx @n8n/cli@1.2.0` with `--include-archived-workflows=true` instead.
- `--include-variable-values=false` — keeps variable values out of a diagnostic file you do not need them in.
- `tar -xzf check.n8np` — the `.n8np` package is a tarball; this unpacks it so you can read `manifest.json`.

The export does not change your instance. It needs `N8N_URL` and `N8N_API_KEY` set in your environment, and the API key needs the `project:export` scope.

Now open `manifest.json` and compare two lists: the top-level `workflows` (what the package includes) and `requirements.workflows` (what included workflows point at). An ID present in `requirements.workflows` but absent from `workflows` is your missing dependency. Its `usedBy` field names the workflow that references it — that is the workflow to open. If the entry has no `name`, the target workflow was probably deleted.

> **Note:** the thread's CLI diagnostic was offered as a starting point by someone without an Enterprise instance to test against. The export is read-only, so the worst case is a manifest that does not settle it — in which case Step 2's manual sweep is the fallback, now aimed at the `usedBy` workflow instead of the whole instance.

## Step 2 - Clear the reference the manifest found

Open the workflow named in `usedBy` and fix the pointer, case by case:

**Copied workflow (the confirmed case).** Open each Execute Sub-workflow node and **reselect the depending workflow** from the dropdown, even if the name already looks right. The node can display a familiar name while still storing the old instance's ID; reselecting rewrites the stored ID to the sub-workflow in this instance. Save, then promote again. This is the exact fix the reporter confirmed.

**Personal-project sub-workflow.** Move the referenced workflow into a team project, or share it there, so the instance package includes it. Then promote again.

**Deleted sub-workflow.** Remove the referencing node, or repoint it at a living workflow. Check AI tool nodes that call a workflow too — they carry the same kind of reference.

**Error workflow.** Open the referencing workflow's Settings and check the Error workflow field. If it points at a personal or deleted workflow, repoint it at a team-project error workflow.

**Archived or disabled references.** If `usedBy` names an archived workflow, its references still count. Either fix the reference inside it, or delete the archived workflow if it is truly dead. The same goes for a disabled Execute Sub-workflow node: disabling does not remove the dependency — delete the node or reselect its target.

If the manifest shows no missing ID, do the manual sweep the first reply in the thread describes: open each workflow in the promote list and check every Execute Sub-workflow reference against the workflows actually in the package. The one pointing outside the list is the dependency. It is slower, but it covers instances where the CLI route is unavailable.

## Step 3 - Verify the fix worked

Run Instance Promote again. Success looks like this: the export completes, the commit lands in your Git repo, and the "dependency not included" count never appears. For extra certainty, re-run the Step 1 export first and confirm `requirements.workflows` now contains no ID missing from `workflows` — a clean manifest means a clean promote. If the export is clean but the Git sync itself then fails, check for [source control breaking on one malformed JSON file](/blog/fix-n8n-source-control-malformed-json-breaks-sync/) — a different failure at the next step of the same pipeline.

If the count drops from 2 to 1 instead of clearing, you fixed one reference and another is hiding. Repeat Step 1; the manifest will name the next `usedBy`.

## Prevent it next time

Treat every workflow copy or import as a reference-breaking event. When you copy a workflow with sub-workflows from another instance, immediately reselect the target in every Execute Sub-workflow node — before you forget which workflows arrived by copy. Keep callable sub-workflows in team projects from the start, so a personal-project pointer never forms. And when you delete a workflow, search for its callers first; a deleted target only surfaces at promote time, weeks later, as an unnamed count. Stale imports can poison the dependency index itself, too — if startup later hangs on [“Building Workflow Dependency Index” stuck forever after an upgrade](/blog/fix-n8n-dependency-index-rebuild-loops-forever/), suspect the same import history.

There is relief coming: on December 1, 2026, n8n merged PR #44929, which lists these dependencies in the instance Promote dialog before you promote. It was not in a release as of December 2, so until your version includes it, the manifest check in Step 1 is how you get the same information.

## Key Takeaways

1. **The count is a workflow ID, not a mystery.** "1 workflow dependency not included" means one referenced ID sits outside the instance package — and the error will not name it.
2. **Let the manifest name it.** `npx @n8n/cli package export --dependency-policy=reference-only --include-archived=true`, then compare `requirements.workflows` against `workflows` in `manifest.json`; `usedBy` points at the workflow to fix.
3. **Copied workflows need reselecting.** An Execute Sub-workflow node copied from another instance can keep the old ID — reselect the depending workflow to rewrite it. This was the reporter-confirmed fix.
4. **Check the quiet counters.** Personal-project targets, deleted workflows, archived workflows, error-workflow settings, and disabled nodes all count; a successful single-project promote proves nothing.

Next step: if your promote is stuck today, run the Step 1 export before opening a single workflow. Five minutes with `manifest.json` beats an afternoon of clicking through nodes.

*Sources: [community.n8n.io — Couldn't promote the instance](https://community.n8n.io/t/couldnt-promote-the-instance/332762).*
