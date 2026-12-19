---
title: "Fix n8n Google Credential \"Needs to Be Reconnected\" Every 7 Days"
description: "Your n8n Google Sheets or Gmail credential dies every week with a reconnect error. The cause is Google's Testing mode, and one setting ends it."
date: 2026-12-05
category: automation
tags: ["n8n", "error-fix", "google", "oauth2"]
draft: false
featured: false
image: "/og/fix-n8n-google-credential-reconnect-7-days.webp"
---

Your Google Sheets workflow ran fine all week. On day eight it fails, and n8n says the credential needs to be reconnected. You reconnect, everything works again — for exactly seven more days. This is not n8n losing your login. It is Google expiring the token on a schedule, because your OAuth app is still in Testing mode. By the end of this post you will know how to confirm that in one minute, publish the app so the expiry stops, and pick the right alternative if publishing is blocked.

Quick definitions: an **OAuth2 credential** is how n8n proves to Google that it may act on your account; you create it with your own Client ID and Client Secret from Google Cloud. A **refresh token** is the long-lived key n8n stores so it can get fresh access tokens without asking you to sign in again. Your OAuth app's **publishing status** — Testing or In production — decides how long Google lets that refresh token live.

## The symptom: works for a week, then "needs to be reconnected"

The reported case (community.n8n.io thread 333269, December 3, 2026) is a self-hosted n8n in Docker with Google Sheets and Gmail credentials built on the user's own Client ID and Client Secret. Both worked at first, then workflows started failing with:

```
The credential "Google Sheets account" needs to be reconnected.
Access could not be refreshed because the connected account has revoked
access, the refresh token expired, or the account password or permissions changed.
```

The diagnostic detail is the timing: it dies about seven days after you last signed in, every time. Not six days, not eight. Reconnecting always fixes it — temporarily. The reporter checked Google Cloud and found the consent screen set to **External → Testing**, which is the whole story.

## The root cause: Testing mode gives refresh tokens a 7-day life

Google's OAuth documentation is specific about this combination: a project whose user type is **External** and whose publishing status is **Testing** is issued refresh tokens that expire seven days after consent. The only exemption is an app that asks for nothing but name, email, and profile. Gmail, Sheets, and Drive always ask for more, so the token n8n stores stops working a week after you sign in, and the next refresh fails — which n8n reports as the reconnect error above.

Testing mode also caps the app at the 100 test users listed on it. It exists for development, not for a workflow you expect to run unattended. Nothing in n8n can extend the token; the expiry is enforced by Google, so the fix lives in Google Cloud, not in your workflow.

![Isometric figure of a token press: a seven-segment day wheel counts from consent while a lit stamp presses a seven-day expiry into the token card below](/figures/fix-n8n-google-credential-reconnect-7-days-token-press.svg)

*Figure 1 — The token press as a machine: the day wheel counts seven segments from consent, and the lit stamp presses that limit into every refresh token issued while the app is in Testing. Notice the lit pointer resting on the seventh segment — publishing the app In production lifts the stamp, which is why the reconnect error stops. Readout: Testing 7 days, In production no 7-day limit.*

## Pick your fix

| Fix | What changes | Trade-off |
| --- | --- | --- |
| **A. Publish the app In production (preferred)** | Refresh tokens stop expiring at 7 days; you reconnect each credential once | Branding must be complete first; Gmail shows an unverified-app screen |
| **B. Personal mode (own account only)** | New project that avoids the 7-day rule without publishing | Only the Google account that created it can authorize; new Client ID/Secret |
| **C. Service account (Sheets, server-to-server)** | No user sign-in, no refresh token at all | Works for Sheets/Drive-style access, not for acting as your Gmail account |
| **D. Internal user type (Workspace orgs)** | Org-only app; the External 7-day rule does not apply | Requires a Google Workspace organization |

Fix A is the permanent fix for most self-hosters. The thread's reporter used Fix B because their Publish button was greyed out and both credentials used their own account.

## Step 1 - Confirm your app is in Testing

Open the Google Cloud project that owns the OAuth client your n8n credential uses, and go to **Google Auth Platform → Audience** (console.cloud.google.com/auth/audience). Read **Publishing status**. If it says **Testing**, you have this bug — no further diagnosis needed. If it already says **In production** and tokens still die weekly, your cause is different: check for a revoked grant, a changed account password, or an org policy, and skip to the last section.

## Step 2 - Publish the app (Fix A)

On the same Audience page, click **Publish app** and confirm. The status becomes **In production**.

