---
title: "Fix n8n Agent Chat \"reading 'digest'\" Error on Plain HTTP"
description: "n8n Agent chat Send does nothing on http://<ip>:5678 with a 'digest' TypeError? The page is not a secure context. Serve n8n over HTTPS."
date: 2026-12-02
category: automation
tags: ["n8n", "error-fix", "ai-agents", "self-hosting"]
draft: false
featured: false
image: "/og/fix-n8n-agent-chat-digest-secure-context.webp"
---

Your published n8n Agent will not chat: you type a prompt, click **Send**, and nothing happens — no reply, no error banner, no execution. The browser console holds the only clue, `TypeError: Cannot read properties of undefined (reading 'digest')`, and it points at your address bar, not your agent. By the end of this post you will know how to confirm the cause in ten seconds, prove it without changing your server, and fix it permanently with HTTPS.

Quick definitions: a **standalone Agent** is an agent you build and publish in n8n's Agents area and talk to in its chat panel — different from an AI Agent node inside a workflow. A **secure context** is the browser's term for a page it trusts with powerful APIs: pages served over HTTPS, plus `localhost`. That distinction is the whole bug.

## The symptom: Send does nothing, the console blames 'digest'

The reported case (n8n 2.41.3, self-hosted Docker on Ubuntu with Postgres) is a freshly published Agent whose chat ignores every prompt. The console shows two failed requests and one JavaScript error:

```
GET http://<ip>:5678/rest/projects/.../agents/v2/.../threads/... 404 (Not Found)
GET http://<ip>:5678/rest/projects/.../agents/v2/.../chat/.../messages 404 (Not Found)
TypeError: Cannot read properties of undefined (reading 'digest')
    at ... (AgentPreviewDock-...)
```

Notice the address: the editor is open at `http://<ip>:5678` — plain HTTP on a raw IP address. The rest of the editor mostly works from that address, which is why this failure looks agent-specific. It is not. The agent chat panel is simply the first part of the editor that needs a browser API your origin is not allowed to use.

## The root cause: crypto.subtle does not exist on plain-HTTP IP origins

The chat panel calls `crypto.subtle.digest` — part of the browser's Web Crypto API, used here to hash data before sending. Browsers expose `crypto.subtle` **only in secure contexts**: HTTPS pages and `localhost`. On any other `http://` origin — a LAN address, a public IP, an internal hostname — `crypto.subtle` is `undefined`, so reading `.digest` off it throws exactly the TypeError above, and the panel dies before your message is ever sent.

That also settles the 404s: do not start there. A brand-new chat thread can legitimately 404 while the UI probes for a thread that does not exist yet. The `digest` line is the decisive one — it fires client-side, before the message leaves the browser, and it fully explains a Send button that does nothing. If your page turns out to be a secure context already and chat still fails, the 404s become the lead; Step 3 covers that branch.

![Anatomy figure: the secure-context gate](/figures/fix-n8n-agent-chat-digest-secure-context-secure-gate.svg)

*Figure 1 — The secure-context gate as a machine: a chat message reaches the gate, but the digest press only turns for secure origins. On `http://<ip>:5678` the browser hides `crypto.subtle`, so the message stops before sending. Notice the lit orange stamp — an HTTPS origin (or `localhost`), where `window.isSecureContext` is `true`, is what lets the press turn. Readout: port 5678, HTTP IP `false`, HTTPS/localhost `true`.*

## Pick your fix

| Fix | What changes | Trade-off |
|---|---|---|
| **A. Serve n8n over HTTPS (preferred)** | The editor origin becomes a secure context; `crypto.subtle` exists and chat works for everyone | Needs a domain and a reverse proxy with TLS |
| **B. SSH tunnel to localhost (test only)** | Your browser sees `http://localhost:5678`, which counts as secure | Proves the diagnosis; fixes nothing for anyone else |

Fix B takes one minute and tells you whether Fix A is worth doing. Do B first, then A.

## Step 1 - Confirm the page is not a secure context

Open the n8n editor exactly the way you normally do — same `http://<ip>:5678` address — press F12 to open DevTools, go to the **Console** tab, and run:

```js
window.isSecureContext
```

If it returns `false`, you have this bug: the browser is withholding `crypto.subtle` from this origin, and no agent setting, republish, or restart will change that. If it returns `true`, skip to the 404 branch in Step 3.

Now prove it end to end. From your own computer, open an SSH tunnel to the server and browse through `localhost` instead:

```bash
ssh -L 5678:localhost:5678 <user>@<server>
```

Replace `<user>` and `<server>` with your SSH login and server address, keep that terminal open, and open `http://localhost:5678` in your browser. `localhost` counts as a secure context even over plain HTTP, so `window.isSecureContext` returns `true` there — and the same Agent chat that ignored you a minute ago should now accept and answer prompts. That contrast is the diagnosis confirmed.

## Step 2 - Put n8n behind HTTPS and tell it its public address

Give n8n a domain with TLS. Caddy is the shortest path because it obtains and renews Let's Encrypt certificates automatically; Traefik or nginx with certbot work the same way. A minimal Caddy setup, with `n8n.example.com` replaced by your domain:

```caddyfile
n8n.example.com {
    reverse_proxy localhost:5678 {
        header_up Host {host}
        header_up X-Forwarded-Proto https
        header_up X-Forwarded-Port 443
    }
}
```

