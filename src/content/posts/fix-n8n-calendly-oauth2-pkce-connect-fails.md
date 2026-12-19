---
title: "Fix n8n Calendly OAuth2 Connect Failing: Calendly Now Requires PKCE"
description: "Calendly OAuth2 connects die with an 'unexpected condition' error because Calendly now requires PKCE. Here is the Generic OAuth2 fix that works today."
date: 2026-12-17
category: automation
tags: ["n8n", "error-fix", "calendly", "oauth2"]
draft: false
featured: false
image: "/og/fix-n8n-calendly-oauth2-pkce-connect-fails.webp"
---

You create a Calendly OAuth app, paste the Client ID and Secret into a new **Calendly OAuth2 API** credential in n8n, click **Connect my account** — and Calendly answers with an error page instead of a consent screen. Nothing about your app is wrong. Calendly now requires PKCE on every OAuth app, and n8n's built-in Calendly credential never sends it. This was reported on December 17, 2026 in [GitHub issue #47953](https://github.com/n8n-io/n8n/issues/47953), tracked internally as GHC-9975, with the cause verified in n8n's source and a tested one-line fix waiting on the n8n team. By the end of this post your Calendly connection will work again — through a Generic OAuth2 credential today, and through the built-in credential once the fix ships.

Quick definitions: **PKCE** (Proof Key for Code Exchange) is an OAuth2 extension where the client generates a secret `code_verifier`, sends its SHA-256 hash as `code_challenge` with `code_challenge_method=S256` in the authorization request, and proves possession of the verifier at token exchange. A **predefined credential** is n8n's ready-made credential type for a service, with URLs and scopes baked in; a **Generic OAuth2** credential is the same machinery with every field exposed for you to fill in.

## The symptom: connect dies before the consent screen

The failure shape in issue #47953 (n8n 2.48.6, self-hosted Docker) is exact:

1. Create an OAuth app in Calendly and add n8n's OAuth redirect URL to it.
2. Create a **Calendly OAuth2 API** credential and enter the Client ID and Client Secret.
3. Click **Connect my account**.
4. Calendly shows: *"An error has occurred. The authorization server encountered an unexpected condition which prevented it from fulfilling the request."*

