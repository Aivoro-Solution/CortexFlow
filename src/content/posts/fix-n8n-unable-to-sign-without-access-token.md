---
title: "Fix n8n \"Unable to sign without access token\": Connected With an Error Body"
description: "n8n says Account connected, then fails in 73 ms with Unable to sign without access token. The credential stored an HTTP 200 error body. Here is the fix."
date: 2026-12-15
category: automation
tags: ["n8n", "error-fix", "oauth2", "credentials"]
draft: false
featured: false
image: "/og/fix-n8n-unable-to-sign-without-access-token.webp"
---

Your credential says **Account connected**. The first HTTP Request node using it dies in 73 milliseconds with `Unable to sign without access token` — before anything is sent, so there is no HTTP status, no API response, nothing to debug on the provider side. This exact case was reported on December 14, 2026 on n8n Cloud 2.50.9 with a Generic OAuth2 credential pointed at Zoho, and n8n shipped a fix the same day. By the end of this post you will know why "connected" was lying, how to fix the real cause underneath, and which release stops it happening again.

Quick definitions: **OAuth2** is the sign-in protocol behind the Connect button on a credential; n8n exchanges a one-time code at the provider's **token endpoint** and stores the **access token** it gets back. "Signing" is n8n attaching that token to your request. No stored token, no signature, no request.

## The symptom: connected, then dead before transmission