The three `header_up` lines make sure n8n sees the public host and the HTTPS scheme, even though the hop between Caddy and the container is plain HTTP. Test the file with `caddy validate --config /etc/caddy/Caddyfile` before reloading Caddy. If you run nginx instead, the header set is longer — our [reverse-proxy guide](/blog/fix-n8n-webhook-localhost-reverse-proxy/) has the full block, including the WebSocket lines the editor needs.

Then tell n8n its public address. Add these to the n8n service in `docker-compose.yml`:

```yaml
services:
  n8n:
    image: docker.n8n.io/n8nio/n8n
    environment:
      - N8N_HOST=n8n.example.com
      - N8N_PROTOCOL=https
      - N8N_WEBHOOK_URL=https://n8n.example.com/
      - WEBHOOK_URL=https://n8n.example.com/
      - N8N_EDITOR_BASE_URL=https://n8n.example.com/
      - N8N_PROXY_HOPS=1
```

Here's what each key does:

- `N8N_HOST` and `N8N_PROTOCOL=https` — n8n's public host and scheme, so generated URLs match the address your browser actually uses.
- `N8N_WEBHOOK_URL` — the base for webhook and OAuth callback URLs. `WEBHOOK_URL` is its older name; setting both covers either version without checking which rename your release has.
- `N8N_EDITOR_BASE_URL` — the editor's public base URL, so editor links and routes stay on the HTTPS origin instead of falling back to the internal address.
- `N8N_PROXY_HOPS=1` — tells n8n exactly one proxy sits in front of it, so it trusts the `X-Forwarded-*` headers. Use `2` if another layer (for example Cloudflare) fronts your proxy.

Recreate the container — a plain restart does not apply new environment variables:

```bash
docker compose up -d
docker compose exec n8n env | grep -E "N8N_HOST|N8N_PROTOCOL|WEBHOOK_URL|EDITOR_BASE_URL|PROXY_HOPS"
```

You should see every variable above in the output. If one is missing, you edited the wrong compose file or the wrong service block — fix that before testing chat again.

## Step 3 - Verify the fix worked

Open `https://n8n.example.com`, run `window.isSecureContext` in the console once more, and confirm it now returns `true`. Then open your Agent, send the same prompt that failed before, and watch for three things: the message appears in the chat, the Agent replies, and the console shows no new `digest` error. All three together mean the panel can finally hash and send.

If `isSecureContext` is `true` and chat still does nothing, you have a different failure — now the 404s matter. Work through them in this order: republish the Agent and start a fresh chat (a thread created against an older revision can 404); confirm the Agent lives in a team project, since standalone Agents cannot be published from a Personal project; check **Settings → Agents** that the feature is enabled; and watch the server logs at the moment you click Send to see whether n8n itself or your proxy returns the 404 — a proxy that rewrites `/rest/` paths produces exactly this symptom.

> **Note:** honesty about the evidence — the reporter had not confirmed the fix when the thread was last updated (December 1, 2026). The diagnosis rests on the exact error text, the plain-HTTP IP origin in the report, and two independent replies converging on the secure-context cause. Step 1's `isSecureContext` check and localhost test are what turn that into certainty on your own instance, which is why they come before any server change.

## Prevent it next time

Never treat `http://<ip>:5678` as your editor address. It is fine for a first boot, but it silently withholds secure-context APIs, and agent chat is only the first feature to break loudly — others fail quietly or not at all. Make the HTTPS domain, the six environment variables above, and `N8N_PROXY_HOPS` part of your standard self-hosting template, and bookmark the domain so nobody drifts back to the IP address. Expect one fresh-domain side effect along the way: a brand-new subdomain's `/signin` page can be [flagged as phishing by Google Safe Browsing](/blog/fix-n8n-selfhosted-phishing-flag/) within hours — a documented false positive you clear with a Search Console review, not a rebuild.

When a button does nothing and the server logs stay silent, read the browser console before touching the workflow. A client-side TypeError like this one means the request never left the browser — and the fix lives in the origin, not the agent. For the wider family of quiet self-hosted failures, work through [the self-hosted n8n silent-failures checklist](/blog/n8n-self-hosted-silent-failures-checklist/) before rebuilding anything.

## Key Takeaways

1. **The `digest` error means your origin is not a secure context.** Browsers expose `crypto.subtle` only on HTTPS and `localhost`; on `http://<ip>:5678` it is `undefined`, so Agent chat dies before sending.
2. **Confirm in ten seconds.** `window.isSecureContext` returning `false` is the diagnosis; an SSH tunnel to `http://localhost:5678` proves it by making chat work.
3. **The fix is HTTPS plus six env vars.** A TLS reverse proxy, `N8N_PROTOCOL=https`, `N8N_HOST`, `N8N_WEBHOOK_URL`/`WEBHOOK_URL`, `N8N_EDITOR_BASE_URL`, and `N8N_PROXY_HOPS=1` — applied with a container recreate, not a restart.
4. **Chase the 404s only after the context is secure.** New-thread 404s can be normal probing; with `isSecureContext` true, republish, project, and proxy `/rest/` rewriting become the real suspects.

Next step: run `window.isSecureContext` on your editor tab right now. If it says `false`, tunnel in through `localhost` to watch chat revive, then schedule the HTTPS move.

*Sources: [community.n8n.io — N8n Agent chat dose not work](https://community.n8n.io/t/n8n-agent-chat-dose-not-work/331329).*
