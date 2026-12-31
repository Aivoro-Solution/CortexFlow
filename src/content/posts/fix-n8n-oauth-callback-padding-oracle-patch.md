---
title: "Fix n8n OAuth Callback Padding Oracle: Patch to 2.50.9 / 3.5.6"
description: "n8n GHSA-3jgj-pgcx-f7g2: the unauthenticated OAuth callback decrypted state before verifying it, leaking plaintext via distinct errors. Patch now."
date: 2026-12-14
category: automation
tags: ["n8n", "error-fix", "security", "oauth"]
draft: false
featured: false
image: "/og/fix-n8n-oauth-callback-padding-oracle-patch.webp"
---

Your n8n instance answers two different errors to a tampered OAuth callback — and that difference is enough for an unauthenticated attacker to recover plaintext encrypted with your instance key. That is **GHSA-3jgj-pgcx-f7g2**, one of the eight advisories in n8n's December 10, 2026 security update. By the end of this post you will know whether your version is exposed, which release fixes it on your line, and what to put in front of the callback until you can patch.

Quick definitions: **OAuth** is the protocol n8n uses when you connect a credential by signing in to Google, Microsoft or another provider instead of pasting a key. The **callback** is the URL the provider redirects back to after sign-in, carrying a `state` value n8n encrypted with its instance key. A **padding oracle** is an endpoint whose different error answers reveal whether decrypted data had valid padding — enough, repeated many times, to recover the plaintext byte by byte without knowing the key.

## The symptom: a scanner flag, not a workflow error

Nothing in your workflows fails. The failure shape is an advisory match against your running version:

```text
GHSA-3jgj-pgcx-f7g2
Padding Oracle in the OAuth Credential Callback Exposes Data Encrypted With the Instance Key
Fixed: 2.50.9, 3.5.6, 3.6.1
```

