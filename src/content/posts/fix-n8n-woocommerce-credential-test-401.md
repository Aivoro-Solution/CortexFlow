---
title: "Fix n8n WooCommerce Credential Test Failing with 401 When Your Keys Actually Work"
description: "n8n says your WooCommerce credential is Unauthorized, but the WooCommerce node works with the same keys. Why the test lies, and the safe fix."
date: 2026-12-08
category: automation
tags: ["n8n", "error-fix", "woocommerce", "credentials", "api"]
draft: false
featured: false
image: "/og/fix-n8n-woocommerce-credential-test-401.webp"
---

Your WooCommerce API keys are valid, the WooCommerce node fetches products with them, and yet n8n's credential test insists: "Couldn't connect with these settings / Unauthorized." The obvious next click — turning on **Include Credentials in Query** — makes the test pass, but it also puts your consumer key and consumer secret into every URL, where they land in CDN, proxy, and web server access logs. By the end of this post you will know why the test fails while real requests succeed, how to prove your keys are fine without exposing them, and what to do until the upstream fix ships.

Quick definitions: a **WooCommerce API credential** in n8n stores your store URL plus a **consumer key** (`ck_...`) and **consumer secret** (`cs_...`) generated in WooCommerce under Settings → Advanced → REST API. **Basic auth** sends those two values in an `Authorization` header. **Include Credentials in Query** instead appends them to the URL as `?consumer_key=...&consumer_secret=...`. A **401** is the store saying the request did not authenticate.

## The symptom: test says 401, the node says 200

The reported case is precise, and every part of it matters. Create a WooCommerce API credential with valid keys and **Include Credentials in Query** turned off, then click Retry to test it: the test fails with 401 Unauthorized. Use that same credential in a WooCommerce node — Product → Get Many — and it works, returning 200. An HTTP Request node using the predefined WooCommerce credential also works. The same keys sent as a Basic auth header with curl work too.

