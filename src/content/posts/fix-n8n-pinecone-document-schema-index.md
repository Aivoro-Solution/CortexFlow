---
title: "Fix n8n Pinecone Vector Store Failing on Document-Schema Indexes"
description: "n8n's Pinecone node fails on document-schema indexes with a documents API error. Upgrade to 2.47.6+ or use the verified HTTP and classic-index workarounds."
date: 2026-11-30
category: automation
tags: ["n8n", "error-fix", "pinecone", "rag", "ai-agent"]
draft: false
featured: false
image: "/og/fix-n8n-pinecone-document-schema-index.webp"
---

Your Pinecone index exists, your credential tests fine, and the records are in there — but the moment your AI Agent tries to retrieve from it, n8n throws an error about a "document schema" and the documents API. Older indexes in the same workflow keep working. The problem is not your data: Pinecone changed how new indexes must be read, and older n8n versions kept reading them the old way. By the end of this post you will know which n8n versions are affected, the one-line fix, and two verified workarounds if you cannot upgrade yet.

Quick definitions: **Pinecone** is a vector database — it stores embeddings (numeric representations of text) so an AI Agent can search documents by meaning instead of keywords. An **index** is one collection of those vectors. A **document schema** is Pinecone's newer index format where records are documents with named fields (for example a `text` field), read through a dedicated documents API instead of the classic vectors/records endpoints.

## The symptom: retrieval fails only on the new index

The reported case (n8n 2.43.5, n8n Cloud, October 22, 2026) is a Pinecone Vector Store node in **Retrieve Documents (As Vector Store for Chain/Tool)** mode connected to an AI Agent. Sending a chat message produces:

```
This index has a document schema, so reads must go through the documents API. Use POST /namespaces/{namespace}/documents/search, /fetch or /list with the X-Pinecone-API-Version header set to 2026-07 or later. The vectors and records read endpoints do not support document schemas.
```

Two details identify this exact bug. First, the error names the documents API and the `2026-07` header — that wording comes from Pinecone rejecting the request, not from n8n. Second, older indexes without a document schema still work in the same workflow, because the classic read endpoints remain valid for them. If instead you see an authentication error, a dimension mismatch, or an empty result set, you have a different problem.

## The root cause: the node called read endpoints Pinecone now blocks

The n8n team confirmed the diagnosis in the same thread (internal ticket `AI-2842`): the Pinecone Vector Store node still called the classic vectors/records read endpoints, and Pinecone hard-blocks those endpoints for any index created with a document schema. So the failure is deterministic — every retrieval against a document-schema index fails, regardless of your prompt, embeddings model, or namespace — while inserts and classic indexes are unaffected.

## Pick your fix

| Fix | What changes | Trade-off |
|---|---|---|
| **A. Upgrade n8n (preferred)** | The node searches document-schema indexes through the documents API | Requires an n8n upgrade |
| **B. HTTP Request tool (workaround)** | The agent calls `documents/search` directly, bypassing the Vector Store node | You own the request body and response mapping |
| **C. Classic index (workaround)** | Create a classic index pinned to API version `2026-04` and re-ingest | Duplicates storage; abandons the document schema |

## Before you start

You need a Pinecone index created with a document schema and the Pinecone Vector Store node failing as above. Check your n8n version in **Settings → About** in the editor, or from the container:

```bash
docker exec <your-n8n-container> n8n --version
```

Replace `<your-n8n-container>` with your container name. If you are already on a fixed version (below) and still see this error, skip to Step 4 — something else is wrong.

## Step 1 - Confirm you are hitting this bug

Run the retrieval with the document-schema index selected and read the error text. If it contains "This index has a document schema" and asks for the `X-Pinecone-API-Version` header set to `2026-07` or later, you have this bug. As a cross-check, point the same node at a classic index: retrieval should succeed there. That contrast — new index blocked, old index fine — is the signature.

## Step 2 - Upgrade to a fixed n8n version