Per the [n8n advisory GHSA-3jgj-pgcx-f7g2](https://github.com/n8n-io/n8n/security/advisories/GHSA-3jgj-pgcx-f7g2), the OAuth credential callback endpoint did not require authentication, decrypted the `state` value supplied in the request with the instance encryption key **before verifying it**, and returned different errors depending on the outcome. An unauthenticated attacker who had obtained a value encrypted with the instance key could use those responses as a padding oracle to recover its plaintext.

Two prerequisites matter. The attacker needs a ciphertext produced with your instance key to start from — this is not "anyone decrypts anything." And the oracle needs many requests, which is exactly why rate-limiting shows up in the workarounds below. Neither prerequisite makes it safe to wait: the endpoint was reachable without a login.

## The root cause: decrypt first, verify later, answer differently

A safe callback verifies that the `state` value is authentic before trusting or decrypting it, and answers every failure the same way. Here the order was reversed — decrypt, then verify — and the error depended on how decryption went. Valid padding produced one answer, invalid padding another. That single bit per request is the whole oracle: vary the ciphertext, watch which error comes back, and the plaintext falls out one byte at a time.

![The padding oracle press: an isometric machine where encrypted state blocks slide on a rail under an unauthenticated callback gate, and two different error lamps reveal whether padding was valid. Notice the gate decrypting before any verification stamp — the distinct answers are the leak.](/figures/fix-n8n-oauth-callback-padding-oracle-patch-oracle-press.svg)

*Figure 1 — The padding oracle press. The unauthenticated OAuth callback decrypted `state` before verifying it and answered differently per outcome, turning its errors into a plaintext-recovery oracle.*

## Step 1 - Check the version actually running

Do not trust the tag you meant to deploy; ask the running process:

```bash
docker exec <your-n8n-container> n8n --version
```

For a non-Docker install, `n8n --version` on the host works the same way. Compare against the fixed boundaries from the advisory:

| Your line | Fixed for GHSA-3jgj-pgcx-f7g2 |
|---|---|
| 2.x | **2.50.9 or later** |
| Stable (3.x) | **3.5.6 or later** |
| Beta (3.6) | **3.6.1 or later** |

The advisory lists no 1.x fix for this flaw. If you are still on 1.x, treat the Step 3 workarounds as mandatory and plan the move to a supported line — the December 10 update's other advisories already left 1.x partially uncovered. n8n Cloud instances are patched automatically.

> **Warning:** check every instance, not just production. Staging, demo and client instances are where an old version plus a public callback URL survive together.

## Step 2 - Patch to the fixed release on your line

Pin the exact fixed tag instead of floating on `latest`, so the next restart cannot silently move you again:

```yaml
services:
  n8n:
    image: n8nio/n8n:2.50.9   # or 3.5.6 on the stable 3.x line
```

Then recreate and re-check the running version:

```bash
docker compose pull n8n && docker compose up -d n8n
docker exec <your-n8n-container> n8n --version
```

You should see `2.50.9`, `3.5.6`, `3.6.1` or later. Patching to these releases also covers the rest of the December 10 batch, including the two High advisories — prototype pollution and credential-field XSS — so this one upgrade closes the whole set on the 2.x and 3.x lines.

Our free [n8n Security Advisory Triage template](/templates/n8n-security-advisory-triage/) watches the GitHub Advisory Database daily and alerts you when a release affects your version, which is how a fix like 2.50.9 reaches you before a scanner does.

## Step 3 - If you cannot patch today, shrink the oracle

The advisory's own workarounds, in order of strength:

1. **Restrict instance access to fully trusted users only.** This does not close an unauthenticated endpoint, but it limits who can obtain instance-key ciphertexts to feed it.
2. **Network-level controls:** restrict access to the n8n instance, including its OAuth callback endpoints, to trusted networks. If your OAuth providers must reach the callback from the internet, allowlist the callback path only and keep the editor behind your VPN or SSO proxy.
3. **Rate-limit unauthenticated requests to the OAuth callback endpoints at the reverse proxy.** A padding oracle needs many requests per recovered byte; a tight limit turns hours into impractical. For nginx, that is a `limit_req_zone` on the callback location with a low rate and `burst` near zero for unauthenticated traffic.

n8n is explicit that these do not fully remediate the risk. They buy time for the upgrade in Step 2, nothing more.

## Verify it worked

1. `n8n --version` inside the running container reports 2.50.9, 3.5.6, 3.6.1 or later.
2. A normal OAuth credential reconnect still completes — connect or reconnect one credential end to end and run a workflow using it.
3. Your proxy rate-limit rule is in place if you applied Step 3, and its log shows the callback path being counted.

Do not test the oracle itself against a production instance you do not own, and do not paste real `state` values into tickets or chats while investigating — a captured ciphertext is the attack's starting material.

## Prevent it next time

- **Pin versions, patch on advisory days.** n8n publishes security updates roughly every two weeks; the December 10 batch fixed eight advisories at once. Floating tags plus a monthly upgrade habit is how instances sit exposed between batches. The same batch's sandbox escape is covered in [Fix n8n CVE-2026-149414: Expression Sandbox Escape Patch (2.49.2 / 3.4.0)](/blog/fix-n8n-cve-2026-149414-sandbox-escape-patch/).
- **Keep the editor off the open internet** where you can. The callback must be reachable for OAuth to work; the editor and API do not have to share that exposure.
- **Rate-limit unauthenticated endpoints by default** at the proxy, not after an advisory names one.
- **Treat ciphertexts as sensitive.** Values encrypted with the instance key should not travel in logs, screenshots or support tickets.

## Key Takeaways

1. **GHSA-3jgj-pgcx-f7g2 is a decrypt-before-verify flaw** — the unauthenticated OAuth callback decrypted `state` with the instance key and answered differently per outcome, creating a padding oracle.
2. **Patch to 2.50.9, 3.5.6 or 3.6.1** depending on your line; there is no 1.x fix listed, and Cloud is patched automatically.
3. **The attacker needs an instance-key ciphertext first** — keep encrypted values out of logs and tickets, and rate-limit the callback to starve the oracle.
4. **Workarounds only buy time** — trusted users, network controls and proxy rate limits do not fully remediate; the upgrade does.

Next: check the other December 10 advisories against the same version number — if this patch moved you to 2.50.9 or 3.5.6, the prototype pollution and credential XSS flaws are closed by the same upgrade; the audit steps for those two flaws are in [Fix n8n Prototype Pollution and Credential XSS: Patch to 2.50.9 / 3.5.6](/blog/fix-n8n-prototype-pollution-credential-xss-patch-dec-10/). A newer batch followed on December 23, 2026 — seven more advisories, five High — covered in [Fix n8n Dec 23 Security Flaws: Patch to 3.7.5 / 2.50.19](/blog/fix-n8n-security-update-dec-23-2026-patch/).