The reported setup ([community.n8n.io t/336173](https://community.n8n.io/t/n8n-cloud-oauth2-fails-before-request-unable-to-sign-without-access-token/336173), December 14, 2026): n8n Cloud 2.50.9, HTTP Request node v4.5, Generic OAuth2 with Authorization Code grant, Zoho US authorization and token endpoints, `access_type=offline`, scope `ZohoCRM.modules.accounts.READ`. The credential showed "Account connected." Every run failed within 73 ms:

```text
Unable to sign without access token
```

That timing is the diagnostic. A request that reaches Zoho and gets rejected takes a network round trip and returns a status code. A 73 ms failure with no status means n8n stopped at its own desk: when it went to sign the request, the credential's stored token data had no `access_token` field at all.

## The root cause: an HTTP 200 error body, stored as a token

Here is the trap, confirmed in n8n's fix [PR #47447](https://github.com/n8n-io/n8n/pull/47447) (December 14, 2026): **some providers — Zoho and GitHub are the named examples — return OAuth2 token errors with HTTP 200 instead of HTTP 4xx.** n8n's OAuth2 client only checked 4xx responses for OAuth2 errors. So when the token endpoint answered 200 with an error JSON body (for example `invalid_client` for a wrong client secret or a data-center mismatch), the callback stored that error body as the credential's token data and marked the credential connected.

"Account connected" therefore only ever meant "the credential holds *some* token data." It never proved a token was in there.

![The token press: an isometric machine where a token-endpoint response block slides under a status stamp; the HTTP 200 stamp passes it through even though the block carries an error body and no access token, and the signing arm downstream stops empty. Notice the stamp checking the status code only, never the contents.](/figures/fix-n8n-unable-to-sign-without-access-token-token-press.svg)

*Figure 1 — The token press. The old client stamped any HTTP 200 token response as good and stored it, even when the body was an OAuth2 error with no `access_token` inside.*

Two things this error is **not**:

- **Not expiry.** The signing step does not check the expiry date. An expired token would still be sent, rejected by the provider, and then refreshed. This error means the token was never there.
- **Not the API rejecting you.** Nothing was transmitted. Do not debug scopes, endpoints or payloads on the request itself until the credential actually holds a token.

## Step 1 - Fix the underlying token-endpoint error first

Reconnecting on an unfixed version just re-stores the same error body. The error body exists because the token exchange genuinely failed, so fix that cause first. For Zoho, the checks from the December 14 thread, in order:

1. **Data center match.** The Access Token URL must match your Zoho account's data center. Zoho returns `invalid_client` on a domain mismatch — and on a wrong client ID or secret, which looks identical from n8n's side. Canada accounts hit a sharper version of this mismatch, covered in [Fix n8n Zoho OAuth2 for Canada Accounts Where CN Points to China](/blog/fix-n8n-zoho-oauth2-canada-region/).
2. **Client type and callback.** The Zoho client must be a **Server-based Applications** client, with the exact callback URL n8n shows in the credential (on Cloud, `https://oauth.n8n.cloud/oauth2/callback`).
3. **Scope string, exactly.** No stray spaces. The reported scope `ZohoCRM.modules.accounts.READ` is well-formed; a typo here fails the exchange the same silent way.

> **Warning:** do not paste tokens or your callback URL into a public thread while debugging this. If you need n8n Cloud Support, send the workspace URL, execution ID and the UTC time you last connected, privately — that is what they asked for in the thread.

## Step 2 - Prefer the predefined credential over Generic OAuth2

If a predefined credential type exists for your provider, use it. In the HTTP Request node, set **Authentication → Predefined Credential Type → Zoho OAuth2 API** instead of Generic OAuth2. You pick the token URL by region (AU, CN, EU, IN, US), which removes the data-center mismatch by construction — with one exception: Canada accounts have no matching option in the built-in credential (CN points at China), so they need the Generic OAuth2 workaround in [Fix n8n Zoho OAuth2 for Canada Accounts](/blog/fix-n8n-zoho-oauth2-canada-region/). The trade-off is scope: the predefined credential's scope is fixed and broader — `ZohoCRM.modules.ALL,ZohoCRM.settings.all,ZohoCRM.users.all` — where a Generic credential lets you ask for one narrow scope. For a production credential that must stay least-privilege, keep Generic and get Step 1 exactly right; for getting unblocked, predefined wins. Generic credentials also bridge the opposite gap, where a predefined credential cannot send what the provider now requires — as in [Fix n8n Calendly OAuth2 Connect Failing Because Calendly Now Requires PKCE](/blog/fix-n8n-calendly-oauth2-pkce-connect-fails/).

## Step 3 - Clear the poisoned credential and reconnect

Once the cause is fixed, the stored error body still sits in the old credential. Reconnect it fresh and run the node once immediately, so a real token is stored and proven in the same minute. If reconnecting still produces the sign error, delete the credential and recreate it from scratch rather than editing it — an edited credential can keep the stale token record. A brand-new credential that still will not sign, with Step 1 verified, is a support case: credential ID plus a fresh execution ID is what support will ask for.

## Step 4 - Upgrade so "connected" means connected

PR #47447 makes the OAuth2 client reject an HTTP 200 token response that contains an OAuth2 error **and no top-level access token**. The callback then renders the error page instead of marking the credential connected — you see `invalid_client` at connect time, where it belongs. The check lives in the token request layer, so it also covers token refresh and client-credentials flows, not just the first connect. A refresh that is never attempted because the provider answers 403 instead of 401 is a separate token-layer failure, covered in [Fix n8n Microsoft OAuth2 Token Refresh Failing on Power BI 403 TokenExpired](/blog/fix-n8n-microsoft-oauth2-403-token-refresh/). It deliberately does not require a top-level token unconditionally, so providers that return valid tokens in nested fields (Slack is the named example), or a valid token alongside an informational error description, keep working.

Release status as of December 15, 2026:

| Your line | Status |
|---|---|
| Beta (3.6) | **Fixed in 3.6.4** (December 14, 2026, backport PR #47468) |
| Stable (3.5) | Backport PR #47469 created December 14 — lands in the next 3.5 patch |
| 2.x | Backport PR #47470 created December 14 — lands in the next 2.x patch |

The reporter hit this on Cloud 2.50.9, so if you are on 2.x or 3.5 today, Steps 1–3 are your fix and the upgrade is your prevention. Self-hosted: pin the first patch release on your line that lists "Reject HTTP 200 OAuth2 token responses containing error" and recreate the container as usual.

## Verify it worked

Two checks, one for the credential and one for the fix:

1. Run the HTTP Request node. Success now looks like a real HTTP response from the provider — even a 401 from the API proves the request was signed and sent, which is the thing that was impossible before.
2. On a fixed version, deliberately connect a throwaway Generic OAuth2 credential with a wrong client secret against a provider that errors with HTTP 200. The callback should render the error and **not** mark the credential connected. That is exactly the test in PR #47447.

## Prevent it next time

- **Test every new credential with a real request immediately after connecting.** "Account connected" plus one successful call is proof; the badge alone is not.
- **Audit Generic OAuth2 credentials that have never had a successful execution.** Any of them could be holding an error body right now, waiting for its first production run to fail in 73 ms.
- **Alert on the sign error itself.** `Unable to sign without access token` in an execution means a credential is poisoned, not that an API is down — route it to whoever owns credentials, not to your API status page.

## Key Takeaways

1. **`Unable to sign without access token` means the credential never held a token** — the failure happens before transmission, so there is no provider response to debug.
2. **Zoho, GitHub and friends return OAuth2 errors with HTTP 200**, and n8n only checked 4xx — so the error body got stored and the credential showed "Account connected."
3. **Fix the exchange first** (data center, client type, exact callback, exact scope), then reconnect or recreate the credential to clear the stored error.
4. **The fix shipped in 3.6.4** on December 14, 2026, with 3.5.x and 2.x backports created the same day — after it, a bad exchange fails loudly at connect time instead of silently at run time.

Next step: search your executions for the sign error, then check every Generic OAuth2 credential that has never succeeded. If one is poisoned, you now know it will not heal itself.
