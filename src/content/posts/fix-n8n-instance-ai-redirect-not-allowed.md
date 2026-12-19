---
title: "Fix n8n Instance AI \"Redirect Is Not Allowed\" on Cross-Domain Redirects"
description: "n8n Instance AI stops with 'Redirect is not allowed' when a page moves domains. Upgrade to 2.50.0 or give the agent the final URL directly."
date: 2026-11-29
category: automation
tags: ["n8n", "error-fix", "instance-ai", "ai-agent"]
draft: false
featured: false
image: "/og/fix-n8n-instance-ai-redirect-not-allowed.webp"
---

You ask n8n's Instance AI to read a documentation page, approve the domain it asks about, and instead of the page content you get a refusal: the redirect "is not allowed". The page itself loads fine in your browser. The problem is not the site — it is that the site moved domains, and on affected n8n versions the agent's fetch tool treats a cross-domain redirect as a final failure instead of asking you about the new domain. By the end of this post you will know exactly which versions are affected, the two ways to fix it, and how to verify the fix.

Quick definitions: **Instance AI** is n8n's built-in AI assistant (the `instance-ai` module) that can research pages and build workflows for you. Its **`fetch-url`** research action downloads a page you point it at. A **redirect** is an HTTP response that sends the fetcher from one URL to another — for example, an old documentation domain forwarding to a new one. A **registrable domain** is the part of a host you actually register, like `directus.io` or `directus.com`.

## The symptom: the agent refuses a page that loads fine in a browser

The reported case (n8n 2.46.6, self-hosted Docker) is asking Instance AI to read the Directus guides. Directus documentation now lives on `directus.com`, and the old `directus.io` URLs redirect there. The agent stops with:

```
Redirect from directus.io to directus.com is not allowed
```

