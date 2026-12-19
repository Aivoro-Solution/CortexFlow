---
title: "Fix n8n Teams Agent Not Replying: threadId Exceeds VARCHAR(255)"
description: "Your n8n Teams agent gets the webhook (HTTP 200) but never replies. PostgreSQL is rejecting the threadId as too long for VARCHAR(255) — here is the fix."
date: 2026-12-18
category: automation
tags: ["n8n", "error-fix", "microsoft-teams", "ai-agents", "postgresql"]
draft: false
featured: false
image: "/og/fix-n8n-teams-agent-threadid-varchar-255.webp"
---

Your Microsoft Teams agent receives messages, the n8n webhook answers HTTP 200 — and then nothing. No reply, no execution error in the editor, no obvious failure anywhere a user would look. The failure is in PostgreSQL: n8n tries to store the Teams conversation ID in a column capped at 255 characters, and some Teams conversation IDs are longer than that. This was reported on December 18, 2026 in [GitHub issue #48176](https://github.com/n8n-io/n8n/issues/48176) (n8n 3.6.4, self-hosted Docker with PostgreSQL, Linear GHC-9995). By the end of this post you will know how to prove this is your failure, widen the column safely, and verify the agent answers again.

Quick definitions: an **agent channel** connects an n8n agent to an external chat surface — here, Microsoft Teams — so people can talk to the agent there. A **threadId** is the platform's identifier for one conversation thread; n8n stores it so replies go back to the right chat. **VARCHAR(255)** is a PostgreSQL text column type with a hard limit of 255 characters — PostgreSQL rejects longer values instead of truncating them.

## The symptom: webhook 200, agent silent

The failure shape is specific, and every part of it misleads:

1. You open a personal chat with your agent in Microsoft Teams and send a message.
2. The Teams webhook reaches n8n and returns **HTTP 200**, so Teams and the Azure Bot both look healthy.
3. The agent never replies. There is no failed execution to inspect, because the failure happens before the agent processes the message.

The evidence is in the logs. The n8n log shows the message arriving and the handler failing:

```
[TeamsAdapter] Teams webhook raw body
[AgentChatBridge] Error in handler
error: value too long for type character varying(255)
file: agent-chat-bridge.js
function: postErrorToThread
```

And the PostgreSQL log names the exact statement that was rejected:

```
ERROR:  value too long for type character varying(255)
STATEMENT:  INSERT INTO "public"."agent_chat_subscriptions"
("updatedAt", "createdAt", "agentId",
 "integrationType", "credentialId", "threadId")
VALUES (DEFAULT, DEFAULT, $1, $2, $3, $4)
ON CONFLICT DO NOTHING
RETURNING "updatedAt", "createdAt";
```

**The 200 is real, and it is also the trap.** The webhook layer accepted the message; the subscription write that lets the agent track and answer the thread is what failed. If your PostgreSQL log shows this INSERT, you have this bug — not a Teams, Azure Bot, or network problem. If no webhook arrives at all and the silence started a few days after activation, that points the other way, to [a Microsoft Teams Trigger stopping after a few days from silent Graph subscription expiry](/blog/fix-n8n-teams-trigger-silent-stop/).

## The root cause: a 255-character drawer for a longer ID

When an agent channel receives a message, n8n records a subscription row so it knows which threads the agent is part of. That row lives in the `agent_chat_subscriptions` table, whose primary key is four columns: `agentId` (36 characters), `integrationType` (64), `credentialId` (255), and `threadId` (255).

I verified this in n8n's source on December 18, 2026. The entity definition in `packages/cli/src/modules/agents/entities/agent-chat-subscription.entity.ts` declares `threadId` as `@PrimaryColumn({ type: 'varchar', length: 255 })` with the comment "Platform thread ID the agent is subscribed to", and the creating migration (`1784000000030-CreateAgentChatSubscriptions.ts`) builds it as `.varchar(255).primary`. In other words, the table stores the **raw platform thread ID**, and the slot for it is 255 characters wide.

That is fine for platforms with short thread IDs. Microsoft Teams personal-chat conversation IDs can run past 255 characters, and PostgreSQL enforces the limit strictly: the INSERT fails, the subscription is never written, and the agent has no thread to answer in. n8n's internal thread tables do not have this problem — they use generated IDs capped at 128 characters — because they never store the platform's own identifier. Only the subscriptions table does.

Two scope notes before the fix:

- **SQLite instances are unaffected.** SQLite does not enforce VARCHAR length limits, so the same setup on SQLite accepts the long ID. If you see this exact error, you are on PostgreSQL.
- **The fix needs database access**, so it applies to self-hosted PostgreSQL instances. On n8n Cloud you cannot change the schema; there, the fix has to arrive as an n8n migration (see "Prevent it next time").
- **The same Postgres length-enforcement class bites elsewhere.** A `value too long` insert during publishing is a different table and a different fix: [publishing silently failing when a trigger node ID exceeds 36 characters](/blog/fix-n8n-publish-silently-fails-long-trigger-node-id/). The rejected STATEMENT in your PostgreSQL log tells you which bug you have.

![Fig 1 — The thread gauge: a Teams conversation ID is a strip longer than the 255-character slot gauged into the threadId drawer of agent_chat_subscriptions, so PostgreSQL rejects the insert after the webhook already answered 200. Turning the orange widening screw to 512 lets the strip pass.](/figures/fix-n8n-teams-agent-threadid-varchar-255-thread-gauge.svg)

The figure is the whole bug in one machine. The spool feeds the Teams conversation ID as a long strip along the rail; the gauge holds the threadId slot at 255, so the strip jams and its tail buckles into the reject tray — those are the inserts PostgreSQL turned away. The ledger on the right has four drawers for the four primary-key columns (36, 64, 255, 255). The orange widening screw is the fix: open the slot to 512 and the strip passes into the drawer.

## Step 1 - Confirm the column and measure your thread ID

Do not alter a production table on a hunch. Confirm two things first: the column really is capped at 255, and your Teams conversation ID really is longer.

Connect to your n8n database and inspect the table:

```sql
SELECT column_name, data_type, character_maximum_length
FROM information_schema.columns
WHERE table_name = 'agent_chat_subscriptions'
ORDER BY ordinal_position;
```

You should see `threadId` with `character_maximum_length` **255**. If it already shows 512 or more, this article is not your failure — go back to the PostgreSQL log and read which statement actually failed.

Next, measure the ID that was rejected. Find the `[TeamsAdapter] Teams webhook raw body` entry in your n8n log for the failed message and copy the conversation ID from it. Then measure it:

```sql
SELECT length('paste-the-conversation-id-here');
```

If the result is greater than 255, the diagnosis is confirmed. Note the number — Step 3 uses it to pick the new column size. The reported case fits within 512, but measure yours rather than assuming.

## Step 2 - Back up the table

The change in Step 3 only widens a column, but it touches a table your agents depend on. Take a backup of just this table first:

```bash
docker exec <your-postgres-container> pg_dump -U <your-db-user> -t public.agent_chat_subscriptions <your-database> > agent_chat_subscriptions-backup.sql
```

Replace `<your-postgres-container>` with your PostgreSQL container name, `<your-db-user>` with the database user n8n connects as, and `<your-database>` with your n8n database name. If you run PostgreSQL outside Docker, run the same `pg_dump` command directly on the host. You should get a small SQL file; open it and confirm it contains a `CREATE TABLE` for `agent_chat_subscriptions` before continuing.

> **Warning:** Take this backup even though the change looks harmless. If anything about your instance differs from the reported case — a modified schema, a different table name in the error — the backup is what turns a bad afternoon into a restore command.

## Step 3 - Widen the threadId column to 512

Run the widening statement:

```sql
ALTER TABLE public.agent_chat_subscriptions
  ALTER COLUMN "threadId" TYPE character varying(512);
```

What this does, key by key:

- **`ALTER COLUMN "threadId" TYPE`** changes only this column's type. The quotes matter: the column name is camelCase, and PostgreSQL folds unquoted names to lowercase.
- **`character varying(512)`** doubles the cap. In PostgreSQL, increasing a VARCHAR limit is a metadata-only change — no table rewrite, existing rows untouched — but it does take a brief exclusive lock, so run it in a quiet moment rather than mid-conversation.
- **512** covers the reported Teams IDs with room to spare. If your Step 1 measurement came back above 512, use the next size above your measured length instead. Staying at or below 512 also keeps the four-column primary-key index comfortably within PostgreSQL's btree row-size limit for the ASCII IDs Teams issues.

No n8n restart is required for PostgreSQL to accept the wider values — the length check that rejected your insert lives in the database, not in n8n. If you run several n8n main instances against the same database, one ALTER covers all of them: the subscriptions table is shared by all mains by design.

## Step 4 - Verify the agent answers again

Send a fresh message to the agent in the same Teams personal chat that failed. Then run three checks:

1. **Reply check:** the agent answers in Teams. This is the user-visible proof; everything below explains it.
2. **Row check:** the subscription was written, with a thread ID longer than the old cap:

```sql
SELECT "integrationType", length("threadId") AS thread_id_chars
FROM public.agent_chat_subscriptions
WHERE "integrationType" = 'teams';
```

You should see a row with `thread_id_chars` **greater than 255** — the exact ID that used to be rejected. If the query returns no Teams row, the message did not reach the subscription write; check that the agent is published and the Teams channel is still connected.

3. **Log check:** the n8n log shows the new `[TeamsAdapter]` raw body entry with no `[AgentChatBridge] Error in handler` after it, and the PostgreSQL log has no new `value too long` error.

If the reply check passes but the row check shows a length of 255 or less, you fixed a different chat than the one that failed — repeat Step 4 in the original personal chat, since each conversation has its own ID.

## What will not help

- **Reinstalling the Teams app or regenerating the app package** — the conversation ID comes from Teams, not from the package. A reinstall produces the same too-long ID for the same chat.
- **Recreating the Azure Bot or the credential** — a new bot still receives Teams conversation IDs in the same format and length. You would rebuild the whole channel to hit the same 255 wall.
- **Restarting n8n** — the cap is in the database schema. A restart changes nothing about what PostgreSQL accepts.
- **Truncating the ID somewhere** — there is nowhere to truncate it. The threadId is the primary key n8n uses to route replies back to the thread; a shortened ID would point at a conversation that does not exist.
- **Waiting for a settings toggle** — the 255 is compiled into the entity and migration. There is no UI option for column width; only the ALTER above or an upstream migration changes it.

## Prevent it next time

- **Watch [issue #48176](https://github.com/n8n-io/n8n/issues/48176)** (Linear GHC-9995). The proper fix is an n8n migration that widens `threadId` in the entity and schema, and the reporter asked for the other agent tables that store platform IDs to be reviewed at the same time. As of December 18, 2026 the issue is open with no fixed release named.
- **When the fixed release ships, upgrade normally.** A migration that sets the column to its chosen width is harmless on an instance you already widened — setting a VARCHAR to the same or a larger size succeeds. Do not shrink the column back to 255 to "match" an old schema dump; that would re-break every long Teams thread you have stored since.
- **Treat "webhook 200, agent silent" as a database signature.** When a channel integration accepts messages but never answers, read the PostgreSQL log before touching Teams, Azure, or credentials. The rejected STATEMENT names the table, and the table names the fix.
- **If channel setup itself fails earlier** — at the credential-check step, before any message arrives — that is a different bug with a different fix; see [Fix n8n Teams Agent Channel 403: Credential Check Fails for Project Owners](/blog/fix-n8n-teams-agent-channel-credential-check-403/).

## Key Takeaways

1. **A Teams agent that receives webhooks (HTTP 200) but never replies can be failing in PostgreSQL**, not in Teams: the insert into `agent_chat_subscriptions` is rejected with `value too long for type character varying(255)` (GH #48176, GHC-9995).
2. **The root cause is a 255-character `threadId` column storing the raw platform ID** — verified in n8n's entity and migration — while Teams personal-chat conversation IDs can exceed 255 characters. SQLite instances are unaffected because SQLite ignores VARCHAR limits.
3. **The fix today is one ALTER**: back up the table, then `ALTER COLUMN "threadId" TYPE character varying(512)` — a metadata-only widening that needs no n8n restart and covers every main instance sharing the database.
4. **Verify with data, not hope**: a fresh Teams message gets a reply, the subscriptions table holds a Teams row with `length("threadId")` above 255, and neither log shows the error again.
5. **Reinstalls, new bots, and restarts cannot help** — the ID's length comes from Teams and the cap lives in your schema. Watch #48176 for the official migration, and keep your widened column when it arrives.

Next step: run the Step 1 `information_schema` query now. If `threadId` shows 255 and your measured conversation ID is longer, you are three commands — backup, ALTER, test message — from a Teams agent that answers again.