> **Note:** If **Publish app** is greyed out, Google is waiting on the **Branding** page. The December 3 thread hit exactly this: app name, support email, and developer contact were filled in, but the **Application home page**, **Privacy policy**, and **Terms of service** URLs were empty, and no **Authorized domain** was set. Fill in all three links (they must sit on a domain you list under Authorized domains), save, then return to Audience — the button unlocks. An empty authorized-domain input box left open can also block saving with an "Invalid domain" error; delete the empty row.

After publishing, Google may prompt you to submit the app for verification because Gmail scopes are restricted. For your own use you can close that prompt: your app is already In production, and unverified production apps can serve up to 100 lifetime users. Verification only matters when people outside your account sign in.

## Step 3 - Reconnect each credential once

Publishing alone does not rescue the token n8n already holds — it was issued in Testing and still expires at seven days. In n8n, open each Google credential that uses this client (Sheets, Gmail, Drive), click **Sign in with Google**, and reconnect the same account. Google will show an "unverified app" warning for restricted scopes like Gmail; click **Advanced**, then continue to your app. The new token is issued under production rules and does not carry the 7-day limit.

If you run Gmail automation — for example the [Gmail AI auto-labeling triage template](/templates/gmail-ai-auto-labeling-triage/) — this reconnect is the step that stops it from silently dying every Monday.

## Step 4 - Personal mode, if publishing is blocked (Fix B)

If both credentials use your own Google account and you would rather not complete the branding requirements, Google's Personal mode avoids the expiry without publishing. It needs a new project, because an existing External app cannot switch to Personal:

1. Open console.cloud.google.com/auth/overview/personal signed in with the Google account you use in n8n.
2. Choose **Web application** and paste the **OAuth Redirect URL** from your n8n credential into **Authorized redirect URIs** — it must match exactly, or Google blocks the flow as covered in [Fix n8n Google OAuth2 Redirect URI Mismatch Error](/blog/fix-n8n-google-oauth2-redirect-uri-mismatch/).
3. Enable the Gmail, Google Sheets, and Google Drive APIs in the new project.
4. Put the new Client ID and Client Secret into your existing n8n credentials and reconnect each one.

Only the account that created the Personal app can authorize it, so this route fails if a workflow must act on someone else's account. The reporter in thread 333269 followed these steps and closed the thread.

## Step 5 - Service account for Sheets-only work (Fix C)

If the Sheets side is server-to-server and no person needs to log in, a Google **service account** removes the problem class entirely: share the sheet with the service account's email address and use the Service Account credential in the Google Sheets node. There is no refresh token, so there is nothing to expire. This does not replace a Gmail credential acting as your mailbox.

## Verify it worked

Run each affected workflow once after reconnecting — it should pass immediately. The real proof is the calendar: note the reconnect date, and check the workflow again on day eight. Under Testing it would have failed; In production (or Personal mode) it keeps running. If it still fails at seven days, you almost certainly reconnected before publishing, or reconnected a credential that uses a different Google Cloud project's client — repeat Step 1 on the project that actually owns that client.

## Prevent it next time

- **Treat Testing as development-only.** Any Google Cloud project whose credentials feed a production workflow should be In production, Internal, or Personal from day one.
- **Remember the other expiry.** A production refresh token that goes six months without use is also revoked by Google. A quarterly workflow can cross that line; run it at least twice a year or expect one reconnect.
- **Watch for the pattern, not the message.** The reconnect error text lists four causes. The 7-day rhythm is what identifies this one; a failure right after a password change or a permissions edit points elsewhere. If an execution instead blocks before anything runs with a credential-access error after an upgrade, see [Fix n8n "does not have access to the credential" After Upgrading: Wrong-Typed Selector Values Are Now Checked](/blog/fix-n8n-credential-access-check-wrong-type-selector/).

## Key Takeaways

1. **Weekly reconnects mean Testing mode.** External user type plus Testing publishing status makes Google expire refresh tokens after seven days; Gmail, Sheets, and Drive scopes are never exempt.
2. **Publish, then reconnect — both steps.** Publishing stops new tokens from expiring, but the token n8n already holds keeps its 7-day limit until you sign in once more.
3. **A greyed-out Publish button means incomplete Branding.** Homepage, privacy policy, and terms URLs on an authorized domain unlock it.
4. **Personal mode and service accounts are valid exits.** Personal mode fits own-account setups; a service account fits Sheets work with no user sign-in.
5. **Production tokens still die after six unused months.** Rarely-run workflows need an occasional execution or one planned reconnect.

Next step: open your Google Cloud Audience page now and read the publishing status — if it says Testing, you have found next week's outage before it happens.
