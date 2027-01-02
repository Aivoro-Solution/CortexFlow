---
title: "Fix n8n WhatsApp India Messages Stopped: INR Billing"
description: "WhatsApp sends from Indian businesses stopped Jan 1 if billing is not INR. Check currency in one HTTP Request node and migrate to restore delivery."
date: 2027-01-02
category: automation
tags: ["n8n", "error-fix", "whatsapp", "india", "billing"]
draft: false
featured: false
image: "/og/fix-n8n-whatsapp-india-inr-billing-messages-stopped.webp"
---

Check your WhatsApp account's billing currency first: from January 1, 2027, Meta does not deliver messages from WhatsApp accounts that are not billed in rupees when the business has India as its Sold-To country and pays Meta directly. If your n8n WhatsApp sends worked in December and stopped on New Year's Day with no workflow change, this is the first suspect — and one HTTP Request node confirms it in under a minute.

Quick definitions: the **WhatsApp Business Account (WABA)** is the Meta account that owns your phone numbers, templates and billing. **Sold-To country** is the country Meta has on file for the business in its Billing Hub. **Coexistence** means the same number also runs on the WhatsApp Business app. This warning was flagged for n8n users on [community.n8n.io](https://community.n8n.io/t/whatsapp-cloud-api-from-india-check-your-billing-currency-before-31-december/341416) on December 28, 2026 — the same dated-shutdown pattern as [the Google Custom Search API discontinuation](/blog/fix-n8n-google-custom-search-api-discontinued/).

## Why did my WhatsApp messages stop on January 1?

Because the rule is about billing, not your workflow: Indian businesses that pay Meta directly must be billed in INR from January 1, 2027, and accounts billed in another currency simply stop delivering. Nothing in n8n changed, which is why the failure looks random — the same send node, the same template, the same credential that worked on December 31.

Two scope checks before you panic. If a provider (a BSP) bills you for messages instead of Meta billing you directly, ask that provider — the obligation sits with whoever pays Meta. And if your Sold-To country is not India, this rule does not apply to you at all.

![Fig 1 — The billing gate: a message envelope sits under a closed stamp gate — the January 1, 2027 INR rule — while the lit orange replacement account card waits in its slot. Notice the dial: it is the currency check you run before migrating.](/figures/fix-n8n-whatsapp-india-inr-billing-messages-stopped-billing-gate.svg)

## How do I check my account's billing currency?

Run one HTTP Request node against the Graph API using the WhatsApp credential you already have: a GET on your business account asking for `name,currency,country`. The `currency` field in the response is the whole diagnosis — `INR` means you are fine, anything else means you must migrate.

Set the node up like this:

- **Method:** GET
- **URL:** `https://graph.facebook.com/v27.0/YOUR_WHATSAPP_BUSINESS_ACCOUNT_ID?fields=name,currency,country`
- **Authentication:** Predefined Credential Type, then **WhatsApp API** — the same credential your WhatsApp Business Cloud node uses.

The account ID is the "Business Account ID" stored in that credential. Run the check once for **each** account you look after — agencies running client accounts are exactly the people who fix one account and leave three broken. If the response looks odd, share it in the community thread above **without the token**.

> **Warning:** never paste your access token into a forum post, screenshot or exported workflow to ask for help with this. The currency response is safe to share; the token is not.

## How do I migrate to an INR account step by step?

Use Meta's own billing-currency migration: it creates a new INR account, copies your templates across and moves the billing. The one step people miss is adding a card to the new account **before** the final step — without it, the migration will not finish. Meta's walkthrough is at [Change billing currency](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/change-billing-currency).

1. **Run the currency check** above and note the current account ID and currency.
2. **Start Meta's migration** from the Billing Hub for that account, following the linked guide.
3. **Add a payment card to the new INR account** when prompted — before the last step, not after.
4. **Finish the migration**, then re-run the currency check against the new account ID. You should see `"currency": "INR"`.
5. **Update the Business Account ID in your n8n WhatsApp credential** to the new account. Skip this and the node's template list keeps loading from the old account, even though sends may appear to work.

One hard exception: numbers that also run on the WhatsApp Business app (coexistence) cannot use this migration. If that is your setup, go to your provider or Meta support instead of forcing the flow.

## What changes in my workflows after migrating?

Less than you fear: phone number IDs stay the same, so your send nodes keep working untouched, and templates are sent by name and language, so template steps survive too. The two things that do change are the account ID (update the credential, step 5 above) and template IDs — if anything in your workflows, Data Tables or spreadsheets stores a template ID, update it.

| Thing | After migration |
|---|---|
| Phone number IDs | Unchanged — send nodes keep working |
| Template name + language sends | Unchanged |
| Template IDs | Change — update anything storing one |
| Business Account ID | Changes — update the n8n credential |
| Coexistence numbers | Cannot migrate this way — provider/Meta support |

If your WhatsApp setup is still being built rather than repaired, our [WhatsApp Business Chatbot template](/templates/whatsapp-business-chatbot/) wires the trigger, agent and send path end to end — and if production webhooks are your actual problem, [the WhatsApp trigger production webhook fix](/blog/fix-n8n-whatsapp-trigger-production-webhook/) covers that separate failure.

## How do I verify delivery is restored?

Send one real template message to your own number from the repaired workflow and confirm it arrives, then re-run the currency check to confirm `INR` on the account the credential now points at. Both checks matter: delivery proves the path works today, and the currency field proves it stays working.

Then press **Publish** on any workflow you edited — in n8n 2 and 3, the published version is what runs in production, not your latest draft edits. A fix sitting in draft is the classic reason a repaired workflow still fails at 2 a.m.

## How do I prevent the next dated shutdown?

Keep a calendar of provider deadlines and check billing fields before they bite: this rule, the [OpenAI model retirements in January and February 2027](/blog/fix-n8n-openai-models-retire-jan-feb-2027/) and the Custom Search shutdown all landed within weeks of each other. A monthly five-minute pass over account currency, model IDs and API versions in your exported workflows catches most of them while they are still cheap.

One honest limit: this guide follows the community report and Meta's migration documentation as of January 2, 2027. It cannot tell you whether Meta has already queued, dropped or billed messages sent during the gap — only your account's message history in Meta's dashboard can answer that.

## FAQ

### Does this affect me if a provider bills me for messages?

Probably not directly: the rule applies when the business pays Meta directly with India as Sold-To country. If a BSP or provider bills you, ask them to confirm their account is INR-billed — your sends ride on their account, so their currency is what matters.

### My currency already says INR but messages still fail. Now what?

Then this rule is not your failure. Check the usual suspects in order: production webhook registration, template approval status, and whether the workflow version you fixed is actually published. The WhatsApp trigger fix linked above covers the webhook half of that list.

### Will migrating break my existing templates?

Templates are copied to the new account and sends address them by name and language, so template steps keep working. Only stored template IDs change — search your workflows and Data Tables for any ID you saved and replace it after migrating.

## Key Takeaways

1. **From January 1, 2027, Indian businesses paying Meta directly must be billed in INR** — non-INR accounts stop delivering with no workflow change on your side.
2. **One HTTP Request node diagnoses it:** GET your WABA with `fields=name,currency,country` using your existing WhatsApp credential.
3. **Meta's migration creates the INR account and copies templates** — add a card to the new account before the final step or it will not finish.
4. **After migrating, update the Business Account ID in the n8n credential** and any stored template IDs; phone number IDs and name-based template sends are untouched.
5. **Coexistence numbers cannot use this migration** — route those through your provider or Meta support.

Next step: run the currency check on every WhatsApp account you manage today, before the next scheduled send fails silently.
