# CortexFlow SEO Playbook

Compiled 2026-12-19 from current Google guidance and practitioner research (sources at end). This is the standing SEO reference for every article. The style guide carries the short version; this file carries the why and the numbers. Baseline when written: 28d 6 clicks / 2,531 impressions / avg position 43.1 / 219 indexed (GSC, 2026-12-19).

## The one-sentence strategy

Win specific questions people actually type — exact errors, "X vs Y", "how much does X cost", "how do I…" — with pages that answer in the first two sentences, prove it with specifics nobody else has, and sit inside a dense web of internal links. Broad head terms come later, earned by the cluster underneath them.

## 1. Demand first: write what is searched

- One page = one primary query (plus 3–6 close variants). If you cannot name the query in the searcher's own words, the topic is not ready.
- Demand evidence, strongest first: (a) our own GSC impressions for the query; (b) Google Trends rising/breakout signal; (c) the question asked repeatedly in forums/Reddit/GitHub issues; (d) autocomplete / People Also Ask phrasing. A topic with none of these is a guess — skip it.
- Long-tail beats head terms for a site at our authority: 4+ word queries, exact error strings, "X vs Y for Z", "best X for Y". Tools under-report long-tail volume; repeated forum questions are proof enough.
- SERP check before writing: if page 1 is all major publishers with strong pages, pick a narrower angle. If it is forum threads, outdated posts, or pages answering a different intent — that is our opening. Match the winning format (guide, comparison table, fix steps) or beat it.
- Intent decides format: "how/what/why" → explainer or how-to; "vs/best/alternatives" → comparison with a table; "error/can't/failed" → fix guide with the exact error string in title and first paragraph.

## 2. Answer first, then prove (the structure that ranks and gets cited)

- First 1–2 sentences: the direct answer, no throat-clearing. First 60–100 words carry the whole thesis — this is what featured snippets and AI Overviews lift.
- H2s phrased as the reader's sub-questions (query fan-out: price? fit? limits? migration?). Each section opens with a 40–60 word self-contained answer, then detail.
- Specific beats generic: exact versions, prices with dates, error codes, config keys, measured numbers. Every claim we did not produce links to its source.
- Information gain: each article must add something the top results lack — a tested fix, a computed table, a worked example, a template. A rewrite of existing pages does not rank in 2026.
- Length follows coverage, not a target: error-fix 800–1,500 words, comparisons 1,500–2,500, trend analysis 800–1,200. Stop when the question is fully answered.
- Tables for comparisons and pricing (real `<table>`, one sentence above saying what it compares). Lists for steps. Short paragraphs.

## 3. Titles and descriptions (CTR is earned here)

- Title ≤60 characters, primary query first 30 characters, one specific hook (number, year, price, exact error phrase). Title and H1 say the same thing. (Standing rule since 2026-12-19.)
- Meta description 120–160 characters: direct answer + one specific reason to pick us + soft action. Unique per page. Put the point in the first 120 chars (mobile cut).
- Google rewrites ~60% of descriptions and most titles over 70 chars — short, query-matching titles survive best.
- CTR test loop: pages with ≥200 impressions and CTR below position norms get title/description rewrites first; measure 28 days before/after, one change at a time.

## 4. Internal linking: the cheapest authority we control

- Every new post ships with ≥3 contextual internal outlinks (related posts, one template/tool/compare page where genuinely relevant) — in body copy, descriptive anchors, at least one in the first third.
- Every new post also gets 1–2 inbound links added the same day from older related posts. No new orphans.
- Cluster shape: cornerstone pages (comparisons, cost estimator, templates hub) receive links from every relevant cluster post; cornerstones link down to their cluster. Money pages (comparisons, tools) are link targets, not sources only.
- Audit monthly: pages with <3 inbound in-body links get links from related posts; zero-outlink pages get fixed. (2026-12-19 audit: 169/294 posts had 0 inbound post-links, 63 had 0 outlinks — the publish-time rule above stops this growing; backfill runs in passes, error-fix first.)

## 5. E-E-A-T and trust signals