The fix (PR #43451, backported as #43650 and #43649) makes the Pinecone Vector Store node search document-schema indexes through the documents API. It shipped in **n8n 2.47.6** and **n8n 2.48.3** on November 13, 2026. Upgrade to either version or later. For Docker Compose installs:

```bash
docker compose pull n8n
docker compose up -d n8n
```

On n8n Cloud, switch the workspace to a version at or above those releases in your workspace settings. No workflow changes are needed: the same node, credential, index, and embeddings configuration start working because the node now sends the read to the correct API.

## Step 3 - Workarounds if you cannot upgrade yet

Both workarounds below were verified in the original community thread on n8n 2.43.x.

**Workaround B: call the documents API from an HTTP Request tool.** Remove the Vector Store Question Answer Tool branch — it requires a Vector Store node, which is exactly what is broken. Instead, connect an HTTP Request node directly to the AI Agent's **Tools** input, name it something like `search_knowledge_base`, and describe when the agent should invoke it. Configure the node as:

- Method: `POST`
- URL: `https://<INDEX_HOST>/namespaces/<NAMESPACE>/documents/search` — replace `<INDEX_HOST>` with your index host and `<NAMESPACE>` with the namespace holding your documents
- Authentication: Header Auth credential with `Api-Key: <your Pinecone API key>`
- Additional header: `X-Pinecone-API-Version: 2026-07` — mandatory; without it Pinecone returns the same rejection
- Body: JSON, set to Expression, with this value:

```
{{ {
  score_by: [{
    type: 'embed',
    field: 'text',
    query: $fromAI('query', 'Question to search in the knowledge base', 'string')
  }],
  top_k: 5,
  include_fields: ['text']
} }}
```

Here is what each part does. `score_by` with `type: 'embed'` tells Pinecone to embed the question itself and score it against the `text` field, so you need no separate Embeddings node for this request. `$fromAI('query', ...)` declares the tool input the agent fills in. `include_fields: ['text']` is the part people forget: without it, search returns only IDs and scores, and the agent receives no content to answer from. `filter` is a separate field for restricting which documents are searched — the question does not go there. If your document text lives in a field with a different name, replace both `text` occurrences with that field name.

**Workaround C: create a classic index and re-ingest.** Pinning the older API version at creation time makes Pinecone create a classic vector index, which the node reads without trouble:

```bash
curl -s "https://api.pinecone.io/indexes" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  -H "Api-Key: YOUR_API_KEY" \
  -H "X-Pinecone-Api-Version: 2026-04" \
  -d '{
    "name": "my-classic-index",
    "dimension": 1024,
    "metric": "cosine",
    "spec": {
      "serverless": {
        "cloud": "aws",
        "region": "us-east-1"
      }
    }
  }'
```

Replace `YOUR_API_KEY` with your Pinecone API key. The `dimension` must match your embedding model: `1024` matches OpenAI `text-embedding-3-small` with its Dimensions option set to 1024; leave that option unset and the model outputs 1536, so use `1536` instead. Then ingest with the normal Pinecone Vector Store node in **Insert Documents** mode (with the same embeddings model attached), and point the agent's retrieval node at the new index. One caution on that re-ingest: if Clear Namespace is on and the corpus exceeds one embedding batch, a separate bug can leave [only the last batch stored after a clear-on insert](/blog/fix-n8n-vector-store-clear-keeps-only-last-batch/) — verify the record count in Step 4 rather than trusting the node's inserted count. The n8n team suggested a variant for larger corpora: keep the document-schema index as the write target and mirror vectors into a second classic index with the same dimension and metric, so retrieval wiring stays unchanged at the cost of storing vectors twice.

## Step 4 - Verify the fix worked

Ask the agent a question that only your stored documents can answer. After the upgrade, the Pinecone node should return matches with no documents API error. With Workaround B, check the tool response in the execution view: it must include the `text` field of the matched documents, not just IDs and scores — if `text` is missing, `include_fields` is wrong. With Workaround C, confirm the record count in the Pinecone console went up after ingest, then run the same question against the classic index.

## Prevent it next time

Keep n8n current when a provider ships a new API generation — this failure came from Pinecone's `2026-07` documents API arriving before the node spoke it. When you create a new Pinecone index, note whether it uses a document schema and which API version created it; that one fact predicts which read endpoints are legal. And if retrieval breaks after creating a fresh index while old indexes still work, read the error text before touching credentials: Pinecone's rejection message names the correct endpoint and header, which points straight at an API-generation mismatch. Retrieval can also fail silently instead of loudly — the [Weaviate Vector Store ignoring a max vector distance of 0](/blog/fix-n8n-weaviate-max-vector-distance-zero/) returns distant chunks with no error at all, which is worth a boundary-value check after any upgrade.

## Key Takeaways

1. **The error is an API-generation mismatch.** The node read document-schema indexes through classic vectors/records endpoints, which Pinecone hard-blocks for those indexes (ticket `AI-2842`).
2. **n8n 2.47.6 and 2.48.3 fix it.** The node now searches document-schema indexes through the documents API (PR #43451); no workflow changes needed.
3. **The HTTP workaround needs three things:** `POST /namespaces/<NAMESPACE>/documents/search`, the `X-Pinecone-API-Version: 2026-07` header, and `include_fields` naming your text field.
4. **A classic index dodges the bug entirely.** Create it with `X-Pinecone-Api-Version: 2026-04` pinned, match the dimension to your embeddings model, and re-ingest.

Next step: check your n8n version today. If it is below 2.47.6 / 2.48.3 and you use Pinecone retrieval, schedule the upgrade — then run the Step 4 question against a document-schema index to confirm retrieval returns content. Once retrieval is healthy again, the [RAG Chatbot — Google Drive + Gemini + Pinecone](/templates/rag-chatbot-drive-gemini-pinecone/) template shows the full loop: Drive files auto-ingest into Pinecone and Gemini answers with citations.

*Sources: [n8n community thread — Pinecone Vector Store node fails on indexes with the new document schema](https://community.n8n.io/t/pinecone-vector-store-node-fails-on-indexes-with-the-new-document-schema/323826); [PR #43650 — search document-schema indexes through the documents API](https://github.com/n8n-io/n8n/pull/43650).*
