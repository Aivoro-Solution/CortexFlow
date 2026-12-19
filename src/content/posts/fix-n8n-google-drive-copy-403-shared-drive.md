---
title: "Fix n8n Google Drive Copy 403: cannotModifyViewersCanCopyContent on Shared Drives"
description: "Google Drive Copy worked for weeks, now 403s for Content Managers. One always-sent field is the cause. Here is the HTTP Request fix that copies cleanly."
date: 2026-12-16
category: automation
tags: ["n8n", "error-fix", "google-drive", "shared-drive"]
draft: false
featured: false
image: "/og/fix-n8n-google-drive-copy-403-shared-drive.webp"
---

Your Google Drive **File → Copy** step worked for weeks. Since about December 15, 2026 it fails with `403 Forbidden` and the reason `cannotModifyViewersCanCopyContent` — even though you never touched the workflow, and the copy option you supposedly "modified" is not even set. This was reported on December 16, 2026 in [GitHub issue #47768](https://github.com/n8n-io/n8n/issues/47768), tracked internally as GHC-9969, and the reporter's own A/B test isolates the cause to a single field n8n always sends. By the end of this post you will have a copy step that works again today, plus the cleanup for the duplicate copies the failure may have already left behind.

Quick definitions: a **shared drive** is a Google Workspace drive owned by the team, not a person, where members hold roles such as Content Manager or Manager. **Manager** (the API calls this role `organizer`) can change sharing restrictions; **Content Manager** (`fileOrganizer`) can add, edit, and move files but cannot change those restrictions. `copyRequiresWriterPermission` is a Drive file field meaning "disable copy, print, and download for readers and commenters" — a restriction only an owner or organizer may modify.

## The symptom: a 403 about a setting you never set

The failure shape in issue #47768 is exact:

1. The file lives in a shared drive.
2. The account behind your n8n Google Drive credential has the **Content Manager** role on that drive.
3. The node is **Resource: File, Operation: Copy**, with no options set.
4. The run fails with:

```text
403 Forbidden - perhaps check your credentials?
reason: cannotModifyViewersCanCopyContent
message: Only the owner or an organizer can modify the viewersCanCopyContent restriction.
```

Two details make this nastier than a normal 403. First, **Google still creates the copy before returning the 403**, according to the reporter. Second, if the node has **Retry on fail** turned on, every failed run leaves several orphaned copies behind — one per attempt — while the execution reports failure. So the visible symptom is "copy is broken" and the invisible symptom is a folder quietly filling with duplicates.

> **Warning:** Before you debug anything else, open the failing Google Drive node, go to **Settings**, and turn **Retry on fail** off. Every retry creates another copy. You will turn retries back on only after the fix below is verified.

## The root cause: n8n always sends the field, Google now checks it

The Copy operation builds its request body in `packages/nodes-base/nodes/Google/Drive/v2/actions/file/copy.operation.ts`. The reporter pinpointed the two lines:

```ts
const copyRequiresWriterPermission = options.copyRequiresWriterPermission || false;   // line 109
const body: IDataObject = { copyRequiresWriterPermission, parents };                   // line 133
```

Read that carefully. If you never set the option, `options.copyRequiresWriterPermission` is undefined, the `|| false` turns it into `false`, and the body still carries the field. **"Unset" and "set to false" produce the identical request.** There is no way, through the node's own settings, to leave the field out.

For weeks Google tolerated that. Around 17:00 UTC on December 15, 2026, Google started rejecting the field from anyone who is not a Manager of the shared drive — even when the value is `false`. Sending the field at all counts as "modifying the restriction," and only an owner or organizer may do that. Google's own capability model says the same thing: the file's `capabilities` include `canChangeCopyRequiresWriterPermission`, and a Content Manager does not have it.

The reporter's direct API test, as the same Content Manager account, is the whole diagnosis in two rows:

| Request body sent to Drive | Result |
|---|---|
| `{ "name": "x" }` | 200 OK — copy created |
| `{ "name": "x", "copyRequiresWriterPermission": false }` | 403 `cannotModifyViewersCanCopyContent` |

Same user, same file, same permissions. The only difference is one field with the value `false`. That is why reconnecting credentials, re-picking the file, or toggling the option in the node cannot fix this: the node sends the field either way.

![Fig 1 — The copy press: every request gets the extra permission stamp, and the role gate only lets organizers through.](/figures/fix-n8n-google-drive-copy-403-shared-drive-copy-press.svg)

*Fig 1 — The copy press. The document sheet slides under a stamp that always presses the `copyRequiresWriterPermission` field onto the request — set or unset, the stamp comes down. The role dial at left sits on Content Manager, and the gate accepts that stamp only from a Manager (organizer). The fix is not a different stamp value; it is sending the sheet through with no stamp at all. Readout: field sent `false` · without field 200 · with field 403.*

## Step 1 - Confirm this is your bug (two minutes)

You have this bug if all three are true: the file is in a shared drive, your credential account is a Content Manager (not Manager) there, and the error reason is `cannotModifyViewersCanCopyContent`. If the reason is different — [Google Drive "Quota Exceeded" errors](/blog/fix-n8n-google-drive-quota-exceeded/), `fileNotFound`, an OAuth scope error — this post is not your fix.

To confirm the role, open the shared drive in Google Drive, click **Manage members**, and find the account your n8n credential uses. If it says **Content manager**, you are in the affected group. If it says **Manager**, the node should still work, and your 403 has a different cause.

You can also confirm from the API side. A `files.get` call with `fields=capabilities` shows `canChangeCopyRequiresWriterPermission` for your account on that file. `false` there plus this 403 is the signature. Step 2's HTTP Request node gives you an easy place to run that check, but it is optional — the role check above is enough.

## Step 2 - Replace the Copy node with an HTTP Request node

The reporter-verified workaround is to make the same Drive API call yourself, with a body that simply omits the field. Replace the Google Drive Copy node with an **HTTP Request** node configured like this:

- **Method:** `POST`
- **URL:** `https://www.googleapis.com/drive/v3/files/<fileId>/copy?supportsAllDrives=true`
- **Authentication:** Predefined Credential Type → **Google Drive OAuth2 API** (your existing Drive credential — no new credential needed)
- **Send Body:** on, **Body Content Type:** JSON
- **Body:**

```json
{
  "name": "Copy of Quarterly Report",
  "parents": ["<destinationFolderId>"]
}
```

Here is what each part does:

- `<fileId>` is the ID of the file to copy — the long string in the file's Drive URL (`drive.google.com/file/d/<fileId>/view`), or the `id` your workflow already carries from an earlier Search or Get node. In an expression: `https://www.googleapis.com/drive/v3/files/{{ $json.id }}/copy?supportsAllDrives=true`.
- `supportsAllDrives=true` tells the API the request understands shared drives. Without it, shared-drive files can come back as not found.
- `name` is the copy's name. Omit it and Google names the copy "Copy of …" for you.
- `parents` is the destination folder ID. Omit it and the copy lands next to the source file.
- **The missing field is the fix.** Do not add `copyRequiresWriterPermission` in either state. A body without it copies cleanly as a Content Manager — that is the reporter's 200 row.

The response is the new file's metadata, including its `id` and `name`, so downstream nodes can keep using the copy's ID exactly as they did with the Drive node's output. If you need specific fields back, add `&fields=id,name,parents,webViewLink` to the URL.

> **Note:** If you genuinely need the copy to carry the "viewers cannot copy/print/download" restriction, this workaround cannot set it for you — setting it requires the Manager role, by Google's design. In that case use Step 3, or have a Manager set the restriction on the copy afterwards.

## Step 3 - Or promote the account to Manager (know the trade-off)

The other fix needs no workflow change: give the credential's account the **Manager** role on the shared drive. Managers may modify the restriction, so the node's always-sent field stops being rejected, and the original Copy node works as before.

Weigh this honestly. Manager is the drive's top role: it can change sharing settings and member roles, not just copy files. Promoting an automation account to Manager so a node bug stops biting is a real privilege increase, and it affects every workflow using that credential. It is the right call when the account already administers the drive; it is a poor trade when the account is a narrow automation identity. The HTTP Request route in Step 2 keeps the account's permissions exactly as they are, which is why it is the recommended fix.

## Step 4 - Clean up the orphaned copies

Because Google creates the copy before returning the 403, your destination folder may already hold duplicates from failed runs — several per run if retries were on. Before you re-enable anything:

1. Open the destination folder in Drive and sort by **Last modified**, newest first.
2. Look for repeated copies created at your workflow's run times since December 15, 2026 — typically identical names, or "Copy of …" variants, minutes apart.
3. Keep the one copy your downstream steps actually used (check its ID against later steps or your records), and move the rest to trash. Trashing is reversible for 30 days, so prefer trash over permanent delete while you are unsure.
4. If downstream steps consumed a copy from a "failed" run, verify which file ID they received — the execution failed, but the file exists, and a later manual step may have picked it up.

## Step 5 - Verify the fix end to end

Run the workflow once, manually, with retries still off:

1. The HTTP Request node returns **200** and a file object with a new `id`. That is the reporter's passing row, reproduced on your drive.
2. Open the destination folder: exactly **one** new copy, with the name you sent.
3. Run it a second time. Still exactly one new copy per run — no duplicates means the create-then-403 behavior is gone, because there is no 403.
4. Only now turn **Retry on fail** back on, if your workflow needs it. With the field omitted, a retry now means a genuine transient failure, not a guaranteed duplicate.

If the HTTP Request version still returns 403, read the `reason` field before changing anything else. `cannotModifyViewersCanCopyContent` on a body with no such field would contradict the reporter's test — re-check that your JSON body really omits it (a copied body from the Drive node is the usual culprit). A different reason means a different problem: `insufficientFilePermissions` points at the account's access to the source file or destination folder, and `fileNotFound` usually means the `supportsAllDrives=true` parameter or the file ID is wrong. If it returns 401 instead, suspect the credential selection before the Drive call: an [HTTP Request node sending requests without credentials when its Generic Auth Type is missing](/blog/fix-n8n-http-request-generic-auth-type-missing/) fails silently in exactly that shape.

## What n8n should ship, and what to watch

The upstream fix is small and the reporter already drafted it: only include the field when the user set it.

```ts
const body: IDataObject = { parents };
if (options.copyRequiresWriterPermission !== undefined) {
	body.copyRequiresWriterPermission = options.copyRequiresWriterPermission;
}
```

As of December 16, 2026, issue #47768 is open with Linear reference GHC-9969 and no fixed release named, so do not wait for an update if your copies matter today. When a release ships the fix, you can move back to the Google Drive node — or keep the HTTP Request node, which gives you the same call with full control over the body. Either way, the lesson generalizes: **an API field sent as `false` is not the same as a field not sent**, and permission-checked fields punish the difference.

## FAQ

### Why did this break suddenly if nothing in my workflow changed?

Google changed the enforcement, not n8n. The node has always sent `copyRequiresWriterPermission: false` when the option is unset; around December 15, 2026 Google began rejecting that field from non-Managers of shared drives. Your workflow is identical — the server's answer changed.

### Toggling the "Copy Requires Writer Permission" option in the node does not help. Why?

Because both states send the field. Unset becomes `false` via `|| false` in the node code, and set sends your chosen value. The rejection is about the field being present at all when the account lacks `canChangeCopyRequiresWriterPermission`, so no node setting avoids it. Only omitting the field (Step 2) or holding the Manager role (Step 3) works.

### Does this affect files in My Drive?

The reported failure is specific to shared drives, where Content Manager and Manager are distinct roles. In My Drive the file's owner can modify the restriction, so the same node behavior does not produce this 403. If you see `cannotModifyViewersCanCopyContent` on a My Drive file, check whether the file is actually owned by someone else and shared with your account as an editor.

### My execution failed but the copy exists. Did my workflow half-run?

The copy was created; the 403 came back on the restriction field, and n8n marked the node failed, so downstream nodes did not run. Treat the created file as an orphan unless a later manual step used it, and follow Step 4 before re-running. Execution status misleads in both directions with file nodes — this bug creates the file and reports failure, while the [S3 node uploading the wrong file when binary field names differ per item](/blog/fix-n8n-s3-upload-wrong-binary-field/) moves the wrong bytes and reports success — so verify the file itself either way.

## Key Takeaways

1. **The 403 is about a field's presence, not its value.** n8n's Drive Copy always sends `copyRequiresWriterPermission` (unset becomes `false`), and Google now rejects that field from shared-drive Content Managers.
2. **Turn Retry on fail off first.** Google creates the copy before returning the 403, so retries manufacture duplicates while reporting failure.
3. **The working fix omits the field.** An HTTP Request `POST` to `drive/v3/files/<fileId>/copy?supportsAllDrives=true` with a body of just `name` and `parents` copies cleanly — the reporter's 200-versus-403 test proves it.
4. **Manager role also works, at a privilege cost.** Prefer the HTTP Request route unless the account already administers the drive.
5. **Clean up before you re-enable.** Sort the destination by last modified, trash the orphans from failed runs, verify one copy per run, then restore retries.

Next step: audit your other Drive workflows for Copy operations on shared drives — any of them using a Content Manager credential broke on the same day, whether or not anyone has noticed the missing copies yet. Issue [#47768](https://github.com/n8n-io/n8n/issues/47768) is where the upstream fix will land; watch it for the release that lets the node omit the field itself.
