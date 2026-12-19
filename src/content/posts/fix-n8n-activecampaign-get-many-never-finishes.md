---
title: "Fix n8n ActiveCampaign Get Many Never Finishing with Return All and Simplify Off"
description: "ActiveCampaign Get Many with Return All on and Simplify off loops forever in n8n, re-requesting offset 0. Turn Simplify on — or paginate manually."
date: 2026-12-11
category: automation
tags: ["n8n", "error-fix", "activecampaign", "pagination"]
draft: false
featured: false
image: "/og/fix-n8n-activecampaign-get-many-never-finishes.webp"
---

You set the ActiveCampaign node to Contact > Get Many, turn Return All on, turn Simplify off so you can see the raw API response — and the execution never finishes. The node sits there requesting the first page over and over until you stop it or the execution times out. By the end of this post you will know exactly why the loop never advances, and the one toggle that fixes it in ten seconds.

Quick definitions: **Return All** tells an n8n node to fetch every page of results instead of stopping after one page. **Simplify** flattens each record into a plain set of fields; with it off, you get the raw API response, including the `meta` object that carries the total count. **Pagination** is how an API hands you a long list in chunks — here, 100 contacts per page, with an `offset` parameter that says where the next page starts.

## The symptom: the same first page, forever

The failure shape is exact, and it was reported the same day this post was written — [GitHub issue #47173](https://github.com/n8n-io/n8n/issues/47173), opened December 11, 2026, reproduced on current master and n8n 3.5.6:

1. Add an ActiveCampaign node: Contact > Get Many, on an account with at least one contact.
2. Turn **Return All** on, turn **Simplify** off.
3. Execute the node. It never returns.
4. The node requests the first page (`offset=0`) again and again until the execution is stopped or times out.

With Simplify on, the same node works fine. With Return All off, it also works — it returns one raw response item (the first page) and stops. Only the combination of Return All on plus Simplify off loops forever. The issue is open, tracked internally as Linear GHC-9936, with no fixed release named — so the fixes below are workarounds, not a version upgrade.

## The root cause: the offset never moves because nothing is ever counted

The bug lives in one helper, `activeCampaignApiRequestAllItems` in `packages/nodes-base/nodes/ActiveCampaign/GenericFunctions.ts`. I read the current master source to verify the reporter's analysis, and the loop is exactly as described:

```ts
query.limit = 100;
query.offset = 0;

const returnData: IDataObject[] = [];
let itemsReceived = 0;

do {
    responseData = await activeCampaignApiRequest.call(this, method, endpoint, body, query);

    if (dataKey === undefined) {
        returnData.push.apply(returnData, responseData as IDataObject[]);
        if (returnData !== undefined) {
            itemsReceived += returnData.length;
        }
    } else {
        returnData.push.apply(returnData, responseData[dataKey] as IDataObject[]);
        if (responseData[dataKey] !== undefined) {
            itemsReceived += responseData[dataKey].length;
        }
    }

    query.offset = itemsReceived;
} while (responseData.meta?.total !== undefined && responseData.meta.total > itemsReceived);
```

Two details combine into the infinite loop. First, the node only sets `dataKey` when Simplify is on — in `ActiveCampaign.node.ts`, the Contact Get All branch does `if (simple) { dataKey = 'contacts'; }`, and `simple` defaults to true. Turn Simplify off and `dataKey` stays `undefined`. Second, the helper calls the single-request function *without forwarding* `dataKey`, so it always receives the full response object — `{ meta: { total: '3' }, contacts: [...] }` — and then tries to push that whole object onto the results array with `returnData.push.apply(returnData, responseData)`.

Here is the part that makes the bug silent instead of loud: `push.apply` with a plain object does not throw. A plain object has no `length`, so it is read as an empty argument list and nothing is appended. The reporter proved it with a one-liner:

```js
const returnData = [];
returnData.push.apply(returnData, { meta: { total: '3' }, contacts: [{ id: 1 }] });
returnData.length; // 0, no exception
```

So `returnData.length` stays 0, `itemsReceived` stays 0, `query.offset = itemsReceived` sets the offset back to 0, and the loop condition `meta.total > 0` stays true for any non-empty result set. The node re-requests offset 0 forever, politely, with no error and no progress. A team member initially suspected the `push.apply` call would throw — the reporter confirmed it loops, it does not throw — and the team confirmed the pagination defect: raw-response mode has no defined way to return or advance pages.

The same Simplify-gated `dataKey` pattern is used across the node's other Get Many operations (account, list, tag, deal, connection, ecommerce orders and customers), so expect the same loop there if you combine Return All with Simplify off.

![The offset drum: the feed gate presses the first page along the rail, the return rail carries it back to the tray, and the offset counter never moves past 0](/figures/fix-n8n-activecampaign-get-many-never-finishes-offset-drum.svg)

*Fig 1 — The offset drum. Notice the counter pointer stuck on the zero detent while the same page sits on both rails: the helper counts zero records per page, so the offset resets to 0 and the first page is requested again, forever.*

## Step 1 - Stop the stuck execution

Before changing anything, stop the runaway execution. In the n8n editor, open **Executions**, find the running execution, and stop it. If the execution will not stop cleanly, restart the n8n container — a restart also protects you from a second copy of the loop if the workflow is active on a schedule. If you use queue mode, check the worker too: the loop runs wherever the execution runs.

If executions keep hitting the global timeout instead of stopping promptly, check `EXECUTIONS_TIMEOUT` — it caps how long a single execution may run, but it is a backstop, not a fix. The loop itself is the problem, and Step 2 removes it.

## Step 2 - Turn Simplify back on

This is the fix for almost everyone. Open the ActiveCampaign node, set **Simplify** to on (it is the default), keep **Return All** on, and execute again:

- With Simplify on, the node sets `dataKey = 'contacts'`, so the helper accumulates `responseData['contacts']` — a real array — on each page.
- `itemsReceived` grows by the page size, `query.offset` advances to 100, then 200, and the loop ends as soon as `itemsReceived` reaches `meta.total`.
- The node returns one simplified item per contact, and the execution finishes.

The trade-off is real: simplified items drop the raw `meta` object and any fields the simplifier does not map. If you need the raw response — the full `meta` block, unmapped fields, or the exact API shape for debugging — do not use this fix. Use Step 3 or Step 4 instead, where you keep the raw response and paginate yourself.

## Step 3 - If you need the raw response: Return All off, paginate by hand

Keep Simplify off, but turn **Return All off** and set a **Limit** of 100. The node now returns a single item: the raw first page, `meta` included. Then loop over the pages yourself with a Loop node (or Split In Batches) and an expression for the offset:

1. ActiveCampaign node: Contact > Get Many, Return All **off**, Simplify **off**, Limit **100**. This returns page 1 as one raw item.
2. Read the total from the first page: `{{ $json.meta.total }}`. ActiveCampaign returns it as a string (`'3'` in the reporter's fixture), so convert it before comparing: `{{ Number($json.meta.total) }}`.
3. Loop while your running offset is below the total, requesting the next page with `offset` set to the current count. Each pass adds the page's `contacts.length` to the running offset.
4. Stop the loop when the offset reaches the total. The loop terminates because *you* advance the counter — the exact step the node's helper fails to do.

This is more workflow to maintain than Step 2, but it is the only way to get every raw page through the node itself while the bug is open. The pattern is worth keeping in your toolkit beyond ActiveCampaign: a manual loop is also the workaround when [HTTP Request pagination crashes with ERR_INVALID_ARG_TYPE on 204 empty responses](/blog/fix-n8n-http-request-pagination-204-empty-response/).

## Step 4 - Or skip the node: paginate with an HTTP Request node

If the manual loop feels fragile, bypass the node entirely and call the ActiveCampaign v3 API directly. The API itself is fine — the bug is only in n8n's pagination helper:

```bash
curl -s "https://<your-account>.api-us1.com/api/3/contacts?limit=100&offset=0" \
  -H "Api-Token: <your-api-token>"
```

In n8n, use an HTTP Request node with the same URL, header `Api-Token: <your-api-token>`, and an `offset` query parameter driven by an expression (`{{ $json.offset }}`). Advance the offset by the number of contacts returned on each page and stop when it reaches `meta.total`. You get the raw response on every page, full control over the loop, and no dependence on the node's helper — at the cost of managing the credential header yourself. Do not put the API token in the URL; the `Api-Token` header is the documented authentication method, and tokens in URLs end up in logs.

## Step 5 - Verify the fix worked

Run the workflow with Simplify on (Step 2) or your manual loop (Steps 3–4) and check three things:

1. **The execution finishes.** No more "running" executions that need stopping.
2. **The item count matches the total.** Compare the number of contacts returned against `meta.total` from the raw first page. A 3-contact account should return exactly 3 items, not 100 copies of page one and not zero.
3. **The contacts are the right ones.** Spot-check that the returned IDs are distinct and in order — if your manual loop accidentally re-requested offset 0, you would see the same IDs repeated.

If the count is short, your manual loop is stopping early — check the string-to-number conversion on `meta.total`. A loop that ends early while reporting success is its own known trap — see the [SplitInBatches loop ending early with items missing](/blog/fix-n8n-splitinbatches-loop-ends-early/) if the count stays short after the conversion check. If the execution still never finishes, confirm Simplify is actually on in the node you executed: the toggle lives on the node itself, and a copied node can carry the old setting.

## What this does not fix

Turning Simplify on does not fix the node — it routes around the broken code path. The upstream fix, agreed in the issue, is to make raw-response mode treat each response as one result and advance using the response's pagination metadata, while keeping the array-accumulation path when `dataKey` is set. Until that lands in a release, every Get Many operation in the ActiveCampaign node with Return All on and Simplify off will loop.

There is also a timing caveat worth knowing: the loop is not slow, it is endless. A small account loops just as forever as a large one, because the offset never moves regardless of `meta.total`. The only variable is how fast your instance re-requests page one — which is why stopping the execution promptly matters more than waiting to see if it "eventually" finishes. It will not. If an execution hangs instead of looping, the shape is different — [Merge nodes deadlocking inside a loop](/blog/fix-n8n-merge-nodes-deadlock-in-loop/) stops with 'Success' rather than re-requesting forever.

## Key Takeaways

1. **Return All + Simplify off is the trigger** — the ActiveCampaign node loops forever requesting `offset=0` because, with no `dataKey`, `push.apply` appends nothing and the received count stays at zero.
2. **Turn Simplify on for the ten-second fix** — the node then sets `dataKey = 'contacts'`, the offset advances 100 at a time, and the loop ends at `meta.total`.
3. **Need raw responses? Paginate yourself** — Return All off plus a manual offset loop, or an HTTP Request node against the v3 API with the `Api-Token` header.
4. **Stop the stuck execution first** — the loop never self-terminates, so a running execution needs stopping or a container restart.

Next: if any of your ActiveCampaign workflows use Get Many with Return All, check the Simplify toggle today — the loop only bites when it is off, and the accounts that hit it are the ones that turned it off deliberately to see the raw response. Watch [GitHub issue #47173](https://github.com/n8n-io/n8n/issues/47173) (Linear GHC-9936) for the upstream fix; when it lands, raw-response pagination will work and the manual loop becomes optional.

## FAQ

### Does this affect all ActiveCampaign Get Many operations, or only contacts?

Only contacts were reproduced, but the same Simplify-gated `dataKey` pattern is used across the node's other Get Many operations — accounts, lists, tags, deals, connections, ecommerce orders and customers. Treat any of them as affected until the upstream fix lands.

### Why does the execution not error out?

Because nothing throws. `push.apply` with a plain object silently appends nothing, the loop condition stays true, and each request succeeds — the API happily returns page one again. There is no error to surface, which is why the symptom is "never finishes" rather than a failure message.

### Will upgrading n8n fix it?

Not yet. The issue is open as of December 11, 2026, with no fixed release named. Upgrading is still good hygiene, but the workaround — Simplify on, or manual pagination — is the fix until the upstream change ships.

### Is the ActiveCampaign API itself broken?

No. The v3 API returns correct paged responses with `meta.total`; the bug is entirely in n8n's `activeCampaignApiRequestAllItems` helper, which never advances the offset in raw-response mode. Direct API calls with `limit` and `offset` work fine.