Inspect the authorization URL n8n generated and the tell is visible: `code_challenge` and `code_challenge_method` are missing. Per [Calendly's OAuth app documentation](https://developer.calendly.com/creating-an-oauth-app), every OAuth app must use PKCE with S256, and authorization requests without a code challenge fail — which is precisely the request n8n sends.

One important scope check: **already-connected Calendly credentials keep working.** Token refresh does not depend on the grant type, so existing connections refresh normally. Only new connects and reconnects hit this error. If a working workflow suddenly lost Calendly access without anyone touching the credential, this is probably not your bug.

## Root cause: a hidden field pins the credential to the non-PKCE flow

Two pieces of n8n code combine to produce this:

1. **The Calendly credential hard-codes the old grant type.** In `packages/nodes-base/credentials/CalendlyOAuth2Api.credentials.ts`, `grantType` is a *hidden* field defaulting to `authorizationCode`. Hidden means the editor never shows it — there is no setting you can flip.
2. **n8n only adds PKCE for the `pkce` grant type.** The `shouldUsePkce()` check in `oauth.service.ts` adds `code_challenge` and `code_challenge_method=S256` to the authorization URL only when `grantType` is `pkce`, and the callback sends the matching `code_verifier` only on that path.

So the predefined credential can never produce a request Calendly accepts. The reporter proved the second half the hard way: manually appending a `code_challenge` to the authorization URL got Calendly to accept the request, but the connection then failed on n8n's side — n8n had generated no verifier, so it had nothing to send at token exchange. **Do not try to patch the URL by hand; a challenge without its verifier is useless.**

The upstream fix is one line — change the hidden default from `authorizationCode` to `pkce`, the same setup `AirtableOAuth2Api` already uses. The reporter tested it on a fork: a real Calendly OAuth app connected successfully, with 35/35 Calendly tests and 346/346 CLI OAuth tests passing. As of December 17, 2026 the issue is open under GHC-9975 and no fixed release is named, so use one of the two working paths below.

![Fig 1 — The challenge press: the verifier blank is hashed by the S256 drum into a challenge card that travels with the authorization request; only the matching verifier key opens the token gate on return.](/figures/fix-n8n-calendly-oauth2-pkce-connect-fails-challenge-press.svg)

## Step 1 - Confirm the missing parameters

Before changing anything, prove you have this bug and not a mistyped secret:

1. Open the failing Calendly OAuth2 API credential and click **Connect my account**.
2. On Calendly's error page, copy the authorization URL from the address bar (or open browser dev tools → Network and find the `auth.calendly.com/oauth/authorize` request).
3. Check the query string for `code_challenge` and `code_challenge_method`.

If both are absent, you have the PKCE bug — proceed to Step 2. If they are present and Calendly still errors, stop here: your problem is the app configuration (redirect URL mismatch, wrong client secret), not this issue.

## Step 2 - Connect through a Generic OAuth2 credential with PKCE

The Generic OAuth2 credential exposes the Grant Type field the Calendly credential hides. Create one with the exact values the predefined credential would have used:

1. Go to **Credentials → Add credential → OAuth2 API** (the generic one).
2. Set **Grant Type** to **PKCE**. This single choice is the fix — it makes n8n generate the verifier, send the S256 challenge, and present the verifier at token exchange.
3. Fill in the Calendly values:

| Field | Value |
|---|---|
| Authorization URL | `https://auth.calendly.com/oauth/authorize` |
| Access Token URL | `https://auth.calendly.com/oauth/token` |
| Client ID | your Calendly OAuth app's Client ID |
| Client Secret | your Calendly OAuth app's Client Secret |
| Scope | `users:read webhooks:read webhooks:write scheduled_events:read` |
| Authentication | **Header** (send credentials in the Authorization header) |

The URLs, scope string, and header authentication are copied from the predefined credential's own source, so the generic credential behaves identically — except it speaks PKCE.

4. Copy the **OAuth Redirect URL** n8n shows in this credential and make sure your Calendly OAuth app lists exactly that URL. A mismatch here fails with a different Calendly error, so check it before connecting.
5. Click **Connect my account**. You should now reach Calendly's consent screen, approve, and land back in n8n with the credential connected.

> **Note:** the Calendly Trigger node (version 2) only accepts the predefined Calendly OAuth2 API credential — it will not take this generic one. Step 2 restores API access through the HTTP Request node; Step 3 covers trigger-style event delivery.

## Step 3 - Use the connection, and bridge the Trigger if you need events

With the generic credential connected, call the Calendly API through an **HTTP Request** node:

- **Authentication:** Generic Credential Type → **OAuth2 API** → select the credential from Step 2.
- **URL:** `https://api.calendly.com/users/me` for a first test, then the resource you need (for example `https://api.calendly.com/scheduled_events?user=<your-user-uri>&min_start_time=<iso>&max_start_time=<iso>`).

If your workflow needs booking events pushed to it — what the Calendly Trigger does — bridge it with a webhook subscription and n8n's Webhook node:

1. Add a **Webhook** node (POST) to a new workflow, publish the workflow, and copy its production URL. The URL must be public HTTPS; Calendly rejects localhost and private addresses.
2. Get your URIs: `GET https://api.calendly.com/users/me` with your token returns `resource.uri` (your user) and `resource.current_organization` (your organization).
3. Create the subscription with an HTTP Request node (or curl), using your Step 2 credential — or a Calendly personal access token if this is your own account only. Paste the curl below into our [cURL to n8n converter](/tools/curl-to-n8n-converter/) to get the HTTP Request node JSON:

```bash
curl -X POST https://api.calendly.com/webhook_subscriptions \
  -H "Authorization: Bearer <your-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "<your-n8n-production-webhook-url>",
    "events": ["invitee.created", "invitee.canceled"],
    "organization": "<organization-uri-from-users-me>",
    "scope": "organization",
    "signing_key": "<a-long-random-string-you-store>"
  }'
```

What each field does: `url` is where Calendly POSTs deliveries; `events` names the booking events you want (`invitee.created` for a new booking, `invitee.canceled` for a cancellation — a reschedule arrives as one of each); `scope: "organization"` subscribes across the organization (requires an admin or owner role; use `"user"` plus a `user` URI for just yourself); `signing_key` makes Calendly sign deliveries with the `Calendly-Webhook-Signature` header so you can verify them — it is write-only, so store it before sending. Omit `signing_key` when using an OAuth app token, because Calendly then signs with the app's own signing key. A `201` response returns the subscription — save its `uri`; you need it to delete the subscription later (`DELETE https://api.calendly.com/webhook_subscriptions/<uuid>`).

Two delivery habits worth building in from day one: deduplicate on `payload.uri` + `event` (Calendly retries failed deliveries, so the same booking can arrive twice), and verify the signature header before trusting the payload, since deliveries carry invitee names, emails, and booking answers. If a cancellation should immediately offer the freed slot to a waitlist, the [Appointment Waitlist Backfill template](/templates/appointment-waitlist-backfill/) takes exactly this kind of cancellation webhook as its intake.

One more existing-workflow case: if your workflow still uses Calendly Trigger **version 1**, it offers an **Authentication** choice the v2 node dropped — switch it to **Personal Access Token** with a `calendlyApi` credential and the trigger works without OAuth at all. Personal access tokens only cover your own account, so this suits single-account setups, not apps serving other people's Calendly accounts.

## Step 4 - Verify everything works

Run these three checks in order:

1. **Credential check:** in the Step 2 credential, the connect flow completes and n8n shows the account as connected. Treat that badge as a starting point, not proof — a credential can show connected while holding no token at all, as covered in [Fix n8n "Unable to sign without access token": Connected With an Error Body](/blog/fix-n8n-unable-to-sign-without-access-token/).
2. **API check:** execute the HTTP Request to `https://api.calendly.com/users/me`. You should get HTTP 200 with your `resource` object. A 401 here means the token exchange failed — re-check the redirect URL on the Calendly app and the scope string for stray spaces.
3. **Event check (bridge only):** book a test meeting on your Calendly page. Within seconds your Webhook node should receive a POST with `"event": "invitee.created"`. Cancel the booking and confirm `invitee.canceled` follows. If nothing arrives, list subscriptions (`GET https://api.calendly.com/webhook_subscriptions?organization=<uri>&scope=organization`) and confirm the `callback_url` is your production URL, not a test URL from an unpublished workflow.

## What will not help

- **Editing the authorization URL by hand** — Calendly accepts the challenge, then token exchange fails because n8n holds no matching `code_verifier`. The reporter verified this dead end.
- **Recreating the Calendly OAuth app or re-entering the secret** — the request n8n builds is identical every time; the missing parameters are the whole problem.
- **Waiting for a settings toggle** — `grantType` is hidden in the predefined credential. There is nothing to switch in the UI until the upstream fix ships.

## Prevent it next time

- **Watch [issue #47953](https://github.com/n8n-io/n8n/issues/47953)** (GHC-9975). The fix is a one-line default change to `pkce`, and because n8n reads hidden OAuth fields from the credential type, saved credentials need no migration — after upgrading to the fixed release, the predefined Calendly credential should connect directly. Re-test with a fresh connect, then retire the generic credential and the webhook bridge if the Trigger covers your events again.
- **Keep the generic PKCE credential pattern in your toolbox.** Any provider that starts requiring PKCE breaks its predefined n8n credential the same way; the Generic OAuth2 + PKCE route is the standard bridge, as the Airtable credential's built-in `pkce` default shows.
- **Treat "unexpected condition" as a parameter problem, not a credentials problem.** When an OAuth connect dies before the consent screen, inspect the authorization URL first — the missing parameter is usually visible in plain sight.

## Key Takeaways

1. **Calendly now requires PKCE (S256) on every OAuth app**, and n8n's Calendly OAuth2 API credential hides `grantType: authorizationCode`, so its authorization requests never carry `code_challenge` — new connects die with "unexpected condition" (GH #47953, GHC-9975).
2. **Existing connections are unaffected** — token refresh does not depend on grant type; only new connects and reconnects fail.
3. **The fix today is a Generic OAuth2 credential with Grant Type = PKCE** and Calendly's own URLs and scope (`users:read webhooks:read webhooks:write scheduled_events:read`), used through the HTTP Request node.
4. **For trigger events, bridge with a webhook subscription** (`POST /webhook_subscriptions` → n8n Webhook node), or switch a v1 Calendly Trigger to a personal access token for your own account.
5. **Hand-editing the URL cannot work** — without n8n generating the `code_verifier`, the token exchange has nothing to prove.

Next step: run the Step 1 URL check on your failing credential now. If `code_challenge` is missing, build the Step 2 generic credential — five minutes later your Calendly workflows have their connection back.