That split is the fingerprint. If the keys were wrong, expired, or lacked permissions, everything would fail. When only the credential *test* fails, the test request itself is being built differently from the real requests — and in this case, it is. This is GitHub issue [#46559](https://github.com/n8n-io/n8n/issues/46559), reported December 7, 2026 against n8n 2.48.7 (self-hosted Docker, SQLite), and still open with no fixed release named as of December 8, 2026.

> **Warning:** Do not "fix" this by enabling Include Credentials in Query and moving on. It makes the test green by sending `consumer_key` and `consumer_secret` in the URL query string, where they are written into access logs at every hop. You would be trading a cosmetic test failure for a real credential leak.

## The root cause: `user` where the test path expects `username`

Inside n8n, the WooCommerce credential's `authenticate()` method in `WooCommerceApi.credentials.ts` attaches the keys like this:

```ts
requestOptions.auth = { user: consumerKey, password: consumerSecret }
```

The field is named `user`. That is not the name n8n's HTTP layer officially expects — the type wants `username`, and the code carries a `@ts-ignore` to silence the mismatch. Two request paths then handle this object differently:

- **The legacy request path** — used when nodes actually run — maps it correctly. In `packages/@n8n/backend-network/src/http/axios/legacy.ts`, the code reads `username: authObj.user || authObj.username`, so your consumer key reaches the Basic auth header and WooCommerce answers 200.
- **The credential-test path** — the `httpRequest` path through `convertN8nRequestToAxios` in `packages/@n8n/backend-network/src/http/axios/request.ts` — passes the `auth` object to axios unchanged. Axios reads `auth.username`, which is `undefined` here, so the Basic auth header goes out without the consumer key. WooCommerce sees an unauthenticated request and returns 401, with error code `woocommerce_rest_cannot_view` ("Sorry, you cannot list resources.").

So the test is not testing your keys at all. It is testing a request that never contained them. Enabling Include Credentials in Query "fixes" it only because the keys then travel in the URL, bypassing the broken header path entirely.

![Isometric figure of a credential testing press: a key card sits in a misaligned slot while a request envelope passes through the gate without the key attached, and a second lane carries the same card through successfully](/figures/fix-n8n-woocommerce-credential-test-401-credential-press.svg)

*Figure 1 — The credential test press. Notice the key card resting in the wrong slot on the test lane: the envelope goes through the gate without it and gets a 401, while the node lane carries the same card correctly and gets a 200. The readout uses the real numbers from the report: test 401, node 200, and the one-word field mismatch behind both.*

## Step 1 - Prove your keys work outside the credential test

Before changing anything, confirm the keys themselves are valid. This takes one curl command against your store's REST API, using the same Basic auth the node uses:

```bash
curl -u ck_your_consumer_key:cs_your_consumer_secret \
  "https://your-store.example.com/wp-json/wc/v3/products/categories"
```

Replace the placeholders with your real key, secret, and store domain. You should get a JSON list of product categories back. That response proves three things at once: the keys exist, they have read permission, and your store accepts Basic auth over HTTPS. If curl also returns 401, you have a different problem — regenerate the keys in WooCommerce (Settings → Advanced → REST API), check the key's permissions cover what you are doing, and confirm the store URL in the credential matches the site the keys were created on.

## Step 2 - Confirm the node path works with the same credential

Now test inside n8n, but through a node rather than the credential test:

1. Add a **WooCommerce** node to a scratch workflow.
2. Select the credential that "fails" its test, with **Include Credentials in Query** still off.
3. Set Resource to **Product** and Operation to **Get Many**, then execute the node.

You should see your products returned. That is the legacy request path mapping `user` to `username` correctly, exactly as the reporter observed. At this point you have proven the credential is good and only the test is broken — which means the correct fix is to change nothing about your keys.

## Step 3 - Keep credentials out of the URL and ignore the test result

With the proof in hand, the safe configuration is:

- **Include Credentials in Query: off.** This keeps the consumer key and secret in the `Authorization` header, out of URLs and logs.
- **Save the credential despite the failed test.** n8n lets you save and use a credential whose test failed; the warning is advisory, not a block.
- **Note it for your team.** Anyone who later opens this credential will see a red test and may "fix" it the dangerous way. A short note in your runbook — "WooCommerce credential test 401 is GH #46559, node works, do not enable query credentials" — prevents that.

If you previously enabled Include Credentials in Query to make the test pass, turn it back off and treat the keys as exposed: they have been sitting in URLs, which means they may be in your CDN, proxy, and server access logs. The clean move is to generate a fresh key pair in WooCommerce, update the n8n credential, verify with Step 1 and Step 2, then revoke the old keys.

## Step 4 - What the upstream fix looks like

There is nothing to patch in your own instance — this is a one-word bug in n8n's code, and the issue names both candidate fixes. Either `WooCommerceApi.credentials.ts` renames `user` to `username` in `authenticate()` (removing the need for the `@ts-ignore`), or `convertN8nRequestToAxios` learns the same `user || username` fallback the legacy path already has. The second option would also protect any other credential type making the same mistake.

Until a release containing that change ships, the credential test for WooCommerce will keep failing whenever Include Credentials in Query is off. When you upgrade n8n, re-run the credential test: a green result with query credentials off is how you will know the fix has landed. The issue also suggests updating the docs, which currently steer users toward the query-string workaround — if you followed those docs, Step 3's key rotation advice applies to you.

## Verify it worked

You are done when all three of these hold at the same time:

1. The curl command from Step 1 returns your product categories as JSON.
2. A WooCommerce node using the credential returns products with **Include Credentials in Query** off.
3. The credential is saved with query credentials off, even though its built-in test still shows 401.

If the first two pass and the third is set, your workflows are authenticating correctly and your keys are not in any URL. The red test is a known cosmetic bug, not a sign of a broken store connection. If that cosmetic 401 is also paging you through instance logs, the alerting side is covered in [Fix n8n Error-Level Log Alerts Firing for User Mistakes and 4xx Responses](/blog/fix-n8n-error-log-alerts-user-errors/).

## Prevent it next time

The general lesson is bigger than WooCommerce: **a credential test is a separate code path from the node that uses the credential**, and the two can disagree in either direction. The pre-execution credential checker has its own version of this split, covered in [Fix n8n "does not have access to the credential" After Upgrading: Wrong-Typed Selector Values Are Now Checked](/blog/fix-n8n-credential-access-check-wrong-type-selector/). When a test fails but the node works — or the reverse — believe the node, verify with an independent request like the curl check above, and never accept a workaround that moves secrets into URLs just to turn a status green. And when a real 401 does occur in production, make sure your error workflow actually catches it — `httpCode` can arrive as a string, as covered in [Fix n8n Error Workflow Dropping 401s: httpCode Arrives as a String](/blog/fix-n8n-error-workflow-httpcode-string-401/). Secrets in query strings end up in logs, browser history, and error reports; a misleading red badge costs you nothing by comparison.

## FAQ

### Are my WooCommerce keys broken if the credential test fails?

Not necessarily — that is exactly this bug. If the WooCommerce node and a curl Basic auth request both succeed with the same keys, the keys are fine and only n8n's test request is malformed.

### Should I enable "Include Credentials in Query" to make the test pass?

No. It puts your consumer key and secret in the URL, where they are captured by CDN, proxy, and web server access logs. Keep it off, save the credential anyway, and rely on the node test in Step 2.

### I already used query credentials. What should I do?

Generate a new key pair in WooCommerce, update the n8n credential, turn Include Credentials in Query off, verify with curl and a node run, then revoke the old keys. Assume the old pair may exist in logs.

### Does this affect n8n Cloud too?

The report is from a self-hosted Docker instance on n8n 2.48.7, and the faulty code is in the shared credential and HTTP layers rather than anything self-hosting-specific. Wherever you run n8n, the Step 1 and Step 2 checks tell you whether you are hitting it.

### When will the credential test work properly?

When n8n ships the fix from GH #46559 — renaming `user` to `username` in the WooCommerce credential, or mapping it in the axios conversion. As of December 8, 2026 the issue is open with no fixed release named, so check the test again after each upgrade.

## Key Takeaways

1. **The WooCommerce credential test can fail with 401 while your keys are perfectly valid** — the test request drops the consumer key because the credential sets `auth.user` where the test path reads `auth.username`.
2. **The node path works** because the legacy request code maps `user` to `username`; only the credential test goes through the unmapped axios path.
3. **Never fix this with Include Credentials in Query** — it turns the test green by putting your consumer key and secret into URLs and access logs.
4. **Prove keys independently**: curl with Basic auth plus a WooCommerce Get Many node run tells you the truth the credential test cannot.
5. **If you already exposed keys in URLs, rotate them** — new key pair, update n8n, revoke the old pair.

Next step: open your WooCommerce credential, confirm Include Credentials in Query is off, and run the Step 2 node check once so you have seen the 200 with your own eyes before trusting the setup in production.