- Show experience: first-hand tests, real error reproductions, screenshots/figures of the actual mechanism, "we tested" only when true.
- Author identity visible (About page, author byline), contact reachable, sources cited with dates. Trust is the E-E-A-T factor Google weights most.
- AI-assisted drafting is fine; claims must be fact-checked before publish — including titles, descriptions, schema and alt text (Google's Oct 2026 guidance names exactly these).
- Never fake freshness: `updated` dates change only on substantive edits (new facts, sections, corrections).

## 6. AI Overviews / AI Mode (where ~35% of informational searches now land)

- No special markup needed: indexed + snippet-eligible + crawlable text is the bar. Core ranking still decides who gets cited.
- Write liftable chunks: question H2 → 40–60 word answer → evidence. Numbers with named sources and dates cross-check well.
- Cover the fan-out: the sub-questions behind the main query each get a heading and a first-sentence answer.
- Keep one strong page per question cluster — do not spin a page per wording variant.
- FAQ sections with `## FAQ` / `### question` format feed both FAQPage schema and AI answers; keep answers 40–60 words, self-contained.

## 6b. ChatGPT search and Gemini (AI answer engines)

Two different doors, both opened 2026-12-19:

- **ChatGPT search** answers from OpenAI's own index (crawler: `OAI-SearchBot`) plus partner search providers — Bing above all. Eligibility: OAI-SearchBot + ChatGPT-User allowed in robots.txt (explicit groups set), page indexed in Bing, content in static HTML (AI crawlers do not run JavaScript — Astro static output qualifies). Discovery speed: IndexNow ping on every publish (`tools/indexnow-ping.py`, wired into all publish crons) + sitemap in Bing Webmaster Tools.
- **Gemini (app) and Google AI Mode/Overviews** ground answers in the Google Search index. Gemini app additionally requires `Google-Extended` NOT disallowed (explicit Allow set); AI Mode/Overviews require indexed + snippet-eligible (no `nosnippet`). Ranking in Google is the floor; citation goes to pages with specific, cross-checkable claims.
- What gets cited in both: the section-2 structure (direct answer, question H2s, 40–60 word chunks), original data/computed tables, fair comparisons, named sources with dates, and a clear brand entity (Organization schema with sameAs to dev.to/Substack/GitHub; `llms.txt` at site root describing the site for AI readers).
- Measurement: GA4 source `chatgpt.com` (ChatGPT tags cited links `utm_source=chatgpt.com`); monthly spot-check of 10–15 money queries in ChatGPT and Gemini.
- Off-site corroboration matters more here than in classic SEO: AI engines cross-check claims against sources they already trust (forums, Reddit, established publications). Our dev.to/Substack cross-posts and honest forum presence feed this; never fake it (Google spam policy covers AI-answer manipulation since May 2026).

## 7. Technical baseline (already in place — keep it that way)

- Static Astro build, sitemap with real lastmod, canonical on every page, FAQPage + BreadcrumbList schema (since 2026-12-19), Article schema with author.
- Images: descriptive alt text on every image (says what it shows), compressed WebP heroes, no text-only-in-image answers.
- Indexing hygiene: request indexing for new/refreshed money pages; watch discovered-not-indexed (124 on 2026-12-19) — internal links are the main cure.
- Tag pages stay noindexed (thin). Template JSON files stay out of the index.

## 8. Refresh beats new (the compounding half)

- Monthly GSC review, four buckets: striking distance (position 4–20, real impressions) → add missing sections + internal links; decayed (clicks down 30%+) → update facts to current; high impressions + low CTR → title/description only; stale facts → fix immediately regardless of traffic.
- Refresh = substantive change at the same URL: new facts, new sections answering uncovered queries from the page's own GSC query list, 2–4 new internal links in and out, then request indexing. Measure 28 days before vs after (skip the first week).
- Ratio to aim for: 1 refresh per 2–3 new posts once the archive passes ~300 pages.
- Two pages competing for one query → merge into the stronger, 301 the weaker.

## 9. What we do not do

- No keyword stuffing, no mass thin pages per query variant, no bought links/citations, no fake engagement, no date-only refreshes, no content written to manipulate AI answers (Google spam policy covers this since May 2026).
- No publishing without demand evidence (section 1) — five posts a day only when five pass the gate.

## Per-article pre-publish checklist (copy into every publish run)

1. Primary query named; demand evidence noted (GSC / Trends / forum / autocomplete).
2. Title ≤60 chars, query first; description 120–160 chars, unique.
3. Direct answer in first 2 sentences; H2s as sub-questions; each section opens with its answer.
4. At least one information-gain element (tested fix, computed table, worked example, template).
5. Facts sourced and dated; versions/prices current as of publish month.
6. ≥3 contextual internal outlinks (≥1 in first third); 1–2 inbound links added from older related posts.
7. FAQ section (`## FAQ`, `###` questions, 40–60 word answers) where the topic has real follow-up questions.
8. Alt text on every image; hero + Anatomy figure per style guide.
9. Build passes; live URL 200; title/links verified on the live page.

## Sources (read 2026-12-19)

- Google Search Central: helpful content guidance (updated 2026-10-05), generative-AI content guidance (2026-10-01), AI features optimization guide (2026-07-10), SEO starter guide.
- theyellowdigitals.com — How to Write Content That Ranks on Google in 2026 (2026-12-04).
- blogkeeping.com — How to Write a Blog Post That Ranks on Google in 2026.
- dpom.co.uk — SEO Content That Ranks in 2026: A Practical Framework.
- climbpage.com — How to Show Up in Google AI Overviews (2026 Guide); citemine.ai — How Google AI Overviews Choose Sources (2026-11-24 Google page).
- rankmill.dev / rankloco.com — internal linking for small blogs (cornerstone-cluster model).
- 212plus.org / webpeak.org / postbing.com — long-tail keyword research for new blogs (demand validation, SERP-weakness method).
- brain.conquerorapp.com / heleum.studio / straightnorth.com — title & meta CTR practice, GSC CTR test routine.
- straightup.co.in / srihayavadhana.com / beecmo.com — content refresh scoring and striking-distance method.