The full internal message ends with "Skip this URL", and the agent treats that as final — it does not ask you whether the new domain is acceptable, and it does not retry. Same-domain redirects (for example `example.com/old` → `example.com/new`) work fine; only a jump to a different registrable domain triggers this. The issue is tracked as [GitHub #44410](https://github.com/n8n-io/n8n/issues/44410), opened November 18, 2026.

## The root cause: a security boundary with no way through it

Instance AI asks for your approval before fetching a new domain. That approval is a deliberate security boundary: you decide which sites the agent may read. The bug is in how the boundary handled redirects. When `fetch-url` followed a redirect outside the original registrable domain, it threw the "not allowed" error immediately instead of suspending the fetch and showing you the usual approval prompt for the redirect target.

So the flow broke in a specific way: you approved `directus.io`, the server replied "go to `directus.com`", and instead of asking "may I read `directus.com`?", the tool failed outright. Any site that moved domains — a common event for documentation — became unreadable to the agent, with no user action able to change that.

## Pick your fix

| Fix | What changes | Trade-off |
|---|---|---|
| **A. Upgrade to n8n 2.50.0+ (preferred)** | Cross-domain HTTPS redirects now ask for approval of the target domain | Requires an n8n upgrade |
| **B. Give the final URL (workaround)** | Point the agent at the post-redirect address directly | You must find the final URL yourself, per page |

## Before you start

You need a self-hosted n8n with Instance AI enabled, and you need to know your current n8n version. Check it in **Settings → About** in the editor, or from the container:

```bash
docker exec <your-n8n-container> n8n --version
```

If you run n8n from npm instead of Docker, use `n8n --version` directly. Replace `<your-n8n-container>` with your container name.

## Step 1 - Confirm you are hitting this bug

Ask Instance AI to read a page you know redirects to another domain — the reported example is `https://directus.io/docs/guides/connect/relations`. Approve the first domain when prompted. If the agent then stops with "Redirect from … to … is not allowed" naming two different domains, you have this bug. If instead the fetch fails with a timeout, a 403, or a TLS error, you have a different problem — do not apply this fix blindly.

## Step 2 - Upgrade to n8n 2.50.0 or later

The fix shipped in `n8n@2.50.0` ([PR #44491](https://github.com/n8n-io/n8n/pull/44491), approved and live-tested by a reviewer on November 20, 2026). For Docker Compose installs, update the image tag and recreate the container:

```bash
docker compose pull n8n
docker compose up -d n8n
```

Here is what changes after the upgrade:

- **HTTPS cross-domain redirects now prompt you.** The fetch suspends and shows the usual domain approval card for the redirect target. Approve it (allow once, allow domain, or allow all) and the fetch continues to the new domain. Deny it and the agent reports "User denied access to this URL."
- **Same-domain HTTPS redirects are still followed automatically**, exactly as before.
- **Redirects to plain HTTP are still rejected without a prompt.** An HTTPS page redirecting down to HTTP is a downgrade, and the fix deliberately keeps that blocked.
- **Admin-blocked hosts stay blocked.** If your instance blocks a host, a redirect to it does not get an approval card.

> **Note:** If the server restarts between the approval prompt and your decision, the fetch simply redirects again and prompts once more. Nothing is lost; approve the target domain again.

## Step 3 - Workaround if you cannot upgrade yet

On versions before 2.50.0, skip the redirect yourself: give the agent the final URL instead of the redirecting one. Find the final address by opening the page in your browser and copying the URL from the address bar after it settles, or from the command line:

```bash
curl -s -o /dev/null -w '%{url_effective}\n' -L https://directus.io/docs/guides/connect/relations
```

This prints the URL after all redirects — for the Directus example, the `directus.com` address. Paste that final URL into your Instance AI prompt. The agent then approves and fetches the target domain directly, and no cross-domain redirect ever happens. This works per page, so it is a stopgap, not a cure: every new redirecting link needs the same treatment until you upgrade.

## Step 4 - Verify the fix worked

After upgrading, repeat Step 1: ask Instance AI to read `https://directus.io/docs/guides/connect/relations`. You should see two approval cards in sequence — first `directus.io`, then `directus.com` — and after approving both, the agent returns the page content. As a negative check, deny the second card once: the agent should report that access was denied and stop, rather than reading the page anyway. If you used the Step 3 workaround instead, verify by confirming the agent reads the final URL with a single approval card and no redirect error.

## Prevent it next time

Keep Instance AI instances on a current n8n release — this class of bug (a security prompt that cannot be answered) is exactly what point releases fix; our [n8n Security Advisory Triage template](/templates/n8n-security-advisory-triage/) watches new advisories so those releases reach you on schedule. When you share documentation links with the agent, prefer canonical URLs on the current domain over old ones that redirect. And if a fetch still fails after 2.50.0, read the exact message before changing anything: an HTTP downgrade rejection and an admin-blocked host are both intentional blocks, not this bug. A redirect error at OAuth connect time is a different problem again — see [Fix n8n Google OAuth2 Redirect URI Mismatch Error](/blog/fix-n8n-google-oauth2-redirect-uri-mismatch/) — and an MCP client that cannot register at all is [the MCP OAuth 'Couldn't Register' error in Claude.ai](/blog/fix-n8n-mcp-oauth-register-claude-ai/).

## Key Takeaways

1. **The error is a missing approval prompt, not a bad site.** On affected versions, `fetch-url` threw "Redirect … is not allowed" instead of asking you to approve the redirect target domain.
2. **n8n 2.50.0 fixes it.** Cross-domain HTTPS redirects now suspend and show the domain approval card; approve the target and the fetch continues (PR #44491, issue #44410).
3. **The pre-upgrade workaround is the final URL.** Resolve the redirect yourself with `curl -L` and give the agent the post-redirect address.
4. **Two blocks remain intentional.** Redirects down to plain HTTP and admin-blocked hosts are still rejected without a prompt — do not try to "fix" those.

Next step: check your n8n version today. If it is below 2.50.0 and you use Instance AI research, schedule the upgrade — then run the Step 4 verification with a redirecting page to confirm the second approval card appears.
